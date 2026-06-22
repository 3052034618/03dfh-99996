from typing import List, Dict, Optional, Tuple
from datetime import datetime
from collections import defaultdict

from .models import (
    StandardPrice,
    TransactionRecord,
    PriceAnomaly,
    AuditResult,
    SeverityLevel,
    PriceChangeStat,
    PriceChangeAnalysisResult,
)
from .utils import generate_id, calc_diff_percent, is_date_in_range
from .config import SEVERITY_THRESHOLDS, FREQUENT_CHANGE_THRESHOLD
from .matcher import AliasMatcher
from .importer import DataImporter


class PriceComparator:
    def __init__(self):
        self.importer = DataImporter()
        self.alias_matcher = AliasMatcher()
        self._standards_cache: Dict[str, StandardPrice] = {}

    def load_standards(self, standards: List[StandardPrice] = None):
        if standards is None:
            standards = self.importer.load_latest_standards()
        self._standards_cache = {p.project_code: p for p in standards}
        return standards

    def run_audit(
        self,
        store_name: str,
        transactions: List[TransactionRecord] = None,
        standards: List[StandardPrice] = None,
        standard_version: str = None,
    ) -> AuditResult:
        if standards is None:
            if standard_version:
                standards = self.importer.load_standard_version(standard_version)
            else:
                standards = self.load_standards()

        if transactions is None:
            transactions = self.importer.load_latest_transactions(store_name)

        if not standards:
            raise ValueError("未找到标准价格数据，请先导入总部标准价")
        if not transactions:
            raise ValueError(f"未找到门店 {store_name} 的成交数据，请先导入门店成交价")

        audit_id = generate_id("audit_")
        audit_date = datetime.now().strftime("%Y-%m-%d")

        result = AuditResult(
            audit_id=audit_id,
            audit_date=audit_date,
            store_name=store_name,
            total_orders=len(transactions),
        )

        for tx in transactions:
            anomalies = self._check_transaction(tx, standards)
            for anomaly in anomalies:
                result.anomalies.append(anomaly)
                if anomaly.severity == SeverityLevel.CRITICAL:
                    result.critical_count += 1
                elif anomaly.severity == SeverityLevel.WARNING:
                    result.warning_count += 1
                else:
                    result.ignore_count += 1

                if anomaly.anomaly_type == "低于底价":
                    result.total_underprice_amount += abs(anomaly.diff_value)

        result.total_anomalies = len(result.anomalies)
        return result

    def _check_transaction(
        self,
        tx: TransactionRecord,
        standards: List[StandardPrice],
    ) -> List[PriceAnomaly]:
        anomalies = []

        match_result = self.alias_matcher.match_with_score(tx.project_name)
        if not match_result:
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code="UNKNOWN",
                standard_name="未匹配项目",
                anomaly_type="项目未匹配",
                description=f"项目名称与总部标准无法匹配，可能是新项目或别名未收录",
                standard_value=0,
                actual_value=0,
                severity=SeverityLevel.WARNING,
            ))
            return anomalies

        standard_code, score = match_result
        standard = self._standards_cache.get(standard_code)
        if not standard:
            for s in standards:
                if s.project_code == standard_code:
                    standard = s
                    self._standards_cache[standard_code] = s
                    break

        if not standard:
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard_code,
                standard_name=standard_code,
                anomaly_type="标准价缺失",
                description="匹配到项目编码但未找到对应的标准价格",
                standard_value=0,
                actual_value=0,
                severity=SeverityLevel.WARNING,
            ))
            return anomalies

        if tx.transaction_price < standard.floor_price:
            diff = tx.transaction_price - standard.floor_price
            diff_pct = calc_diff_percent(standard.floor_price, tx.transaction_price)
            severity = self._get_underprice_severity(abs(diff_pct))
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard.project_code,
                standard_name=standard.project_name,
                anomaly_type="低于底价",
                description=f"成交价 {tx.transaction_price:.2f} 低于底价 {standard.floor_price:.2f}",
                standard_value=standard.floor_price,
                actual_value=tx.transaction_price,
                diff_value=diff,
                diff_percent=diff_pct,
                severity=severity,
            ))

        if tx.original_price > 0 and abs(tx.original_price - standard.original_price) > 0.01:
            diff = tx.original_price - standard.original_price
            diff_pct = calc_diff_percent(standard.original_price, tx.original_price)
            severity = self._get_fee_deviation_severity(abs(diff_pct))
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard.project_code,
                standard_name=standard.project_name,
                anomaly_type="原价不符",
                description=f"门店原价 {tx.original_price:.2f} 与标准原价 {standard.original_price:.2f} 不一致",
                standard_value=standard.original_price,
                actual_value=tx.original_price,
                diff_value=diff,
                diff_percent=diff_pct,
                severity=severity,
            ))

        if standard.doctor_fee > 0 and abs(tx.doctor_fee - standard.doctor_fee) > 0.01:
            diff = tx.doctor_fee - standard.doctor_fee
            diff_pct = calc_diff_percent(standard.doctor_fee, tx.doctor_fee)
            severity = self._get_fee_deviation_severity(abs(diff_pct))
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard.project_code,
                standard_name=standard.project_name,
                anomaly_type="医生费不符",
                description=f"医生费 {tx.doctor_fee:.2f} 与标准 {standard.doctor_fee:.2f} 不一致",
                standard_value=standard.doctor_fee,
                actual_value=tx.doctor_fee,
                diff_value=diff,
                diff_percent=diff_pct,
                severity=severity,
            ))

        if standard.anesthesia_fee > 0 and abs(tx.anesthesia_fee - standard.anesthesia_fee) > 0.01:
            diff = tx.anesthesia_fee - standard.anesthesia_fee
            diff_pct = calc_diff_percent(standard.anesthesia_fee, tx.anesthesia_fee)
            severity = self._get_fee_deviation_severity(abs(diff_pct))
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard.project_code,
                standard_name=standard.project_name,
                anomaly_type="麻药费不符",
                description=f"麻药费 {tx.anesthesia_fee:.2f} 与标准 {standard.anesthesia_fee:.2f} 不一致",
                standard_value=standard.anesthesia_fee,
                actual_value=tx.anesthesia_fee,
                diff_value=diff,
                diff_percent=diff_pct,
                severity=severity,
            ))

        if standard.material_fee > 0 and abs(tx.material_fee - standard.material_fee) > 0.01:
            diff = tx.material_fee - standard.material_fee
            diff_pct = calc_diff_percent(standard.material_fee, tx.material_fee)
            severity = self._get_fee_deviation_severity(abs(diff_pct))
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard.project_code,
                standard_name=standard.project_name,
                anomaly_type="耗材费不符",
                description=f"耗材费 {tx.material_fee:.2f} 与标准 {standard.material_fee:.2f} 不一致",
                standard_value=standard.material_fee,
                actual_value=tx.material_fee,
                diff_value=diff,
                diff_percent=diff_pct,
                severity=severity,
            ))

        if not anomalies and score < 0.8:
            anomalies.append(self._create_anomaly(
                tx=tx,
                standard_code=standard.project_code,
                standard_name=standard.project_name,
                anomaly_type="名称差异提醒",
                description=f"项目名称与标准名称存在差异（匹配度 {score:.2f}，建议确认是否为同一项目",
                standard_value=0,
                actual_value=0,
                diff_value=0,
                diff_percent=0,
                severity=SeverityLevel.IGNORE,
            ))

        return anomalies

    def _create_anomaly(
        self,
        tx: TransactionRecord,
        standard_code: str,
        standard_name: str,
        anomaly_type: str,
        description: str,
        standard_value: float,
        actual_value: float,
        diff_value: float = 0,
        diff_percent: float = 0,
        severity: SeverityLevel = SeverityLevel.WARNING,
    ) -> PriceAnomaly:
        return PriceAnomaly(
            anomaly_id=generate_id("anomaly_"),
            order_id=tx.order_id,
            store_name=tx.store_name,
            project_name=tx.project_name,
            matched_standard_code=standard_code,
            matched_standard_name=standard_name,
            transaction_date=tx.transaction_date,
            anomaly_type=anomaly_type,
            description=description,
            standard_value=standard_value,
            actual_value=actual_value,
            diff_value=diff_value,
            diff_percent=diff_percent,
            severity=severity,
            consultant=tx.consultant,
            doctor=tx.doctor,
        )

    def _get_underprice_severity(self, diff_pct: float) -> SeverityLevel:
        if diff_pct >= SEVERITY_THRESHOLDS["underprice_critical"]:
            return SeverityLevel.CRITICAL
        elif diff_pct >= SEVERITY_THRESHOLDS["underprice_warning"]:
            return SeverityLevel.WARNING
        else:
            return SeverityLevel.IGNORE

    def _get_fee_deviation_severity(self, diff_pct: float) -> SeverityLevel:
        if diff_pct >= SEVERITY_THRESHOLDS["fee_deviation_critical"]:
            return SeverityLevel.CRITICAL
        elif diff_pct >= SEVERITY_THRESHOLDS["fee_deviation_warning"]:
            return SeverityLevel.WARNING
        else:
            return SeverityLevel.IGNORE

    def filter_anomalies(
        self,
        anomalies: List[PriceAnomaly],
        severity: SeverityLevel = None,
        consultant: str = None,
        doctor: str = None,
        start_date: str = None,
        end_date: str = None,
        anomaly_type: str = None,
    ) -> List[PriceAnomaly]:
        result = []
        for a in anomalies:
            if severity and a.severity != severity:
                continue
            if consultant and consultant not in a.consultant:
                continue
            if doctor and doctor not in a.doctor:
                continue
            if not is_date_in_range(a.transaction_date, start_date, end_date):
                continue
            if anomaly_type and a.anomaly_type != anomaly_type:
                continue
            result.append(a)
        return result

    def get_frequent_change_projects(
        self,
        transactions: List[TransactionRecord],
        standards: List[StandardPrice] = None,
        threshold: int = None,
    ) -> List[PriceChangeStat]:
        if standards is None:
            standards = self.load_standards()
        if threshold is None:
            threshold = FREQUENT_CHANGE_THRESHOLD

        all_stats = self._analyze_price_changes(transactions, standards)
        return [s for s in all_stats if s.is_frequent]

    def analyze_price_changes(
        self,
        store_name: str,
        start_date: str = None,
        end_date: str = None,
        threshold: int = None,
    ) -> PriceChangeAnalysisResult:
        if threshold is None:
            threshold = FREQUENT_CHANGE_THRESHOLD

        transactions = self.importer.load_latest_transactions(store_name)
        if not transactions:
            raise ValueError(f"未找到门店 {store_name} 的成交数据")

        if start_date or end_date:
            transactions = [
                tx for tx in transactions
                if is_date_in_range(tx.transaction_date, start_date, end_date)
            ]

        if not transactions:
            raise ValueError("指定日期范围内没有成交数据")

        standards = self.load_standards()
        all_stats = self._analyze_price_changes(transactions, standards, threshold)

        frequent_projects = [s for s in all_stats if s.is_frequent]
        dates = [tx.transaction_date for tx in transactions if tx.transaction_date]
        dates.sort()

        return PriceChangeAnalysisResult(
            store_name=store_name,
            start_date=start_date or (dates[0] if dates else ""),
            end_date=end_date or (dates[-1] if dates else ""),
            total_projects=len(all_stats),
            total_orders=len(transactions),
            changed_projects=sum(1 for s in all_stats if s.change_count > 1),
            frequent_change_projects=frequent_projects,
            all_change_stats=all_stats,
        )

    def _analyze_price_changes(
        self,
        transactions: List[TransactionRecord],
        standards: List[StandardPrice],
        threshold: int = None,
    ) -> List[PriceChangeStat]:
        if threshold is None:
            threshold = FREQUENT_CHANGE_THRESHOLD

        project_data: Dict[str, Dict] = defaultdict(lambda: {
            "prices": [],
            "name": "",
            "consultants": set(),
            "doctors": set(),
            "dates": [],
        })

        for tx in transactions:
            match_result = self.alias_matcher.match_with_score(tx.project_name)
            if not match_result:
                continue
            code, _ = match_result
            project_data[code]["prices"].append(tx.transaction_price)
            project_data[code]["name"] = tx.project_name
            if tx.consultant:
                project_data[code]["consultants"].add(tx.consultant)
            if tx.doctor:
                project_data[code]["doctors"].add(tx.doctor)
            if tx.transaction_date:
                project_data[code]["dates"].append(tx.transaction_date)

        stats = []
        for code, data in project_data.items():
            prices = data["prices"]
            unique_prices = sorted(set(round(p, 2) for p in prices))
            unique_count = len(unique_prices)

            standard = next((s for s in standards if s.project_code == code), None)
            std_price = standard.original_price if standard else 0

            min_p = min(prices)
            max_p = max(prices)
            avg_p = sum(prices) / len(prices)

            dates = sorted(data["dates"])
            date_range = f"{dates[0]} ~ {dates[-1]}" if dates else ""

            is_frequent = unique_count >= threshold and len(prices) >= threshold

            stat = PriceChangeStat(
                project_name=data.get("name", code),
                project_code=code,
                change_count=unique_count,
                price_range=f"{min_p:.2f} - {max_p:.2f}",
                avg_price=avg_p,
                standard_price=std_price,
                min_price=min_p,
                max_price=max_p,
                order_count=len(prices),
                consultants=list(data["consultants"]),
                doctors=list(data["doctors"]),
                date_range=date_range,
                is_frequent=is_frequent,
            )
            stats.append(stat)

        stats.sort(key=lambda x: (x.change_count, x.order_count), reverse=True)
        return stats

    def set_anomaly_severity(
        self,
        anomaly: PriceAnomaly,
        severity: SeverityLevel,
    ) -> PriceAnomaly:
        anomaly.severity = severity
        return anomaly

    def add_manual_note(
        self,
        anomaly: PriceAnomaly,
        note: str,
    ) -> PriceAnomaly:
        anomaly.manual_note = note
        return anomaly
