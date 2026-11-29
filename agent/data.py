"""Load the immutable CSV snapshot once. Deduplicate BEFORE normalization."""

import csv
import hashlib
from collections import defaultdict
from datetime import datetime, date
from threading import Lock
from pathlib import Path
from agent.rules import cents

DATA = Path(__file__).resolve().parent.parent / "data"
FILES = (
    "sku_master",
    "batch_master",
    "stockist_master",
    "primary_sales",
    "expiry_claims",
    "cnf_stock_snapshot",
    "claim_emails",
)


def parse_date(value: str) -> date | None:
    if not value or value in ("NA", "-", "nan"):
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d-%b-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognized source date: {value}")


def quarter(d: date) -> str:
    return f"FY{(d.year + (d.month >= 4)) % 100:02d}Q{((d.month - 4) % 12) // 3 + 1}"


def invoice_key(value: str) -> str:
    return value.upper().replace("-", "/").strip()


def ref(row: dict) -> dict:
    return {
        "file": row["_file"],
        "row": row["_source_row"],
        "id": next(
            (
                row[k]
                for k in ("claim_no", "email_id", "invoice_no", "batch_no", "sku_code", "stockist_code")
                if row.get(k)
            ),
            "",
        ),
    }


class Repository:
    def __init__(self, directory=DATA):
        self.tables, self.raw, self.quality = {}, {}, {}
        digest = hashlib.sha256()
        for name in FILES:
            p = directory / f"{name}.csv"
            digest.update(p.read_bytes())
            with p.open(newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                seen, rows, original, duplicates = set(), [], {}, []
                for pos, row in enumerate(reader, 2):
                    original[pos] = dict(row)
                    identity = tuple(row.values())
                    if identity in seen:
                        duplicates.append(pos)
                        continue
                    seen.add(identity)
                    row = {k: v.strip() for k, v in row.items()}
                    row.update(_source_row=pos, _file=p.name)
                    for k in ("sku_code", "stockist_code", "batch_no", "cnf_code"):
                        if k in row:
                            row[k] = row[k].upper()
                    if "sku_code" in row:
                        row["sku_code"] = row["sku_code"].replace("PFL-", "PFL")
                    if row.get("cnf_code") == "CFE01":
                        row["cnf_code"] = "CF-E01"
                    for k in (
                        "invoice_date",
                        "claim_date",
                        "credit_note_date",
                        "mfg_date",
                        "expiry_date",
                        "expiry_date_as_claimed",
                        "snapshot_date",
                        "received_date",
                        "appointed_on",
                    ):
                        if k in row:
                            d = parse_date(row[k])
                            row[k] = d.isoformat() if d else ""
                    for k in (
                        "ordered_qty",
                        "invoiced_qty",
                        "free_qty",
                        "qty_claimed",
                        "qty_on_hand_packs",
                        "avg_monthly_outward_packs",
                        "batch_qty_packs",
                    ):
                        if k in row:
                            row[k] = int(float(row[k].replace(",", "") or 0))
                    for k in ("pts_inr", "claim_value_inr", "credit_value_inr", "net_value_inr", "mrp_inr"):
                        if k in row:
                            row[k + "_cents"] = cents(row[k]) if row[k] not in ("", "NA", "-") else 0
                    rows.append(row)
                self.tables[name] = rows
                self.raw[p.name] = original
                self.quality[name] = {
                    "raw": len(original),
                    "retained": len(rows),
                    "removed_exact_duplicates": len(duplicates),
                }
        self.version = digest.hexdigest()[:16]
        self.skus = {r["sku_code"]: r for r in self.tables["sku_master"]}
        self.batches = {r["batch_no"]: r for r in self.tables["batch_master"]}
        self.stockists = {r["stockist_code"]: r for r in self.tables["stockist_master"]}
        self.claims = {r["claim_no"]: r for r in self.tables["expiry_claims"]}
        self.emails = {r["email_id"]: r for r in self.tables["claim_emails"]}
        self.supply = defaultdict(list)
        self.prior = defaultdict(list)
        self.invoices = defaultdict(list)
        self.orders = {}
        for r in self.tables["primary_sales"]:
            self.supply[(r["stockist_code"], r["batch_no"])].append(r)
            self.invoices[invoice_key(r["invoice_no"])].append(r)
            key = (r["invoice_no"], r["stockist_code"], r["sku_code"])
            o = self.orders.setdefault(
                key,
                {
                    "ordered": r["ordered_qty"],
                    "supplied": 0,
                    "rows": [],
                    "quarter": quarter(date.fromisoformat(r["invoice_date"])),
                    "cnf_code": r["cnf_code"],
                    "sku_code": r["sku_code"],
                },
            )
            if r["ordered_qty"] and o["ordered"] and r["ordered_qty"] != o["ordered"]:
                raise ValueError(f"Conflicting order quantities in {key}")
            o["ordered"] = max(o["ordered"], r["ordered_qty"])
            o["supplied"] += r["invoiced_qty"] + r["free_qty"]
            o["rows"].append(r["_source_row"])
        for r in self.tables["expiry_claims"]:
            self.prior[(r["stockist_code"], r["batch_no"])].append(r)


_repository = None
_load_lock = Lock()


def repository() -> Repository:
    global _repository
    if _repository is None:
        with _load_lock:
            if _repository is None:
                _repository = Repository()
    return _repository
