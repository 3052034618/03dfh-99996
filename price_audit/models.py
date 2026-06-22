from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional
from enum import Enum


class SeverityLevel(str, Enum):
    CRITICAL = "严重"
    WARNING = "提醒"
    IGNORE = "可忽略"


@dataclass
class StandardPrice:
    project_code: str
    project_name: str
    original_price: float
    floor_price: float
    doctor_fee: float = 0.0
    anesthesia_fee: float = 0.0
    material_fee: float = 0.0
    category: str = ""
    aliases: List[str] = field(default_factory=list)


@dataclass
class TransactionRecord:
    store_name: str
    order_id: str
    transaction_date: str
    project_name: str
    original_price: float
    transaction_price: float
    doctor_fee: float = 0.0
    anesthesia_fee: float = 0.0
    material_fee: float = 0.0
    consultant: str = ""
    doctor: str = ""
    customer_name: str = ""
    remarks: str = ""


@dataclass
class PriceAnomaly:
    anomaly_id: str
    order_id: str
    store_name: str
    project_name: str
    matched_standard_code: str
    matched_standard_name: str
    transaction_date: str
    anomaly_type: str
    description: str
    standard_value: float
    actual_value: float
    diff_value: float
    diff_percent: float
    severity: SeverityLevel
    consultant: str = ""
    doctor: str = ""
    manual_note: str = ""
    is_resolved: bool = False


@dataclass
class AuditResult:
    audit_id: str
    audit_date: str
    store_name: str
    total_orders: int = 0
    total_anomalies: int = 0
    critical_count: int = 0
    warning_count: int = 0
    ignore_count: int = 0
    total_underprice_amount: float = 0.0
    anomalies: List[PriceAnomaly] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


@dataclass
class PriceChangeStat:
    project_name: str
    project_code: str
    change_count: int
    price_range: str
    avg_price: float
    standard_price: float
    min_price: float = 0.0
    max_price: float = 0.0
    order_count: int = 0
    consultants: List[str] = field(default_factory=list)
    doctors: List[str] = field(default_factory=list)
    date_range: str = ""
    is_frequent: bool = False


@dataclass
class StandardVersionInfo:
    version_id: str
    version_name: str
    created_at: str
    project_count: int
    file_path: str


@dataclass
class StandardPriceDiff:
    project_code: str
    project_name: str
    field_name: str
    old_value: float
    new_value: float
    diff_value: float
    diff_percent: float


@dataclass
class StandardVersionDiff:
    old_version: str
    new_version: str
    total_changes: int
    new_projects: List[str]
    removed_projects: List[str]
    price_changes: List[StandardPriceDiff]
    fee_changes: List[StandardPriceDiff]


@dataclass
class PriceChangeAnalysisResult:
    store_name: str
    start_date: str
    end_date: str
    total_projects: int
    total_orders: int
    changed_projects: int
    frequent_change_projects: List[PriceChangeStat]
    all_change_stats: List[PriceChangeStat]
