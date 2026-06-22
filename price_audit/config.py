import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

DATA_DIR = BASE_DIR / "data"
STANDARD_PRICE_DIR = DATA_DIR / "standard"
TRANSACTION_DIR = DATA_DIR / "transactions"
AUDIT_HISTORY_DIR = DATA_DIR / "audit_history"
REPORTS_DIR = DATA_DIR / "reports"
ALIASES_FILE = DATA_DIR / "aliases.json"
CONFIG_FILE = DATA_DIR / "config.json"

SEVERITY_THRESHOLDS = {
    "underprice_critical": 0.10,
    "underprice_warning": 0.05,
    "fee_deviation_critical": 0.20,
    "fee_deviation_warning": 0.10,
}

FREQUENT_CHANGE_THRESHOLD = 3


def ensure_dirs():
    for dir_path in [
        DATA_DIR,
        STANDARD_PRICE_DIR,
        TRANSACTION_DIR,
        AUDIT_HISTORY_DIR,
        REPORTS_DIR,
    ]:
        dir_path.mkdir(parents=True, exist_ok=True)
