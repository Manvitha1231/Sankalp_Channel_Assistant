import pytest
from agent.analytics import review_inventory, review_scheme, quarterly_metrics


def test_quarter_baseline():
    r = review_scheme({"quarter": "FY27Q2"})
    assert r["metrics"]["free_goods_pct"] == pytest.approx(2.82, abs=0.005)
    assert r["metrics"]["fill_pct"] == pytest.approx(84.78, abs=0.005)
    assert not r["metrics"]["above_cap"]
    assert len(quarterly_metrics()) == 10


def test_stock_baseline_and_source_rows():
    r = review_inventory({"cnf_code": "CF-N02", "snapshot_date": "2026-09-30"})
    assert r["metrics"]["zero_stock_skus"] == 23
    k = review_inventory({"cnf_code": "CF-E01"})
    assert k["metrics"]["stock_value_inr"] == pytest.approx(39100000, abs=50000)
    assert k["metrics"]["overstock_skus"] == 26
    assert all(i["evidence"] for i in r["items"])


def test_unknown_snapshot_and_quarter():
    assert review_inventory({"snapshot_date": "2030-01-01"})["status"] == "not_found"
    assert review_scheme({"quarter": "FY99Q1"})["status"] == "not_found"
