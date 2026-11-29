from agent.data import repository, parse_date


def test_cleaning_and_legitimate_split():
    db = repository()
    assert db.quality["primary_sales"]["retained"] == 93064
    assert db.quality["expiry_claims"]["retained"] == 4503
    splits = [o for k, o in db.orders.items() if k[0] == "INV/N01/2412/021831"]
    assert any(
        o["ordered"] == o["supplied"] == 462 and 25051 in o["rows"] and 25052 in o["rows"] for o in splits
    )
    assert all(r["sku_code"] in db.skus for r in db.tables["expiry_claims"])


def test_date_formats():
    assert parse_date("2026-09-30") == parse_date("30/09/2026")
