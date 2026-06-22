import re
import uuid
from typing import List, Tuple
from datetime import datetime


def generate_id(prefix: str = "") -> str:
    uid = str(uuid.uuid4())[:8]
    return f"{prefix}{uid}" if prefix else uid


def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = text.strip().lower()
    text = re.sub(r'[\s\-_·•、，。,.()（）【】\[\]《》""''`~]', '', text)
    return text


def parse_date(date_str: str) -> str:
    if not date_str:
        return ""
    date_formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y年%m月%d日",
        "%m-%d-%Y",
        "%m/%d/%Y",
    ]
    for fmt in date_formats:
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return date_str.strip()


def parse_float(value) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    s = s.replace("¥", "").replace("￥", "").replace(",", "").replace("元", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def calc_diff_percent(standard: float, actual: float) -> float:
    if standard == 0:
        return 0.0
    return (actual - standard) / standard


def format_price(price: float) -> str:
    return f"¥{price:,.2f}"


def is_date_in_range(date_str: str, start_date: str = None, end_date: str = None) -> bool:
    if not date_str:
        return False
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return False

    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d")
            if dt < start:
                return False
        except ValueError:
            pass

    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d")
            if dt > end:
                return False
        except ValueError:
            pass

    return True
