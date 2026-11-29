"""Reproducible portfolio analytics. Values are exposure, never promised savings."""

from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from agent.data import repository, quarter, ref
from agent.rules import rupees, shelf_life, scheme_check
from agent.config import SNAPSHOT, RULE_SOURCES, CDC_DAYS, OVERSTOCK_MONTHS


@lru_cache(maxsize=1)
def quarterly_metrics():
    db = repository()
    totals = {}
    for r in db.tables["primary_sales"]:
        q = quarter(date.fromisoformat(r["invoice_date"]))
        t = totals.setdefault(
            q,
            {
                "quarter": q,
                "sales_cents": 0,
                "free_cents": 0,
                "ordered": 0,
                "supplied": 0,
                "unfilled": 0,
                "unfilled_cents": 0,
                "expiry_cents": 0,
                "sales_rows": [],
                "claim_rows": [],
            },
        )
        price = db.skus[r["sku_code"]]["pts_inr_cents"]
        t["sales_cents"] += r["invoiced_qty"] * price
        t["free_cents"] += r["free_qty"] * price
        t["sales_rows"].append(r["_source_row"])
    for o in db.orders.values():
        t = totals[o["quarter"]]
        t["ordered"] += o["ordered"]
        t["supplied"] += o["supplied"]
        shortage = max(0, o["ordered"] - o["supplied"])
        t["unfilled"] += shortage
        t["unfilled_cents"] += shortage * db.skus[o["sku_code"]]["pts_inr_cents"]
    for r in db.tables["expiry_claims"]:
        if r["claim_type"] not in ("Near expiry", "Expired"):
            continue
        q = quarter(date.fromisoformat(r["claim_date"]))
        if q in totals:
            totals[q]["expiry_cents"] += r["qty_claimed"] * db.skus[r["sku_code"]]["pts_inr_cents"]
            totals[q]["claim_rows"].append(r["_source_row"])
    return totals


def metric_view(t):
    return {
        "quarter": t["quarter"],
        "sales_inr": rupees(t["sales_cents"]),
        "free_goods_inr": rupees(t["free_cents"]),
        "fill_pct": round(100 * t["supplied"] / t["ordered"], 4) if t["ordered"] else None,
        "expiry_claims_inr": rupees(t["expiry_cents"]),
        "unfilled_order_exposure_inr": rupees(t["unfilled_cents"]),
        "ordered_packs": t["ordered"],
        "supplied_packs": t["supplied"],
        **scheme_check(t["sales_cents"], t["free_cents"]),
    }


def review_scheme(request):
    q = request.get("quarter") or sorted(quarterly_metrics())[-1]
    t = quarterly_metrics().get(q)
    if not t:
        return {
            "status": "not_found",
            "summary": "Quarter not present in this extract.",
            "items": [],
            "evidence": [],
        }
    db = repository()
    buckets = defaultdict(lambda: {"sales": 0, "free": 0, "last_month": 0, "last_nine_days": 0})
    for r in db.tables["primary_sales"]:
        d = date.fromisoformat(r["invoice_date"])
        if quarter(d) != q:
            continue
        price = db.skus[r["sku_code"]]["pts_inr_cents"]
        b = buckets[r["sku_code"]]
        value = r["invoiced_qty"] * price
        b["sales"] += value
        b["free"] += r["free_qty"] * price
        if d.month in (3, 6, 9, 12):
            b["last_month"] += value
            import calendar

            if d.day > calendar.monthrange(d.year, d.month)[1] - 9:
                b["last_nine_days"] += value
    items = [
        {
            "sku_code": sku,
            "product": db.skus[sku]["product_description"],
            "sales_inr": rupees(b["sales"]),
            "free_goods_inr": rupees(b["free"]),
            "free_goods_pct": round(100 * b["free"] / b["sales"], 2) if b["sales"] else None,
            "evidence": [ref(db.skus[sku])],
        }
        for sku, b in buckets.items()
    ]
    metrics = metric_view(t)
    metrics["last_month_sales_pct"] = round(
        sum(b["last_month"] for b in buckets.values()) / t["sales_cents"] * 100, 2
    )
    metrics["final_nine_days_sales_pct"] = round(
        sum(b["last_nine_days"] for b in buckets.values()) / t["sales_cents"] * 100, 2
    )
    return {
        "status": "needs_review" if metrics["above_cap"] else "information",
        "quarter": q,
        "summary": "Actual portfolio free-goods spend exceeds the benchmark; inspect the CFO exception approval."
        if metrics["above_cap"]
        else "Actual portfolio free-goods spend is within the benchmark. This does not establish stock-norm compliance.",
        "metrics": metrics,
        "items": sorted(items, key=lambda x: -x["free_goods_inr"]),
        "evidence": [
            {
                "file": "primary_sales.csv",
                "rows": t["sales_rows"],
                "filter": f"invoice fiscal quarter {q}; exact export duplicates removed",
            },
            {
                "file": "expiry_claims.csv",
                "rows": t["claim_rows"],
                "filter": "Near expiry and Expired claims logged in selected quarter",
            },
        ],
        "policy_sources": [RULE_SOURCES["scheme"], RULE_SOURCES["stock_norm"]],
        "warnings": [
            "The cap applies to the whole portfolio quarter, not to each SKU independently.",
            "Above-cap spend may have approved exceptions; it is not automatically unauthorized.",
            "Secondary sales and stockist stock are unavailable. The 2.5-month rule remains unverified.",
            "PTS exposure is not margin savings. Plans and actuals must not be combined.",
        ],
    }


def review_inventory(request):
    db = repository()
    at = request.get("snapshot_date") or SNAPSHOT
    cnf = request.get("cnf_code", "CF-N02")
    sku_filter = request.get("sku_code", "")
    rows = [r for r in db.tables["cnf_stock_snapshot"] if r["snapshot_date"] == at]
    if not rows or cnf not in {r["cnf_code"] for r in rows}:
        return {
            "status": "not_found",
            "summary": "Exact snapshot/location not found. No current stock is inferred.",
            "items": [],
            "evidence": [],
        }
    groups = defaultdict(list)
    for r in rows:
        groups[(r["cnf_code"], r["sku_code"])].append(r)
    retention = request.get("donor_keep_months", OVERSTOCK_MONTHS)
    items = []
    total_cents = 0
    below_cents = 0
    for (loc, sku), batch_rows in sorted(groups.items()):
        if loc != cnf or (sku_filter and sku != sku_filter):
            continue
        master = db.skus[sku]
        price = master["pts_inr_cents"]
        qty = sum(r["qty_on_hand_packs"] for r in batch_rows)
        outward = max(r["avg_monthly_outward_packs"] for r in batch_rows)
        batches = []
        evidence = [ref(master)]
        for r in batch_rows:
            evidence.append(ref(r))
            if not r["batch_no"] or not r["qty_on_hand_packs"]:
                continue
            b = db.batches.get(r["batch_no"])
            if b:
                evidence.append(ref(b))
            life = shelf_life(
                date.fromisoformat(b["mfg_date"]) if b else None,
                date.fromisoformat(r["expiry_date"]),
                date.fromisoformat(at),
            )
            if life["rsl_pct"] is not None and life["rsl_pct"] < 60:
                below_cents += r["qty_on_hand_packs"] * price
            batches.append(
                {
                    "batch_no": r["batch_no"],
                    "qty": r["qty_on_hand_packs"],
                    "expiry_date": r["expiry_date"],
                    **life,
                }
            )
        candidates = []
        if qty == 0:
            for (donor, donor_sku), donor_rows in groups.items():
                if donor_sku != sku or donor == cnf:
                    continue
                donor_total = sum(r["qty_on_hand_packs"] for r in donor_rows)
                rate = max(r["avg_monthly_outward_packs"] for r in donor_rows)
                if not rate:
                    continue
                surplus = max(0, int(donor_total - retention * rate))
                eligible = []
                for r in donor_rows:
                    b = db.batches.get(r["batch_no"])
                    if not b:
                        continue
                    life = shelf_life(
                        date.fromisoformat(b["mfg_date"]),
                        date.fromisoformat(b["expiry_date"]),
                        date.fromisoformat(at) + timedelta(days=CDC_DAYS),
                    )
                    if life["eligible"] and r["qty_on_hand_packs"]:
                        eligible.append(r)
                screened = min(surplus, sum(r["qty_on_hand_packs"] for r in eligible))
                if screened:
                    candidates.append(
                        {
                            "donor": donor,
                            "candidate_packs": screened,
                            "candidate_value_inr": rupees(screened * price),
                            "donor_keep_months": retention,
                            "evidence": [ref(r) for r in donor_rows]
                            + [ref(db.batches[r["batch_no"]]) for r in eligible],
                        }
                    )
        total_cents += qty * price
        items.append(
            {
                "sku_code": sku,
                "product": master["product_description"],
                "qty_on_hand": qty,
                "stock_value_inr": rupees(qty * price),
                "months_cover": round(qty / outward, 2) if outward else None,
                "monthly_outward": outward,
                "zero_stock": qty == 0,
                "overstock": qty > OVERSTOCK_MONTHS * outward if outward else None,
                "batches": batches,
                "candidates": candidates,
                "evidence": evidence,
            }
        )
    return {
        "status": "needs_review",
        "summary": "Review zero-stock items and donor candidates with Planning. All quantities are historical; no transfer is authorized.",
        "snapshot_date": at,
        "cnf_code": cnf,
        "items": items,
        "metrics": {
            "zero_stock_skus": sum(i["zero_stock"] for i in items),
            "sku_count": len(items),
            "stock_value_inr": rupees(total_cents),
            "below_rsl_screen_inr": rupees(below_cents),
            "overstock_skus": sum(i["overstock"] is True for i in items),
        },
        "evidence": [],
        "policy_sources": [RULE_SOURCES["rsl"], RULE_SOURCES["route"]],
        "warnings": [
            f"Donor retention of {retention:g} months is an editable planning assumption, not a policy requirement.",
            f"Candidates pass a {CDC_DAYS}-day return-to-CDC screen only. Add approvals and onward transit, then recheck shelf life and demand.",
            "Direct C&F-to-C&F transfers are prohibited. Candidate quantities are not promised recoveries.",
            "RSL uses actual batch duration provisionally. Confirm the operational denominator.",
        ],
    }


def overview():
    db = repository()
    quarters = [metric_view(t) for q, t in sorted(quarterly_metrics().items())]
    return {
        "snapshot_date": SNAPSHOT,
        "source_version": db.version,
        "quarters": quarters,
        "quality": db.quality,
        "evidence_method": "All primary values use SKU master PTS. Physical fill includes free packs; repeated order quantities count once. Source rows are available through each review export.",
    }
