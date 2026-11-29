"""Independent discovery baseline, calculated before this application existed."""

import csv
from pathlib import Path
import pytest
from agent.analytics import quarterly_metrics, metric_view


def test_all_ten_quarters_match_independent_discovery():
    with (Path(__file__).parent / "expected_quarters.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 10
    for expected in rows:
        key = "FY" + expected["quarter"][2:]
        actual = metric_view(quarterly_metrics()[key])
        for source, target in [
            ("sales_pts", "sales_inr"),
            ("foc_pts", "free_goods_inr"),
            ("expiry_claims_pts", "expiry_claims_inr"),
            ("unfilled_pts", "unfilled_order_exposure_inr"),
        ]:
            assert actual[target] == pytest.approx(float(expected[source]), abs=0.01, rel=0), (key, target)
        assert actual["ordered_packs"] == int(float(expected["ordered"]))
        assert actual["supplied_packs"] == int(float(expected["supplied"]))
