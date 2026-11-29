import pytest
from agent.extraction import extract_literal


@pytest.mark.parametrize(
    "value,expected", [("-38", None), ("1.5", None), ("0", None), ("1,081", 1081), ("38", 38)]
)
def test_quantities_are_not_silently_reinterpreted(value, expected):
    assert extract_literal(f"batch L2400579, {value} strips")[0]["qty"] == expected


def test_two_items_on_one_line_need_clarification():
    rows = extract_literal("batch L2400579 38 strips and batch K2300101 20 strips")
    assert len(rows) == 2
    assert all(r["qty"] is None for r in rows)
