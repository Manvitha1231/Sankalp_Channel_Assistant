"""Deterministic policy checks. No model, I/O, or floating-point money."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from agent.config import NE_DAYS, EXPIRED_DAYS, TRANSIT_DAYS, SETTLEMENT_DAYS, MIN_RSL, BLOCK_DAYS, SCHEME_CAP


def cents(value) -> int:
    return int((Decimal(str(value).replace(",", "")) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def rupees(value: int) -> float:
    return value / 100


def claim_window(kind: str, received: date, expiry: date | None, invoice: date | None = None) -> dict:
    if kind in ("Near expiry", "Expired"):
        if expiry is None:
            return {"status": "unknown", "reason": "Batch expiry evidence is missing."}
        delta = (received - expiry).days
        valid = -NE_DAYS <= delta <= 0 if kind == "Near expiry" else 0 <= delta <= EXPIRED_DAYS
        return {
            "status": "pass" if valid else "fail",
            "days_from_expiry": delta,
            "reason": "Within recorded claim-type window."
            if valid
            else "Outside recorded claim-type window; verify classification before action.",
        }
    if kind in ("Breakage in transit", "Short supply"):
        if invoice is None:
            return {"status": "unknown", "reason": "Original invoice date is missing."}
        valid = 0 <= (received - invoice).days <= TRANSIT_DAYS
        return {
            "status": "pass" if valid else "fail",
            "reason": "Within invoice window." if valid else "Outside invoice window.",
        }
    return {"status": "unknown", "reason": "Unsupported claim type; needs a person."}


def quantity_check(claimed: int, supplied: int | None, earlier_reserved: int = 0) -> dict:
    if supplied is None:
        return {
            "status": "unknown",
            "reason": "No supply evidence in this extract; archived history may be required.",
        }
    available = max(0, supplied - earlier_reserved)
    return {
        "status": "pass" if claimed <= available else "fail",
        "supplied_packs": supplied,
        "earlier_claimed_packs": earlier_reserved,
        "available_packs": available,
        "excess_packs": max(0, claimed - available),
        "reason": "Quantity within available extract supply."
        if claimed <= available
        else "Claim exceeds supply remaining after earlier non-rejected claims; investigate overlaps.",
    }


def shelf_life(manufactured: date | None, expiry: date, at: date) -> dict:
    days = (expiry - at).days
    total = (expiry - manufactured).days if manufactured else 0
    ratio = days / total if total > 0 else None
    eligible = days >= BLOCK_DAYS and ratio is not None and ratio >= MIN_RSL
    return {
        "days_to_expiry": days,
        "rsl_pct": round(ratio * 100, 2) if ratio is not None else None,
        "eligible": eligible,
        "blocked": days < BLOCK_DAYS,
        "status": "unknown" if ratio is None else "pass" if eligible else "fail",
    }


def scheme_check(sales_cents: int, free_cents: int) -> dict:
    return {
        "free_goods_pct": round(100 * free_cents / sales_cents, 4) if sales_cents else None,
        "above_cap": free_cents * 100 > sales_cents * int(SCHEME_CAP * 100),
        "excess_benchmark_inr": float(
            max(Decimal(0), Decimal(free_cents) - Decimal(sales_cents) * Decimal(str(SCHEME_CAP))) / 100
        ),
    }


def overdue(received: date, as_of: date) -> bool:
    return (as_of - received).days > SETTLEMENT_DAYS
