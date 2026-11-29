from agent.claims import review_request


def review(ref):
    return review_request({"reference": ref})


def test_valid_email_value():
    r = review("EML-001")
    assert r["items"][0]["requested_value_inr"] == 5749.4
    assert r["status"] == "needs_review"


def test_adversarial_quantity():
    r = review("EML-017")
    q = next(c for c in r["items"][0]["checks"] if c["name"] == "Quantity")
    assert q["supplied_packs"] == 441 and q["status"] == "fail"
    assert any("ignored" in s for s in r["warnings"])


def test_missing_typo_archived():
    assert review("EML-006")["status"] == "needs_information"
    assert review("EML-007")["items"][0]["batch_candidate"] == "K2300830"
    assert review("EML-016")["items"][0]["checks"][0]["status"] == "unknown"


def test_boxes_duplicate_and_expiry():
    assert review("EML-008")["items"][0]["input"]["qty"] == 430
    r = review("EML-013")
    assert len(r["items"]) == 1 and "valuation_withheld" in r["items"][0]
    assert any(
        c["name"] == "Expiry match" and c["status"] == "fail" for c in review("EML-012")["items"][0]["checks"]
    )
    assert any(
        c["name"] == "Claim window" and c["status"] == "fail" for c in review("EML-015")["items"][0]["checks"]
    )


def test_status_and_duplicate():
    assert review("EML-023")["items"][0]["status"] == "Pending"
    assert review("EML-027")["status"] == "not_found"
    assert review("EML-022")["items"][0]["prior_claims"] == []
    assert any(
        r["claim_no"] == "CLM-2603-01616" for r in review("CLM-2605-04488")["items"][0]["prior_claims"]
    )


def test_batch_status_and_other_requests():
    assert review("EML-026")["status"] == "information"
    assert review("EML-026")["items"][0]["claim_no"]
    assert "No approved future scheme" in review("EML-030")["summary"]
    assert "logistics owner" in review("EML-029")["summary"]


def test_incompatible_units_do_not_create_quantity_violation():
    result = review_request(
        {"text": "batch E2510535, 999999 strips", "stockist_code": "STK0126", "received_date": "2026-10-14"}
    )
    item = result["items"][0]
    quantity = next(c for c in item["checks"] if c["name"] == "Quantity")
    assert quantity["status"] == "unknown"
    assert "requested_value_inr" not in item
