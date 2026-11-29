from datetime import date, timedelta
import pytest
from agent.rules import claim_window, quantity_check, shelf_life, scheme_check, overdue, cents


@pytest.mark.parametrize(
    "kind,offset,expected",
    [
        ("Near expiry", -91, "fail"),
        ("Near expiry", -90, "pass"),
        ("Near expiry", 0, "pass"),
        ("Near expiry", 1, "fail"),
        ("Expired", -1, "fail"),
        ("Expired", 0, "pass"),
        ("Expired", 90, "pass"),
        ("Expired", 91, "fail"),
    ],
)
def test_window_boundaries(kind, offset, expected):
    expiry = date(2026, 9, 30)
    assert claim_window(kind, expiry + timedelta(days=offset), expiry)["status"] == expected


@pytest.mark.parametrize("delta,expected", [(-1, "fail"), (0, "pass"), (7, "pass"), (8, "fail")])
def test_transit_window(delta, expected):
    invoice = date(2026, 9, 1)
    assert claim_window("Short supply", invoice + timedelta(days=delta), None, invoice)["status"] == expected


def test_quantity_cumulative_and_unknown():
    assert quantity_check(6, 10, 4)["status"] == "pass"
    assert quantity_check(7, 10, 4)["excess_packs"] == 1
    assert quantity_check(7, None)["status"] == "unknown"


def test_rsl_exact_boundary_and_block():
    mfg = date(2026, 1, 1)
    exp = mfg + timedelta(days=100)
    assert shelf_life(mfg, exp, mfg + timedelta(days=40))["eligible"]
    assert shelf_life(mfg, exp, mfg + timedelta(days=41))["blocked"]
    assert shelf_life(None, exp, mfg)["status"] == "unknown"


def test_cap_rounding_and_sla():
    assert not scheme_check(10000, 300)["above_cap"]
    assert scheme_check(10000, 301)["above_cap"]
    assert scheme_check(0, 0)["free_goods_pct"] is None
    assert cents("1,234.565") == 123457
    assert not overdue(date(2026, 9, 1), date(2026, 10, 1))
    assert overdue(date(2026, 9, 1), date(2026, 10, 2))
