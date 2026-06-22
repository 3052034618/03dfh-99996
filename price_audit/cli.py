import argparse
import sys
import os
from pathlib import Path
from datetime import datetime

from .importer import DataImporter
from .comparator import PriceComparator
from .reporter import Reporter
from .storage import Storage
from .models import SeverityLevel
from .config import ensure_dirs, BASE_DIR
from . import __version__


def main():
    ensure_dirs()

    parser = argparse.ArgumentParser(
        prog="price-audit",
        description="医美价格稽核工具 - 检查门店价格是否符合总部标准",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  price-audit import-standard data/标准价.csv
  price-audit import-transaction 朝阳门店 data/朝阳店流水.csv
  price-audit audit 朝阳门店
  price-audit report 朝阳门店 --format text
  price-audit rectify 朝阳门店
  price-audit price-change 朝阳门店 --start-date 2024-06-01 --end-date 2024-06-30
  price-audit standard-list
  price-audit standard-diff 旧版本ID 新版本ID
  price-audit monthly --year 2024 --month 6 --detailed
        """,
    )

    parser.add_argument("--version", action="version", version=f"price-audit {__version__}")

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    _add_import_standard_parser(subparsers)
    _add_import_transaction_parser(subparsers)
    _add_audit_parser(subparsers)
    _add_report_parser(subparsers)
    _add_rectify_parser(subparsers)
    _add_price_change_parser(subparsers)
    _add_standard_list_parser(subparsers)
    _add_standard_diff_parser(subparsers)
    _add_list_parser(subparsers)
    _add_history_parser(subparsers)
    _add_note_parser(subparsers)
    _add_severity_parser(subparsers)
    _add_monthly_parser(subparsers)
    _add_filter_parser(subparsers)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    try:
        if args.command == "import-standard":
            cmd_import_standard(args)
        elif args.command == "import-transaction":
            cmd_import_transaction(args)
        elif args.command == "audit":
            cmd_audit(args)
        elif args.command == "report":
            cmd_report(args)
        elif args.command == "rectify":
            cmd_rectify(args)
        elif args.command == "price-change":
            cmd_price_change(args)
        elif args.command == "standard-list":
            cmd_standard_list(args)
        elif args.command == "standard-diff":
            cmd_standard_diff(args)
        elif args.command == "list":
            cmd_list(args)
        elif args.command == "history":
            cmd_history(args)
        elif args.command == "note":
            cmd_note(args)
        elif args.command == "severity":
            cmd_severity(args)
        elif args.command == "monthly":
            cmd_monthly(args)
        elif args.command == "filter":
            cmd_filter(args)
    except Exception as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)


def _add_import_standard_parser(subparsers):
    p = subparsers.add_parser("import-standard", help="导入总部标准价格")
    p.add_argument("file", help="标准价格文件路径 (CSV/JSON/Excel)")
    p.add_argument("--sheet", help="Excel工作表名称", default=None)


def _add_import_transaction_parser(subparsers):
    p = subparsers.add_parser("import-transaction", help="导入门店成交记录")
    p.add_argument("store", help="门店名称")
    p.add_argument("file", help="成交记录文件路径 (CSV/JSON/Excel)")


def _add_audit_parser(subparsers):
    p = subparsers.add_parser("audit", help="运行价格差异检查")
    p.add_argument("store", help="门店名称")
    p.add_argument("--save", action="store_true", default=True, help="保存稽核结果")
    p.add_argument("--no-save", action="store_false", dest="save", help="不保存稽核结果")
    p.add_argument("--standard-version", help="指定标准价版本ID")
    p.add_argument("--with-changes", action="store_true", help="包含频繁改价项目分析")


def _add_report_parser(subparsers):
    p = subparsers.add_parser("report", help="生成稽核报告")
    p.add_argument("store", help="门店名称")
    p.add_argument("--audit-id", help="指定稽核记录ID")
    p.add_argument(
        "--format",
        choices=["text", "json", "csv"],
        default="text",
        help="报告格式 (默认: text)",
    )
    p.add_argument("--output", "-o", help="输出文件路径")
    p.add_argument("--financial", action="store_true", help="生成财务汇总格式")
    p.add_argument("--with-changes", action="store_true", help="包含频繁改价项目分析")


def _add_rectify_parser(subparsers):
    p = subparsers.add_parser("rectify", help="生成整改清单")
    p.add_argument("store", help="门店名称")
    p.add_argument("--audit-id", help="指定稽核记录ID")
    p.add_argument(
        "--min-severity",
        choices=["严重", "提醒", "可忽略"],
        default="提醒",
        help="最低严重级别 (默认: 提醒)",
    )
    p.add_argument("--output", "-o", help="输出文件路径")
    p.add_argument("--with-changes", action="store_true", help="包含需复核价格口径的项目")

def _add_price_change_parser(subparsers):
    p = subparsers.add_parser("price-change", help="门店改价分析")
    p.add_argument("store", help="门店名称")
    p.add_argument("--start-date", help="开始日期 (YYYY-MM-DD)")
    p.add_argument("--end-date", help="结束日期 (YYYY-MM-DD)")
    p.add_argument("--threshold", type=int, help="频繁改价阈值 (默认: 3)")
    p.add_argument("--output", "-o", help="输出文件路径")

def _add_standard_list_parser(subparsers):
    p = subparsers.add_parser("standard-list", help="列出标准价版本")

def _add_standard_diff_parser(subparsers):
    p = subparsers.add_parser("standard-diff", help="标准价版本对比")
    p.add_argument("old_version", help="旧版本ID")
    p.add_argument("new_version", help="新版本ID")
    p.add_argument("--output", "-o", help="输出文件路径")


def _add_list_parser(subparsers):
    p = subparsers.add_parser("list", help="列出门店或稽核记录")
    p.add_argument("type", nargs="?", choices=["stores", "audits"], default="stores", help="列出类型")
    p.add_argument("--store", help="指定门店 (用于列出稽核记录)")


def _add_history_parser(subparsers):
    p = subparsers.add_parser("history", help="查看稽核历史")
    p.add_argument("--store", help="指定门店")
    p.add_argument("--limit", type=int, default=10, help="显示条数 (默认: 10)")


def _add_note_parser(subparsers):
    p = subparsers.add_parser("note", help="添加人工备注")
    p.add_argument("store", help="门店名称")
    p.add_argument("audit_id", help="稽核记录ID")
    p.add_argument("anomaly_id", help="异常记录ID")
    p.add_argument("note", help="备注内容")


def _add_severity_parser(subparsers):
    p = subparsers.add_parser("severity", help="设置异常严重级别")
    p.add_argument("store", help="门店名称")
    p.add_argument("audit_id", help="稽核记录ID")
    p.add_argument("anomaly_id", help="异常记录ID")
    p.add_argument("level", choices=["严重", "提醒", "可忽略"], help="严重级别")


def _add_monthly_parser(subparsers):
    p = subparsers.add_parser("monthly", help="月度复盘")
    p.add_argument("--year", type=int, default=datetime.now().year, help="年份 (默认: 今年)")
    p.add_argument("--month", type=int, default=datetime.now().month, help="月份 (默认: 本月)")
    p.add_argument("--output", "-o", help="输出文件路径")
    p.add_argument("--detailed", action="store_true", help="生成详细版月度复盘（含各项排行）")


def _add_filter_parser(subparsers):
    p = subparsers.add_parser("filter", help="筛选异常记录")
    p.add_argument("store", help="门店名称")
    p.add_argument("--audit-id", help="指定稽核记录ID")
    p.add_argument("--severity", choices=["严重", "提醒", "可忽略"], help="按严重级别筛选")
    p.add_argument("--consultant", help="按咨询师筛选")
    p.add_argument("--doctor", help="按医生筛选")
    p.add_argument("--start-date", help="开始日期 (YYYY-MM-DD)")
    p.add_argument("--end-date", help="结束日期 (YYYY-MM-DD)")
    p.add_argument("--type", help="按异常类型筛选")


def cmd_import_standard(args):
    importer = DataImporter()
    prices, count = importer.import_standard_prices(args.file)
    print(f"✓ 成功导入 {count} 条标准价格")
    print(f"  第一个项目: {prices[0].project_name} ({prices[0].project_code})")
    if len(prices) > 1:
        print(f"  最后一个项目: {prices[-1].project_name} ({prices[-1].project_code})")
    print(f"  数据已保存到: data/standard/")


def cmd_import_transaction(args):
    importer = DataImporter()
    records, count = importer.import_transactions(args.file, args.store)
    store = records[0].store_name if records else args.store
    print(f"✓ 成功导入 {count} 条成交记录")
    print(f"  门店: {store}")
    if records:
        print(f"  日期范围: {records[0].transaction_date} ~ {records[-1].transaction_date}")
    print(f"  数据已保存到: data/transactions/{store}/")


def cmd_audit(args):
    comparator = PriceComparator()
    storage = Storage()
    reporter = Reporter()

    result = comparator.run_audit(
        args.store,
        standard_version=args.standard_version,
    )

    print(f"✓ 稽核完成")
    print(f"  稽核编号: {result.audit_id}")
    print(f"  门店: {result.store_name}")
    if args.standard_version:
        print(f"  使用标准价版本: {args.standard_version}")
    print(f"  订单总数: {result.total_orders}")
    print(f"  异常总数: {result.total_anomalies}")
    print(f"    严重: {result.critical_count}")
    print(f"    提醒: {result.warning_count}")
    print(f"    可忽略: {result.ignore_count}")
    print(f"  低于底价总金额: ¥{result.total_underprice_amount:,.2f}")

    if args.save:
        filepath = storage.save_audit_result(result)
        print(f"  结果已保存: {filepath}")

    if args.with_changes:
        transactions = comparator.importer.load_latest_transactions(args.store)
        frequent_changes = comparator.get_frequent_change_projects(transactions)
        if frequent_changes:
            print()
            print(f"频繁改价项目: {len(frequent_changes)} 个")
            for stat in frequent_changes:
                print(f"  - {stat.project_name}: {stat.change_count} 个不同价格")

    if result.critical_count > 0:
        print()
        print("警告: 存在严重异常，请及时处理！")


def cmd_report(args):
    storage = Storage()
    reporter = Reporter()
    comparator = PriceComparator()

    result = storage.load_audit_result(args.store, args.audit_id)

    if args.financial:
        content = reporter.generate_financial_summary(result)
    elif args.with_changes and args.format == "text":
        transactions = comparator.importer.load_latest_transactions(args.store)
        frequent_changes = comparator.get_frequent_change_projects(transactions)
        content = reporter.generate_audit_report_with_changes(result, frequent_changes)
    else:
        content = reporter.generate_audit_report(result, format=args.format)

    if args.output:
        filepath = reporter.save_report(content, args.output)
        print(f"✓ 报告已保存: {filepath}")
    else:
        print(content)


def cmd_rectify(args):
    storage = Storage()
    reporter = Reporter()
    comparator = PriceComparator()

    result = storage.load_audit_result(args.store, args.audit_id)

    severity_map = {
        "严重": SeverityLevel.CRITICAL,
        "提醒": SeverityLevel.WARNING,
        "可忽略": SeverityLevel.IGNORE,
    }
    min_severity = severity_map.get(args.min_severity, SeverityLevel.WARNING)

    if args.with_changes:
        transactions = comparator.importer.load_latest_transactions(args.store)
        frequent_changes = comparator.get_frequent_change_projects(transactions)
        content = reporter.generate_rectification_with_changes(
            result, frequent_changes, min_severity
        )
    else:
        content = reporter.generate_rectification_list(result, min_severity)

    if args.output:
        filepath = reporter.save_report(content, args.output)
        print(f"✓ 整改清单已保存: {filepath}")
    else:
        print(content)


def cmd_list(args):
    importer = DataImporter()
    storage = Storage()

    if args.type == "stores":
        stores = importer.list_stores()
        if not stores:
            print("暂无门店数据")
            return
        print(f"共 {len(stores)} 个门店:")
        for s in stores:
            print(f"  - {s}")
    elif args.type == "audits":
        if not args.store:
            print("请使用 --store 指定门店")
            return
        history = storage.list_audit_history(args.store)
        if not history:
            print(f"门店 {args.store} 暂无稽核记录")
            return
        print(f"门店 {args.store} 共 {len(history)} 条稽核记录:")
        for h in history:
            print(f"  {h['audit_date']} - {h['audit_id']} "
                  f"(异常: {h['total_anomalies']}, 严重: {h['critical_count']})")


def cmd_history(args):
    storage = Storage()

    history = storage.list_audit_history(args.store)
    if not history:
        print("暂无稽核历史")
        return

    history = history[: args.limit]
    print(f"显示最近 {len(history)} 条稽核记录:")
    print()
    for h in history:
        print(f"日期: {h['audit_date']}")
        print(f"  门店: {h['store_name']}")
        print(f"  编号: {h['audit_id']}")
        print(f"  订单数: {h['total_orders']}, 异常数: {h['total_anomalies']}")
        print(f"  严重: {h['critical_count']}, 提醒: {h['warning_count']}, 可忽略: {h['ignore_count']}")
        print(f"  低于底价金额: ¥{h['total_underprice_amount']:,.2f}")
        print()


def cmd_note(args):
    storage = Storage()

    anomaly = storage.update_anomaly(
        store_name=args.store,
        audit_id=args.audit_id,
        anomaly_id=args.anomaly_id,
        manual_note=args.note,
    )

    print(f"✓ 备注已添加")
    print(f"  异常ID: {anomaly.anomaly_id}")
    print(f"  订单号: {anomaly.order_id}")
    print(f"  项目: {anomaly.project_name}")
    print(f"  备注: {anomaly.manual_note}")


def cmd_severity(args):
    storage = Storage()

    severity_map = {
        "严重": SeverityLevel.CRITICAL,
        "提醒": SeverityLevel.WARNING,
        "可忽略": SeverityLevel.IGNORE,
    }
    level = severity_map.get(args.level)

    anomaly = storage.update_anomaly(
        store_name=args.store,
        audit_id=args.audit_id,
        anomaly_id=args.anomaly_id,
        severity=level,
    )

    print(f"✓ 严重级别已更新")
    print(f"  异常ID: {anomaly.anomaly_id}")
    print(f"  订单号: {anomaly.order_id}")
    print(f"  项目: {anomaly.project_name}")
    print(f"  级别: {anomaly.severity.value if isinstance(anomaly.severity, SeverityLevel) else anomaly.severity}")


def cmd_monthly(args):
    storage = Storage()
    reporter = Reporter()

    summary = storage.get_monthly_summary(args.year, args.month, detailed=args.detailed)

    if args.detailed:
        content = reporter.generate_detailed_monthly_review(args.year, args.month, summary)
    else:
        content = reporter.generate_monthly_review(args.year, args.month, summary)

    if args.output:
        filepath = reporter.save_report(content, args.output)
        print(f"✓ 月度复盘报告已保存: {filepath}")
    else:
        print(content)


def cmd_price_change(args):
    comparator = PriceComparator()
    reporter = Reporter()

    result = comparator.analyze_price_changes(
        store_name=args.store,
        start_date=args.start_date,
        end_date=args.end_date,
        threshold=args.threshold,
    )

    content = reporter.generate_price_change_analysis(result)

    if args.output:
        filepath = reporter.save_report(content, args.output)
        print(f"✓ 改价分析报告已保存: {filepath}")
    else:
        print(content)


def cmd_standard_list(args):
    importer = DataImporter()

    versions = importer.list_standard_versions()
    if not versions:
        print("暂无标准价版本")
        return

    print(f"共 {len(versions)} 个标准价版本:")
    print()
    for i, v in enumerate(versions, 1):
        print(f"[{i}] 版本ID: {v.version_id}")
        print(f"    项目数: {v.project_count}")
        print(f"    创建时间: {v.created_at}")
        print()


def cmd_standard_diff(args):
    importer = DataImporter()
    reporter = Reporter()

    diff = importer.compare_standard_versions(args.old_version, args.new_version)
    content = reporter.generate_standard_version_diff(diff)

    if args.output:
        filepath = reporter.save_report(content, args.output)
        print(f"✓ 版本对比报告已保存: {filepath}")
    else:
        print(content)


def cmd_filter(args):
    storage = Storage()
    comparator = PriceComparator()

    result = storage.load_audit_result(args.store, args.audit_id)

    severity = None
    if args.severity:
        severity_map = {
            "严重": SeverityLevel.CRITICAL,
            "提醒": SeverityLevel.WARNING,
            "可忽略": SeverityLevel.IGNORE,
        }
        severity = severity_map.get(args.severity)

    filtered = comparator.filter_anomalies(
        result.anomalies,
        severity=severity,
        consultant=args.consultant,
        doctor=args.doctor,
        start_date=args.start_date,
        end_date=args.end_date,
        anomaly_type=args.type,
    )

    print(f"共找到 {len(filtered)} 条符合条件的异常:")
    print()
    for i, a in enumerate(filtered, 1):
        sev = a.severity.value if isinstance(a.severity, SeverityLevel) else a.severity
        print(f"[{i}] {a.anomaly_id} - {a.anomaly_type} ({sev})")
        print(f"    订单: {a.order_id}, 日期: {a.transaction_date}")
        print(f"    项目: {a.project_name}")
        print(f"    标准值: ¥{a.standard_value:,.2f}, 实际值: ¥{a.actual_value:,.2f}")
        if a.consultant:
            print(f"    咨询师: {a.consultant}")
        if a.doctor:
            print(f"    医生: {a.doctor}")
        print(f"    说明: {a.description}")
        if a.manual_note:
            print(f"    备注: {a.manual_note}")
        print()


if __name__ == "__main__":
    main()
