import json
import csv
from pathlib import Path
from datetime import datetime
from typing import List, Dict
from collections import defaultdict

from .models import AuditResult, PriceAnomaly, SeverityLevel
from .config import AUDIT_HISTORY_DIR, REPORTS_DIR


class Storage:
    def __init__(self):
        AUDIT_HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    def save_audit_result(self, result: AuditResult) -> str:
        store_dir = AUDIT_HISTORY_DIR / result.store_name
        store_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{result.audit_date}_{result.audit_id}.json"
        filepath = store_dir / filename

        data = self._audit_result_to_dict(result)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return str(filepath)

    def load_audit_result(self, store_name: str, audit_id: str = None) -> AuditResult:
        store_dir = AUDIT_HISTORY_DIR / store_name
        if not store_dir.exists():
            raise ValueError(f"未找到门店 {store_name} 的稽核历史")

        if audit_id:
            for f in store_dir.glob(f"*_{audit_id}.json"):
                return self._dict_to_audit_result(self._read_json(f))
            raise ValueError(f"未找到稽核记录 {audit_id}")
        else:
            files = sorted(store_dir.glob("*.json"), reverse=True)
            if not files:
                raise ValueError(f"门店 {store_name} 暂无稽核记录")
            return self._dict_to_audit_result(self._read_json(files[0]))

    def list_audit_history(self, store_name: str = None) -> List[Dict]:
        if store_name:
            store_dir = AUDIT_HISTORY_DIR / store_name
            if not store_dir.exists():
                return []
            files = sorted(store_dir.glob("*.json"), reverse=True)
            history = []
            for f in files:
                data = self._read_json(f)
                history.append({
                    "audit_id": data.get("audit_id", ""),
                    "audit_date": data.get("audit_date", ""),
                    "store_name": data.get("store_name", ""),
                    "total_orders": data.get("total_orders", 0),
                    "total_anomalies": data.get("total_anomalies", 0),
                    "critical_count": data.get("critical_count", 0),
                    "warning_count": data.get("warning_count", 0),
                    "ignore_count": data.get("ignore_count", 0),
                    "total_underprice_amount": data.get("total_underprice_amount", 0),
                    "created_at": data.get("created_at", ""),
                })
            return history
        else:
            all_history = []
            if AUDIT_HISTORY_DIR.exists():
                for store_dir in AUDIT_HISTORY_DIR.iterdir():
                    if store_dir.is_dir():
                        all_history.extend(self.list_audit_history(store_dir.name))
            all_history.sort(key=lambda x: x["audit_date"], reverse=True)
            return all_history

    def update_anomaly(
        self,
        store_name: str,
        audit_id: str,
        anomaly_id: str,
        severity: SeverityLevel = None,
        manual_note: str = None,
        is_resolved: bool = None,
    ) -> PriceAnomaly:
        result = self.load_audit_result(store_name, audit_id)
        target = None
        for a in result.anomalies:
            if a.anomaly_id == anomaly_id:
                target = a
                break

        if not target:
            raise ValueError(f"未找到异常记录 {anomaly_id}")

        if severity is not None:
            target.severity = severity
        if manual_note is not None:
            target.manual_note = manual_note
        if is_resolved is not None:
            target.is_resolved = is_resolved

        result.critical_count = sum(1 for a in result.anomalies if a.severity == SeverityLevel.CRITICAL)
        result.warning_count = sum(1 for a in result.anomalies if a.severity == SeverityLevel.WARNING)
        result.ignore_count = sum(1 for a in result.anomalies if a.severity == SeverityLevel.IGNORE)

        self.save_audit_result(result)
        return target

    def get_monthly_summary(self, year: int, month: int, detailed: bool = True) -> Dict:
        summary = {
            "year": year,
            "month": month,
            "total_audits": 0,
            "total_orders": 0,
            "total_anomalies": 0,
            "critical_count": 0,
            "warning_count": 0,
            "ignore_count": 0,
            "total_underprice_amount": 0.0,
            "stores": {},
            "anomaly_type_ranking": [],
            "project_ranking": [],
            "consultant_ranking": [],
            "doctor_ranking": [],
        }

        month_str = f"{year:04d}-{month:02d}"

        all_anomalies = []

        if AUDIT_HISTORY_DIR.exists():
            for store_dir in AUDIT_HISTORY_DIR.iterdir():
                if not store_dir.is_dir():
                    continue

                store_name = store_dir.name
                store_stats = {
                    "audits": 0,
                    "orders": 0,
                    "anomalies": 0,
                    "critical": 0,
                    "warning": 0,
                    "ignore": 0,
                    "underprice_amount": 0.0,
                }

                for f in store_dir.glob("*.json"):
                    if f.name.startswith(month_str):
                        data = self._read_json(f)
                        store_stats["audits"] += 1
                        store_stats["orders"] += data.get("total_orders", 0)
                        store_stats["anomalies"] += data.get("total_anomalies", 0)
                        store_stats["critical"] += data.get("critical_count", 0)
                        store_stats["warning"] += data.get("warning_count", 0)
                        store_stats["ignore"] += data.get("ignore_count", 0)
                        store_stats["underprice_amount"] += data.get("total_underprice_amount", 0)

                        if detailed:
                            for anomaly in data.get("anomalies", []):
                                all_anomalies.append(anomaly)

                if store_stats["audits"] > 0:
                    summary["stores"][store_name] = store_stats
                    summary["total_audits"] += store_stats["audits"]
                    summary["total_orders"] += store_stats["orders"]
                    summary["total_anomalies"] += store_stats["anomalies"]
                    summary["critical_count"] += store_stats["critical"]
                    summary["warning_count"] += store_stats["warning"]
                    summary["ignore_count"] += store_stats["ignore"]
                    summary["total_underprice_amount"] += store_stats["underprice_amount"]

        if detailed and all_anomalies:
            summary["anomaly_type_ranking"] = self._rank_by_type(all_anomalies)
            summary["project_ranking"] = self._rank_by_project(all_anomalies)
            summary["consultant_ranking"] = self._rank_by_consultant(all_anomalies)
            summary["doctor_ranking"] = self._rank_by_doctor(all_anomalies)

        return summary

    def _rank_by_type(self, anomalies: List[Dict]) -> List[Dict]:
        type_stats = defaultdict(lambda: {"count": 0, "critical": 0, "warning": 0})
        for a in anomalies:
            atype = a.get("anomaly_type", "未知")
            severity = a.get("severity", "")
            type_stats[atype]["count"] += 1
            if severity == "严重":
                type_stats[atype]["critical"] += 1
            elif severity == "提醒":
                type_stats[atype]["warning"] += 1

        ranking = []
        for atype, stats in sorted(type_stats.items(), key=lambda x: -x[1]["count"]):
            ranking.append({
                "type": atype,
                "count": stats["count"],
                "critical": stats["critical"],
                "warning": stats["warning"],
            })
        return ranking

    def _rank_by_project(self, anomalies: List[Dict]) -> List[Dict]:
        project_stats = defaultdict(lambda: {
            "count": 0, "critical": 0, "warning": 0, "underprice_amount": 0.0
        })
        for a in anomalies:
            project = a.get("matched_standard_name", a.get("project_name", "未知"))
            severity = a.get("severity", "")
            atype = a.get("anomaly_type", "")
            project_stats[project]["count"] += 1
            if severity == "严重":
                project_stats[project]["critical"] += 1
            elif severity == "提醒":
                project_stats[project]["warning"] += 1
            if atype == "低于底价":
                project_stats[project]["underprice_amount"] += abs(a.get("diff_value", 0))

        ranking = []
        for project, stats in sorted(project_stats.items(), key=lambda x: -x[1]["count"]):
            ranking.append({
                "project": project,
                "count": stats["count"],
                "critical": stats["critical"],
                "warning": stats["warning"],
                "underprice_amount": round(stats["underprice_amount"], 2),
            })
        return ranking

    def _rank_by_consultant(self, anomalies: List[Dict]) -> List[Dict]:
        consultant_stats = defaultdict(lambda: {
            "count": 0, "critical": 0, "warning": 0, "underprice_amount": 0.0
        })
        for a in anomalies:
            consultant = a.get("consultant", "")
            if not consultant:
                continue
            severity = a.get("severity", "")
            atype = a.get("anomaly_type", "")
            consultant_stats[consultant]["count"] += 1
            if severity == "严重":
                consultant_stats[consultant]["critical"] += 1
            elif severity == "提醒":
                consultant_stats[consultant]["warning"] += 1
            if atype == "低于底价":
                consultant_stats[consultant]["underprice_amount"] += abs(a.get("diff_value", 0))

        ranking = []
        for consultant, stats in sorted(consultant_stats.items(), key=lambda x: -x[1]["count"]):
            ranking.append({
                "consultant": consultant,
                "count": stats["count"],
                "critical": stats["critical"],
                "warning": stats["warning"],
                "underprice_amount": round(stats["underprice_amount"], 2),
            })
        return ranking

    def _rank_by_doctor(self, anomalies: List[Dict]) -> List[Dict]:
        doctor_stats = defaultdict(lambda: {
            "count": 0, "critical": 0, "warning": 0, "underprice_amount": 0.0
        })
        for a in anomalies:
            doctor = a.get("doctor", "")
            if not doctor:
                continue
            severity = a.get("severity", "")
            atype = a.get("anomaly_type", "")
            doctor_stats[doctor]["count"] += 1
            if severity == "严重":
                doctor_stats[doctor]["critical"] += 1
            elif severity == "提醒":
                doctor_stats[doctor]["warning"] += 1
            if atype == "低于底价":
                doctor_stats[doctor]["underprice_amount"] += abs(a.get("diff_value", 0))

        ranking = []
        for doctor, stats in sorted(doctor_stats.items(), key=lambda x: -x[1]["count"]):
            ranking.append({
                "doctor": doctor,
                "count": stats["count"],
                "critical": stats["critical"],
                "warning": stats["warning"],
                "underprice_amount": round(stats["underprice_amount"], 2),
            })
        return ranking

    def _audit_result_to_dict(self, result: AuditResult) -> Dict:
        return {
            "audit_id": result.audit_id,
            "audit_date": result.audit_date,
            "store_name": result.store_name,
            "total_orders": result.total_orders,
            "total_anomalies": result.total_anomalies,
            "critical_count": result.critical_count,
            "warning_count": result.warning_count,
            "ignore_count": result.ignore_count,
            "total_underprice_amount": result.total_underprice_amount,
            "created_at": result.created_at,
            "anomalies": [self._anomaly_to_dict(a) for a in result.anomalies],
        }

    def _anomaly_to_dict(self, anomaly: PriceAnomaly) -> Dict:
        return {
            "anomaly_id": anomaly.anomaly_id,
            "order_id": anomaly.order_id,
            "store_name": anomaly.store_name,
            "project_name": anomaly.project_name,
            "matched_standard_code": anomaly.matched_standard_code,
            "matched_standard_name": anomaly.matched_standard_name,
            "transaction_date": anomaly.transaction_date,
            "anomaly_type": anomaly.anomaly_type,
            "description": anomaly.description,
            "standard_value": anomaly.standard_value,
            "actual_value": anomaly.actual_value,
            "diff_value": anomaly.diff_value,
            "diff_percent": anomaly.diff_percent,
            "severity": anomaly.severity.value if isinstance(anomaly.severity, SeverityLevel) else anomaly.severity,
            "consultant": anomaly.consultant,
            "doctor": anomaly.doctor,
            "manual_note": anomaly.manual_note,
            "is_resolved": anomaly.is_resolved,
        }

    def _dict_to_audit_result(self, data: Dict) -> AuditResult:
        anomalies = [self._dict_to_anomaly(a) for a in data.get("anomalies", [])]
        return AuditResult(
            audit_id=data.get("audit_id", ""),
            audit_date=data.get("audit_date", ""),
            store_name=data.get("store_name", ""),
            total_orders=data.get("total_orders", 0),
            total_anomalies=data.get("total_anomalies", 0),
            critical_count=data.get("critical_count", 0),
            warning_count=data.get("warning_count", 0),
            ignore_count=data.get("ignore_count", 0),
            total_underprice_amount=data.get("total_underprice_amount", 0.0),
            anomalies=anomalies,
            created_at=data.get("created_at", ""),
        )

    def _dict_to_anomaly(self, data: Dict) -> PriceAnomaly:
        severity = data.get("severity", "")
        if isinstance(severity, str):
            for s in SeverityLevel:
                if s.value == severity:
                    severity = s
                    break

        return PriceAnomaly(
            anomaly_id=data.get("anomaly_id", ""),
            order_id=data.get("order_id", ""),
            store_name=data.get("store_name", ""),
            project_name=data.get("project_name", ""),
            matched_standard_code=data.get("matched_standard_code", ""),
            matched_standard_name=data.get("matched_standard_name", ""),
            transaction_date=data.get("transaction_date", ""),
            anomaly_type=data.get("anomaly_type", ""),
            description=data.get("description", ""),
            standard_value=data.get("standard_value", 0.0),
            actual_value=data.get("actual_value", 0.0),
            diff_value=data.get("diff_value", 0.0),
            diff_percent=data.get("diff_percent", 0.0),
            severity=severity,
            consultant=data.get("consultant", ""),
            doctor=data.get("doctor", ""),
            manual_note=data.get("manual_note", ""),
            is_resolved=data.get("is_resolved", False),
        )

    def _read_json(self, path: Path) -> Dict:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
