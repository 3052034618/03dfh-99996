import csv
import json
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime

from .models import StandardPrice, TransactionRecord
from .utils import parse_date, parse_float, normalize_text
from .config import STANDARD_PRICE_DIR, TRANSACTION_DIR
from .matcher import AliasMatcher


class DataImporter:
    def __init__(self):
        self.alias_matcher = AliasMatcher()

    def import_standard_prices(self, file_path: str) -> Tuple[List[StandardPrice], int]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        prices = []
        count = 0

        if path.suffix.lower() in [".csv"]:
            prices = self._read_standard_csv(path)
        elif path.suffix.lower() in [".json"]:
            prices = self._read_standard_json(path)
        elif path.suffix.lower() in [".xlsx", ".xls"]:
            prices = self._read_standard_excel(path)
        else:
            raise ValueError(f"不支持的文件格式: {path.suffix}")

        for p in prices:
            self.alias_matcher.add_alias(p.project_code, p.project_name, p.project_name)
            for alias in p.aliases:
                self.alias_matcher.add_alias(p.project_code, p.project_name, alias)

        self.alias_matcher.save_aliases()

        save_path = STANDARD_PRICE_DIR / f"standard_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        STANDARD_PRICE_DIR.mkdir(parents=True, exist_ok=True)
        self._save_standard_json(prices, save_path)

        latest_path = STANDARD_PRICE_DIR / "latest.json"
        self._save_standard_json(prices, latest_path)

        return prices, len(prices)

    def import_transactions(self, file_path: str, store_name: str = None) -> Tuple[List[TransactionRecord], int]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        records = []

        if path.suffix.lower() in [".csv"]:
            records = self._read_transaction_csv(path)
        elif path.suffix.lower() in [".json"]:
            records = self._read_transaction_json(path)
        elif path.suffix.lower() in [".xlsx", ".xls"]:
            records = self._read_transaction_excel(path)
        else:
            raise ValueError(f"不支持的文件格式: {path.suffix}")

        if store_name:
            for r in records:
                if not r.store_name:
                    r.store_name = store_name

        if records and not records[0].store_name:
            store = path.stem.split("_")[0]
            for r in records:
                r.store_name = store

        store_dir = TRANSACTION_DIR / records[0].store_name
        store_dir.mkdir(parents=True, exist_ok=True)

        save_path = store_dir / f"transactions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        self._save_transaction_json(records, save_path)

        latest_path = store_dir / "latest.json"
        self._save_transaction_json(records, latest_path)

        return records, len(records)

    def _read_standard_csv(self, path: Path) -> List[StandardPrice]:
        prices = []
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                aliases_str = row.get("别名", row.get("aliases", ""))
                aliases = [a.strip() for a in aliases_str.split(",") if a.strip()] if aliases_str else []

                price = StandardPrice(
                    project_code=row.get("项目编码", row.get("code", "")).strip(),
                    project_name=row.get("项目名称", row.get("name", "")).strip(),
                    original_price=parse_float(row.get("标准价", row.get("original_price", 0))),
                    floor_price=parse_float(row.get("底价", row.get("floor_price", 0))),
                    doctor_fee=parse_float(row.get("医生费", row.get("doctor_fee", 0))),
                    anesthesia_fee=parse_float(row.get("麻药费", row.get("anesthesia_fee", 0))),
                    material_fee=parse_float(row.get("耗材费", row.get("material_fee", 0))),
                    category=row.get("分类", row.get("category", "")).strip(),
                    aliases=aliases,
                )
                if price.project_code and price.project_name:
                    prices.append(price)
        return prices

    def _read_standard_json(self, path: Path) -> List[StandardPrice]:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        items = data if isinstance(data, list) else data.get("prices", data.get("standards", []))
        prices = []
        for item in items:
            price = StandardPrice(
                project_code=item.get("project_code", item.get("code", "")).strip(),
                project_name=item.get("project_name", item.get("name", "")).strip(),
                original_price=parse_float(item.get("original_price", item.get("price", 0))),
                floor_price=parse_float(item.get("floor_price", item.get("floor", 0))),
                doctor_fee=parse_float(item.get("doctor_fee", 0)),
                anesthesia_fee=parse_float(item.get("anesthesia_fee", 0)),
                material_fee=parse_float(item.get("material_fee", 0)),
                category=item.get("category", "").strip(),
                aliases=item.get("aliases", []),
            )
            if price.project_code and price.project_name:
                prices.append(price)
        return prices

    def _read_standard_excel(self, path: Path) -> List[StandardPrice]:
        try:
            import openpyxl
        except ImportError:
            raise ImportError("需要安装 openpyxl 才能读取 Excel 文件: pip install openpyxl")

        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.active

        prices = []
        headers = {}
        for i, cell in enumerate(ws[1]):
            headers[cell.value] = i

        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0]:
                continue

            def get_val(col_names, default=""):
                for name in col_names:
                    if name in headers:
                        val = row[headers[name]]
                        return val if val is not None else default
                return default

            aliases_str = get_val(["别名", "aliases"], "")
            aliases = [a.strip() for a in str(aliases_str).split(",") if a.strip()] if aliases_str else []

            price = StandardPrice(
                project_code=str(get_val(["项目编码", "code"], "")).strip(),
                project_name=str(get_val(["项目名称", "name"], "")).strip(),
                original_price=parse_float(get_val(["标准价", "原价", "original_price", "price"], 0)),
                floor_price=parse_float(get_val(["底价", "最低限价", "floor_price", "floor"], 0)),
                doctor_fee=parse_float(get_val(["医生费", "doctor_fee"], 0)),
                anesthesia_fee=parse_float(get_val(["麻药费", "麻醉费", "anesthesia_fee"], 0)),
                material_fee=parse_float(get_val(["耗材费", "material_fee"], 0)),
                category=str(get_val(["分类", "category"], "")).strip(),
                aliases=aliases,
            )
            if price.project_code and price.project_name:
                prices.append(price)

        wb.close()
        return prices

    def _read_transaction_csv(self, path: Path) -> List[TransactionRecord]:
        records = []
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                record = TransactionRecord(
                    store_name=row.get("门店", row.get("store_name", "")).strip(),
                    order_id=row.get("订单号", row.get("order_id", "")).strip(),
                    transaction_date=parse_date(row.get("日期", row.get("transaction_date", ""))),
                    project_name=row.get("项目名称", row.get("project_name", "")).strip(),
                    original_price=parse_float(row.get("原价", row.get("original_price", 0))),
                    transaction_price=parse_float(row.get("成交价", row.get("transaction_price", 0))),
                    doctor_fee=parse_float(row.get("医生费", row.get("doctor_fee", 0))),
                    anesthesia_fee=parse_float(row.get("麻药费", row.get("anesthesia_fee", 0))),
                    material_fee=parse_float(row.get("耗材费", row.get("material_fee", 0))),
                    consultant=row.get("咨询师", row.get("consultant", "")).strip(),
                    doctor=row.get("医生", row.get("doctor", "")).strip(),
                    customer_name=row.get("客户姓名", row.get("customer_name", "")).strip(),
                    remarks=row.get("备注", row.get("remarks", "")).strip(),
                )
                if record.order_id and record.project_name:
                    records.append(record)
        return records

    def _read_transaction_json(self, path: Path) -> List[TransactionRecord]:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        items = data if isinstance(data, list) else data.get("transactions", data.get("records", []))
        records = []
        for item in items:
            record = TransactionRecord(
                store_name=item.get("store_name", item.get("store", "")).strip(),
                order_id=item.get("order_id", item.get("id", "")).strip(),
                transaction_date=parse_date(item.get("transaction_date", item.get("date", ""))),
                project_name=item.get("project_name", item.get("project", "")).strip(),
                original_price=parse_float(item.get("original_price", item.get("list_price", 0))),
                transaction_price=parse_float(item.get("transaction_price", item.get("actual_price", 0))),
                doctor_fee=parse_float(item.get("doctor_fee", 0)),
                anesthesia_fee=parse_float(item.get("anesthesia_fee", 0)),
                material_fee=parse_float(item.get("material_fee", 0)),
                consultant=item.get("consultant", "").strip(),
                doctor=item.get("doctor", "").strip(),
                customer_name=item.get("customer_name", "").strip(),
                remarks=item.get("remarks", "").strip(),
            )
            if record.order_id and record.project_name:
                records.append(record)
        return records

    def _read_transaction_excel(self, path: Path) -> List[TransactionRecord]:
        try:
            import openpyxl
        except ImportError:
            raise ImportError("需要安装 openpyxl 才能读取 Excel 文件: pip install openpyxl")

        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.active

        records = []
        headers = {}
        for i, cell in enumerate(ws[1]):
            headers[cell.value] = i

        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0]:
                continue

            def get_val(col_names, default=""):
                for name in col_names:
                    if name in headers:
                        val = row[headers[name]]
                        return val if val is not None else default
                return default

            record = TransactionRecord(
                store_name=str(get_val(["门店", "store_name", "店铺"], "")).strip(),
                order_id=str(get_val(["订单号", "order_id", "订单编号"], "")).strip(),
                transaction_date=parse_date(str(get_val(["日期", "transaction_date", "成交日期"], ""))),
                project_name=str(get_val(["项目名称", "project_name", "项目"], "")).strip(),
                original_price=parse_float(get_val(["原价", "original_price", "标价"], 0)),
                transaction_price=parse_float(get_val(["成交价", "transaction_price", "实收金额"], 0)),
                doctor_fee=parse_float(get_val(["医生费", "doctor_fee"], 0)),
                anesthesia_fee=parse_float(get_val(["麻药费", "麻醉费", "anesthesia_fee"], 0)),
                material_fee=parse_float(get_val(["耗材费", "material_fee"], 0)),
                consultant=str(get_val(["咨询师", "consultant", "顾问"], "")).strip(),
                doctor=str(get_val(["医生", "doctor", "医师"], "")).strip(),
                customer_name=str(get_val(["客户姓名", "customer_name", "顾客"], "")).strip(),
                remarks=str(get_val(["备注", "remarks", "说明"], "")).strip(),
            )
            if record.order_id and record.project_name:
                records.append(record)

        wb.close()
        return records

    def _save_standard_json(self, prices: List[StandardPrice], path: Path):
        data = []
        for p in prices:
            data.append({
                "project_code": p.project_code,
                "project_name": p.project_name,
                "original_price": p.original_price,
                "floor_price": p.floor_price,
                "doctor_fee": p.doctor_fee,
                "anesthesia_fee": p.anesthesia_fee,
                "material_fee": p.material_fee,
                "category": p.category,
                "aliases": p.aliases,
            })
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _save_transaction_json(self, records: List[TransactionRecord], path: Path):
        data = []
        for r in records:
            data.append({
                "store_name": r.store_name,
                "order_id": r.order_id,
                "transaction_date": r.transaction_date,
                "project_name": r.project_name,
                "original_price": r.original_price,
                "transaction_price": r.transaction_price,
                "doctor_fee": r.doctor_fee,
                "anesthesia_fee": r.anesthesia_fee,
                "material_fee": r.material_fee,
                "consultant": r.consultant,
                "doctor": r.doctor,
                "customer_name": r.customer_name,
                "remarks": r.remarks,
            })
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load_latest_standards(self) -> List[StandardPrice]:
        latest_path = STANDARD_PRICE_DIR / "latest.json"
        if not latest_path.exists():
            return []
        return self._read_standard_json(latest_path)

    def load_latest_transactions(self, store_name: str) -> List[TransactionRecord]:
        latest_path = TRANSACTION_DIR / store_name / "latest.json"
        if not latest_path.exists():
            return []
        return self._read_transaction_json(latest_path)

    def list_stores(self) -> List[str]:
        if not TRANSACTION_DIR.exists():
            return []
        stores = []
        for d in TRANSACTION_DIR.iterdir():
            if d.is_dir():
                stores.append(d.name)
        return sorted(stores)
