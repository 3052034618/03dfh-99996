import csv
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict
from collections import defaultdict

from .models import (
    AuditResult,
    PriceAnomaly,
    SeverityLevel,
    PriceChangeStat,
    StandardVersionDiff,
    PriceChangeAnalysisResult,
)
from .utils import format_price
from .config import REPORTS_DIR


class Reporter:
    def __init__(self):
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    def generate_audit_report(self, result: AuditResult, format: str = "text") -> str:
        if format == "text":
            return self._generate_text_report(result)
        elif format == "json":
            return self._generate_json_report(result)
        elif format == "csv":
            return self._generate_csv_report(result)
        else:
            raise ValueError(f"不支持的报告格式: {format}")

    def _generate_text_report(self, result: AuditResult) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"  医美价格稽核报告")
        lines.append("=" * 70)
        lines.append("")
        lines.append(f"稽核编号: {result.audit_id}")
        lines.append(f"稽核日期: {result.audit_date}")
        lines.append(f"门店名称: {result.store_name}")
        lines.append(f"生成时间: {result.created_at}")
        lines.append("")
        lines.append("-" * 70)
        lines.append("  概览统计")
        lines.append("-" * 70)
        lines.append(f"订单总数: {result.total_orders}")
        lines.append(f"异常总数: {result.total_anomalies}")
        lines.append(f"  严重级别: {result.critical_count}")
        lines.append(f"  提醒级别: {result.warning_count}")
        lines.append(f"  可忽略:   {result.ignore_count}")
        lines.append(f"低于底价总金额: {format_price(result.total_underprice_amount)}")
        lines.append("")

        type_stats = defaultdict(int)
        for a in result.anomalies:
            type_stats[a.anomaly_type] += 1

        lines.append("-" * 70)
        lines.append("  异常类型分布")
        lines.append("-" * 70)
        for atype, count in sorted(type_stats.items(), key=lambda x: -x[1]):
            lines.append(f"  {atype}: {count} 条")
        lines.append("")

        if result.critical_count > 0:
            lines.append("-" * 70)
            lines.append("  严重异常清单")
            lines.append("-" * 70)
            for i, a in enumerate(result.anomalies, 1):
                if a.severity == SeverityLevel.CRITICAL:
                    lines.append("")
                    lines.append(f"[{i}] {a.anomaly_type}")
                    lines.append(f"    订单号: {a.order_id}")
                    lines.append(f"    日期: {a.transaction_date}")
                    lines.append(f"    项目: {a.project_name}")
                    lines.append(f"    标准: {a.matched_standard_name} ({a.matched_standard_code})")
                    lines.append(f"    标准值: {format_price(a.standard_value)}")
                    lines.append(f"    实际值: {format_price(a.actual_value)}")
                    lines.append(f"    差额: {format_price(a.diff_value)} ({a.diff_percent*100:+.2f}%)")
                    if a.consultant:
                        lines.append(f"    咨询师: {a.consultant}")
                    if a.doctor:
                        lines.append(f"    医生: {a.doctor}")
                    lines.append(f"    说明: {a.description}")
                    if a.manual_note:
                        lines.append(f"    人工备注: {a.manual_note}")

        lines.append("")
        lines.append("=" * 70)
        lines.append("  报告结束")
        lines.append("=" * 70)

        return "\n".join(lines)

    def _generate_json_report(self, result: AuditResult) -> str:
        from .storage import Storage
        storage = Storage()
        data = storage._audit_result_to_dict(result)
        return json.dumps(data, ensure_ascii=False, indent=2)

    def _generate_csv_report(self, result: AuditResult) -> str:
        lines = []
        header = [
            "异常编号", "订单号", "门店", "项目名称", "匹配标准编码", "匹配标准名称",
            "交易日期", "异常类型", "标准值", "实际值", "差额", "差额百分比",
            "严重级别", "咨询师", "医生", "说明", "人工备注", "是否已解决"
        ]
        lines.append(",".join(header))

        for a in result.anomalies:
            row = [
                a.anomaly_id,
                a.order_id,
                a.store_name,
                a.project_name,
                a.matched_standard_code,
                a.matched_standard_name,
                a.transaction_date,
                a.anomaly_type,
                f"{a.standard_value:.2f}",
                f"{a.actual_value:.2f}",
                f"{a.diff_value:.2f}",
                f"{a.diff_percent*100:.2f}%",
                a.severity.value if isinstance(a.severity, SeverityLevel) else a.severity,
                a.consultant,
                a.doctor,
                a.description,
                a.manual_note,
                "是" if a.is_resolved else "否",
            ]
            lines.append(",".join(f'"{v}"' if "," in str(v) else str(v) for v in row))

        return "\n".join(lines)

    def generate_rectification_list(
        self,
        result: AuditResult,
        min_severity: SeverityLevel = SeverityLevel.WARNING,
    ) -> str:
        severity_order = {
            SeverityLevel.CRITICAL: 0,
            SeverityLevel.WARNING: 1,
            SeverityLevel.IGNORE: 2,
        }
        min_order = severity_order.get(min_severity, 1)

        lines = []
        lines.append("=" * 70)
        lines.append(f"  {result.store_name} - 价格整改清单")
        lines.append("=" * 70)
        lines.append("")
        lines.append(f"稽核编号: {result.audit_id}")
        lines.append(f"稽核日期: {result.audit_date}")
        lines.append(f"生成时间: {result.created_at}")
        lines.append("")

        target_anomalies = [
            a for a in result.anomalies
            if severity_order.get(a.severity, 99) <= min_order and not a.is_resolved
        ]

        lines.append(f"需整改异常数: {len(target_anomalies)}")
        lines.append("")

        by_type = defaultdict(list)
        for a in target_anomalies:
            by_type[a.anomaly_type].append(a)

        lines.append("-" * 70)
        lines.append("  整改明细 (按异常类型分组)")
        lines.append("-" * 70)

        idx = 1
        for atype, anomalies in by_type.items():
            lines.append("")
            lines.append(f"【{atype}】共 {len(anomalies)} 条")
            for a in anomalies:
                lines.append("")
                lines.append(f"  {idx}. 订单号: {a.order_id}")
                lines.append(f"     日期: {a.transaction_date}")
                lines.append(f"     项目: {a.project_name}")
                lines.append(f"     标准: {a.matched_standard_name}")
                lines.append(f"     标准价: {format_price(a.standard_value)}")
                lines.append(f"     成交价: {format_price(a.actual_value)}")
                lines.append(f"     差额: {format_price(a.diff_value)}")
                lines.append(f"     严重级别: {a.severity.value if isinstance(a.severity, SeverityLevel) else a.severity}")
                if a.consultant:
                    lines.append(f"     咨询师: {a.consultant}")
                if a.doctor:
                    lines.append(f"     医生: {a.doctor}")
                lines.append(f"     问题描述: {a.description}")
                idx += 1

        by_consultant = defaultdict(list)
        for a in target_anomalies:
            if a.consultant:
                by_consultant[a.consultant].append(a)

        if by_consultant:
            lines.append("")
            lines.append("-" * 70)
            lines.append("  按咨询师统计")
            lines.append("-" * 70)
            for consultant, anomalies in sorted(by_consultant.items(), key=lambda x: -len(x[1])):
                critical = sum(1 for a in anomalies if a.severity == SeverityLevel.CRITICAL)
                lines.append(f"  {consultant}: {len(anomalies)} 条 (严重: {critical})")

        by_doctor = defaultdict(list)
        for a in target_anomalies:
            if a.doctor:
                by_doctor[a.doctor].append(a)

        if by_doctor:
            lines.append("")
            lines.append("-" * 70)
            lines.append("  按医生统计")
            lines.append("-" * 70)
            for doctor, anomalies in sorted(by_doctor.items(), key=lambda x: -len(x[1])):
                critical = sum(1 for a in anomalies if a.severity == SeverityLevel.CRITICAL)
                lines.append(f"  {doctor}: {len(anomalies)} 条 (严重: {critical})")

        total_amount = sum(abs(a.diff_value) for a in target_anomalies if a.anomaly_type == "低于底价")
        lines.append("")
        lines.append("-" * 70)
        lines.append(f"  低于底价总差额: {format_price(total_amount)}")
        lines.append("-" * 70)

        lines.append("")
        lines.append("  请店长核实以上异常，于3个工作日内反馈整改方案。")
        lines.append("")
        lines.append("=" * 70)

        return "\n".join(lines)

    def generate_financial_summary(self, result: AuditResult) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"  {result.store_name} - 财务稽核汇总")
        lines.append("=" * 70)
        lines.append("")
        lines.append(f"稽核编号: {result.audit_id}")
        lines.append(f"稽核日期: {result.audit_date}")
        lines.append("")

        underprice_anomalies = [a for a in result.anomalies if a.anomaly_type == "低于底价"]
        total_underprice = sum(abs(a.diff_value) for a in underprice_anomalies)

        fee_deviation_anomalies = [
            a for a in result.anomalies
            if a.anomaly_type in ["医生费不符", "麻药费不符", "耗材费不符"]
        ]

        lines.append("-" * 70)
        lines.append("  金额汇总")
        lines.append("-" * 70)
        lines.append(f"订单总数: {result.total_orders}")
        lines.append(f"异常订单数: {result.total_anomalies}")
        lines.append(f"低于底价订单数: {len(underprice_anomalies)}")
        lines.append(f"低于底价总金额: {format_price(total_underprice)}")
        lines.append(f"费用不符订单数: {len(fee_deviation_anomalies)}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("  按项目分类统计 (低于底价)")
        lines.append("-" * 70)

        by_project = defaultdict(lambda: {"count": 0, "amount": 0.0})
        for a in underprice_anomalies:
            key = a.matched_standard_name or a.project_name
            by_project[key]["count"] += 1
            by_project[key]["amount"] += abs(a.diff_value)

        for project, stats in sorted(by_project.items(), key=lambda x: -x[1]["amount"]):
            lines.append(f"  {project}: {stats['count']} 笔, 差额 {format_price(stats['amount'])}")

        lines.append("")
        lines.append("-" * 70)
        lines.append("  按严重级别统计")
        lines.append("-" * 70)
        lines.append(f"  严重: {result.critical_count} 条")
        lines.append(f"  提醒: {result.warning_count} 条")
        lines.append(f"  可忽略: {result.ignore_count} 条")

        lines.append("")
        lines.append("=" * 70)

        return "\n".join(lines)

    def generate_monthly_review(self, year: int, month: int, summary: Dict) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"  {year}年{month}月 - 月度价格稽核复盘")
        lines.append("=" * 70)
        lines.append("")

        lines.append("-" * 70)
        lines.append("  总体情况")
        lines.append("-" * 70)
        lines.append(f"稽核次数: {summary['total_audits']}")
        lines.append(f"订单总数: {summary['total_orders']}")
        lines.append(f"异常总数: {summary['total_anomalies']}")
        lines.append(f"  严重: {summary['critical_count']}")
        lines.append(f"  提醒: {summary['warning_count']}")
        lines.append(f"低于底价总金额: {format_price(summary['total_underprice_amount'])}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("  各门店情况")
        lines.append("-" * 70)

        for store_name, stats in sorted(summary["stores"].items(), key=lambda x: -x[1]["anomalies"]):
            lines.append("")
            lines.append(f"【{store_name}】")
            lines.append(f"  稽核次数: {stats['audits']}")
            lines.append(f"  订单数: {stats['orders']}")
            lines.append(f"  异常数: {stats['anomalies']} (严重: {stats['critical']}, 提醒: {stats['warning']})")
            lines.append(f"  低于底价金额: {format_price(stats['underprice_amount'])}")

        lines.append("")
        lines.append("=" * 70)
        lines.append("  复盘结束")
        lines.append("=" * 70)

        return "\n".join(lines)

    def save_report(self, content: str, filename: str) -> str:
        filepath = REPORTS_DIR / filename
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return str(filepath)

    def save_csv_report(self, result: AuditResult, filename: str) -> str:
        csv_content = self._generate_csv_report(result)
        filepath = REPORTS_DIR / filename
        with open(filepath, "w", encoding="utf-8-sig") as f:
            f.write(csv_content)
        return str(filepath)

    def generate_standard_version_diff(self, diff: StandardVersionDiff) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"  标准价版本对比报告")
        lines.append("=" * 70)
        lines.append("")
        lines.append(f"旧版本: {diff.old_version}")
        lines.append(f"新版本: {diff.new_version}")
        lines.append(f"总变动数: {diff.total_changes}")
        lines.append("")

        if diff.new_projects:
            lines.append("-" * 70)
            lines.append(f"  新增项目 ({len(diff.new_projects)} 个)")
            lines.append("-" * 70)
            for p in diff.new_projects:
                lines.append(f"  + {p}")
            lines.append("")

        if diff.removed_projects:
            lines.append("-" * 70)
            lines.append(f"  移除项目 ({len(diff.removed_projects)} 个)")
            lines.append("-" * 70)
            for p in diff.removed_projects:
                lines.append(f"  - {p}")
            lines.append("")

        if diff.price_changes:
            lines.append("-" * 70)
            lines.append(f"  价格变动 ({len(diff.price_changes)} 项)")
            lines.append("-" * 70)
            lines.append("")
            for i, d in enumerate(diff.price_changes, 1):
                direction = "↑" if d.diff_value > 0 else "↓"
                lines.append(f"[{i}] {d.project_name}")
                lines.append(f"    {d.field_name}: {format_price(d.old_value)} → {format_price(d.new_value)}")
                lines.append(f"    变动: {direction} {format_price(abs(d.diff_value))} ({d.diff_percent*100:+.2f}%)")
                lines.append("")

        if diff.fee_changes:
            lines.append("-" * 70)
            lines.append(f"  费用变动 ({len(diff.fee_changes)} 项)")
            lines.append("-" * 70)
            lines.append("")
            for i, d in enumerate(diff.fee_changes, 1):
                direction = "↑" if d.diff_value > 0 else "↓"
                lines.append(f"[{i}] {d.project_name}")
                lines.append(f"    {d.field_name}: {format_price(d.old_value)} → {format_price(d.new_value)}")
                lines.append(f"    变动: {direction} {format_price(abs(d.diff_value))} ({d.diff_percent*100:+.2f}%)")
                lines.append("")

        if diff.total_changes == 0:
            lines.append("  两个版本完全一致，无任何变动。")
            lines.append("")

        lines.append("=" * 70)

        return "\n".join(lines)

    def generate_price_change_analysis(self, result: PriceChangeAnalysisResult) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"  {result.store_name} - 门店改价分析报告")
        lines.append("=" * 70)
        lines.append("")
        lines.append(f"分析期间: {result.start_date} 至 {result.end_date}")
        lines.append(f"项目总数: {result.total_projects}")
        lines.append(f"订单总数: {result.total_orders}")
        lines.append(f"价格变动项目: {result.changed_projects} 个")
        lines.append(f"频繁改价项目: {len(result.frequent_change_projects)} 个")
        lines.append("")

        if result.frequent_change_projects:
            lines.append("-" * 70)
            lines.append("  ⚠ 频繁改价项目 (需重点关注)")
            lines.append("-" * 70)
            for i, stat in enumerate(result.frequent_change_projects, 1):
                lines.append("")
                lines.append(f"[{i}] {stat.project_name}")
                lines.append(f"    项目编码: {stat.project_code}")
                lines.append(f"    价格变动次数: {stat.change_count} 个不同价格")
                lines.append(f"    价格区间: {format_price(stat.min_price)} ~ {format_price(stat.max_price)}")
                lines.append(f"    平均成交价: {format_price(stat.avg_price)}")
                lines.append(f"    标准价: {format_price(stat.standard_price)}")
                lines.append(f"    成交订单数: {stat.order_count} 笔")
                if stat.consultants:
                    lines.append(f"    涉及咨询师: {', '.join(stat.consultants)}")
                if stat.doctors:
                    lines.append(f"    涉及医生: {', '.join(stat.doctors)}")
                if stat.date_range:
                    lines.append(f"    成交日期: {stat.date_range}")

        lines.append("")
        lines.append("-" * 70)
        lines.append("  全部项目价格变动情况")
        lines.append("-" * 70)
        lines.append("")

        header = f"{'项目名称':<20} {'变动次数':>6} {'最低价':>10} {'最高价':>10} {'平均价':>10} {'订单数':>6}"
        lines.append(header)
        lines.append("-" * 70)

        for stat in result.all_change_stats:
            name = stat.project_name[:18] + "..." if len(stat.project_name) > 20 else stat.project_name
            line = f"{name:<20} {stat.change_count:>6} {stat.min_price:>9.2f} {stat.max_price:>9.2f} {stat.avg_price:>9.2f} {stat.order_count:>6}"
            lines.append(line)

        lines.append("")
        lines.append("=" * 70)

        return "\n".join(lines)

    def generate_detailed_monthly_review(self, year: int, month: int, summary: Dict) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"  {year}年{month}月 - 月度价格稽核复盘（详细版）")
        lines.append("=" * 70)
        lines.append("")

        lines.append("-" * 70)
        lines.append("  一、总体情况")
        lines.append("-" * 70)
        lines.append(f"稽核次数: {summary['total_audits']}")
        lines.append(f"订单总数: {summary['total_orders']}")
        lines.append(f"异常总数: {summary['total_anomalies']}")
        lines.append(f"  严重: {summary['critical_count']}")
        lines.append(f"  提醒: {summary['warning_count']}")
        lines.append(f"  可忽略: {summary['ignore_count']}")
        lines.append(f"低于底价总金额: {format_price(summary['total_underprice_amount'])}")
        lines.append("")

        if summary.get("anomaly_type_ranking"):
            lines.append("-" * 70)
            lines.append("  二、异常类型排行")
            lines.append("-" * 70)
            lines.append("")
            for i, item in enumerate(summary["anomaly_type_ranking"], 1):
                lines.append(f"  {i:2d}. {item['type']:<15} {item['count']:>4} 条  "
                             f"(严重: {item['critical']}, 提醒: {item['warning']})")
            lines.append("")

        if summary.get("project_ranking"):
            lines.append("-" * 70)
            lines.append("  三、异常项目排行 (Top 10)")
            lines.append("-" * 70)
            lines.append("")
            top_projects = summary["project_ranking"][:10]
            for i, item in enumerate(top_projects, 1):
                name = item["project"][:18] + "..." if len(item["project"]) > 20 else item["project"]
                lines.append(f"  {i:2d}. {name:<20} {item['count']:>4} 条  "
                             f"(严重: {item['critical']}, 提醒: {item['warning']})  "
                             f"低于底价: {format_price(item['underprice_amount'])}")
            lines.append("")

        if summary.get("consultant_ranking"):
            lines.append("-" * 70)
            lines.append("  四、咨询师异常排行")
            lines.append("-" * 70)
            lines.append("")
            for i, item in enumerate(summary["consultant_ranking"], 1):
                lines.append(f"  {i:2d}. {item['consultant']:<10} {item['count']:>4} 条  "
                             f"(严重: {item['critical']}, 提醒: {item['warning']})  "
                             f"低于底价: {format_price(item['underprice_amount'])}")
            lines.append("")

        if summary.get("doctor_ranking"):
            lines.append("-" * 70)
            lines.append("  五、医生异常排行")
            lines.append("-" * 70)
            lines.append("")
            for i, item in enumerate(summary["doctor_ranking"], 1):
                lines.append(f"  {i:2d}. {item['doctor']:<10} {item['count']:>4} 条  "
                             f"(严重: {item['critical']}, 提醒: {item['warning']})  "
                             f"低于底价: {format_price(item['underprice_amount'])}")
            lines.append("")

        lines.append("-" * 70)
        lines.append("  六、各门店情况")
        lines.append("-" * 70)

        for store_name, stats in sorted(summary["stores"].items(), key=lambda x: -x[1]["anomalies"]):
            lines.append("")
            lines.append(f"【{store_name}】")
            lines.append(f"  稽核次数: {stats['audits']}")
            lines.append(f"  订单数: {stats['orders']}")
            lines.append(f"  异常数: {stats['anomalies']} (严重: {stats['critical']}, 提醒: {stats['warning']})")
            lines.append(f"  低于底价金额: {format_price(stats['underprice_amount'])}")

        lines.append("")
        lines.append("=" * 70)
        lines.append("  复盘结束")
        lines.append("=" * 70)

        return "\n".join(lines)

    def generate_audit_report_with_changes(
        self,
        result: AuditResult,
        change_stats: List[PriceChangeStat],
    ) -> str:
        base_report = self._generate_text_report(result)

        if not change_stats:
            return base_report

        insert_pos = base_report.rfind("=" * 70 + "\n  报告结束")
        if insert_pos == -1:
            insert_pos = len(base_report)

        additional_lines = []
        additional_lines.append("")
        additional_lines.append("-" * 70)
        additional_lines.append("  频繁改价项目 (价格口径需复核)")
        additional_lines.append("-" * 70)

        if not change_stats:
            additional_lines.append("  无频繁改价项目")
        else:
            for i, stat in enumerate(change_stats, 1):
                additional_lines.append("")
                additional_lines.append(f"[{i}] {stat.project_name}")
                additional_lines.append(f"    价格变动次数: {stat.change_count} 个不同价格")
                additional_lines.append(f"    价格区间: {format_price(stat.min_price)} ~ {format_price(stat.max_price)}")
                additional_lines.append(f"    平均成交价: {format_price(stat.avg_price)}")
                additional_lines.append(f"    成交订单数: {stat.order_count} 笔")
                if stat.consultants:
                    additional_lines.append(f"    涉及咨询师: {', '.join(stat.consultants)}")

        return base_report[:insert_pos] + "\n".join(additional_lines) + "\n\n" + base_report[insert_pos:]

    def generate_rectification_with_changes(
        self,
        result: AuditResult,
        change_stats: List[PriceChangeStat],
        min_severity: SeverityLevel = SeverityLevel.WARNING,
    ) -> str:
        base_list = self.generate_rectification_list(result, min_severity)

        if not change_stats:
            return base_list

        insert_pos = base_list.rfind("  请店长核实以上异常")
        if insert_pos == -1:
            insert_pos = len(base_list)

        additional_lines = []
        additional_lines.append("")
        additional_lines.append("-" * 70)
        additional_lines.append("  【需复核价格口径的项目】")
        additional_lines.append("-" * 70)
        additional_lines.append("  以下项目成交价波动较大，请店长确认价格执行口径是否统一：")
        additional_lines.append("")

        for i, stat in enumerate(change_stats, 1):
            additional_lines.append(f"  {i}. {stat.project_name}")
            additional_lines.append(f"     变动次数: {stat.change_count} 个不同价格")
            additional_lines.append(f"     价格区间: {format_price(stat.min_price)} ~ {format_price(stat.max_price)}")
            additional_lines.append(f"     标准价: {format_price(stat.standard_price)}")
            additional_lines.append(f"     成交笔数: {stat.order_count} 笔")
            if stat.consultants:
                additional_lines.append(f"     涉及咨询师: {', '.join(stat.consultants)}")
            additional_lines.append("")

        additional_lines.append("  请核对以上项目的价格执行标准，确保全店口径一致。")
        additional_lines.append("")

        return base_list[:insert_pos] + "\n".join(additional_lines) + base_list[insert_pos:]
