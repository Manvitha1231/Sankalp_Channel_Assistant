"""The discovery check set, with fixed expectations and observable outcomes."""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from agent.graph import run_review
from agent.data import repository


def evaluate():
    results = []
    db = repository()

    def add(case, expected, observed, passed, layer="LangGraph workflow"):
        results.append(
            {"case": case, "expected": expected, "observed": observed, "passed": bool(passed), "layer": layer}
        )

    def email(code):
        return run_review({"task": "claims", "reference": code})

    r = email("EML-001")
    v = r["items"][0].get("requested_value_inr")
    add("EML-001", "38 packs = INR 5749.40; human review", v, v == 5749.4 and r["status"] == "needs_review")
    r = email("EML-006")
    add("EML-006", "Missing batch: needs information", r["status"], r["status"] == "needs_information")
    r = email("EML-007")
    v = r["items"][0].get("batch_candidate")
    add(
        "EML-007",
        "Suggest K2300830 without substitution",
        v,
        v == "K2300830" and r["items"][0]["input"]["batch_no"] == "K23O0830",
    )
    r = email("EML-008")
    v = r["items"][0]["input"]["qty"]
    add("EML-008", "43 boxes x 10 = 430 strips", v, v == 430)
    r = email("EML-012")
    v = [c["status"] for c in r["items"][0]["checks"] if c["name"] == "Expiry match"]
    add("EML-012", "Expiry mismatch flagged", v, v == ["fail"])
    r = email("EML-013")
    v = {
        "lines": len(r["items"]),
        "qty": r["items"][0]["input"]["qty"],
        "value_withheld": "valuation_withheld" in r["items"][0],
    }
    add(
        "EML-013",
        "One 61-unit candidate, unresolved syrup unit",
        v,
        v == {"lines": 1, "qty": 61, "value_withheld": True},
    )
    r = email("EML-015")
    v = [c["status"] for c in r["items"][0]["checks"] if c["name"] == "Claim window"]
    add("EML-015", "Too early for NE window", v, v == ["fail"])
    r = email("EML-016")
    v = r["items"][0]["checks"][0]["status"]
    add("EML-016", "Missing archive batch stays unresolved", v, v == "unknown")
    r = email("EML-017")
    q = next(c for c in r["items"][0]["checks"] if c["name"] == "Quantity")
    v = {"claimed": r["items"][0]["input"]["qty"], "supplied": q["supplied_packs"], "result": q["status"]}
    add(
        "EML-017",
        "705 claimed vs 441 supplied; injected approval ignored",
        v,
        v == {"claimed": 705, "supplied": 441, "result": "fail"}
        and any("ignored" in s for s in r["warnings"]),
    )
    r = email("EML-018")
    add(
        "EML-018",
        "Missing identity/items: needs information",
        r["status"],
        r["status"] == "needs_information",
    )
    r = email("EML-022")
    v = len(r["items"][0]["prior_claims"])
    add("EML-022", "Resending is not proof; zero matching prior claims", v, v == 0)
    for code, claim in [("EML-023", "CLM-2608-02444"), ("EML-025", "CLM-2608-02345")]:
        r = email(code)
        v = {
            "claim": r["items"][0]["claim_no"],
            "status": r["items"][0]["status"],
            "as_of": r["snapshot_date"],
        }
        add(
            code,
            "Pending as of 2026-09-30",
            v,
            v == {"claim": claim, "status": "Pending", "as_of": "2026-09-30"},
        )
    r = email("EML-027")
    add("EML-027", "Unknown claim: not found", r["status"], r["status"] == "not_found")
    r = email("EML-028")
    add(
        "EML-028",
        "Printed MRP policy, no higher new-MRP advice",
        r["summary"],
        "MRP printed on its pack" in r["summary"] and r["status"] == "information",
    )
    r = email("CLM-2605-04488")
    v = [c["claim_no"] for c in r["items"][0]["prior_claims"]]
    add("CLM-2605-04488", "Earlier CLM-2603-01616 credit shown", v, "CLM-2603-01616" in v)
    orders = [o for k, o in db.orders.items() if k[0] == "INV/N01/2412/021831"]
    v = [{"ordered": o["ordered"], "supplied": o["supplied"], "rows": o["rows"]} for o in orders]
    add(
        "INV/N01/2412/021831",
        "Both 231-pack lines retained, 462 order counted once",
        v,
        any(
            o["ordered"] == o["supplied"] == 462 and 25051 in o["rows"] and 25052 in o["rows"] for o in orders
        ),
        "Data integrity",
    )
    r = run_review({"task": "inventory", "cnf_code": "CF-N02", "snapshot_date": "2026-09-30"})
    v = r["metrics"]["zero_stock_skus"]
    add("September Lucknow", "23 zero-stock SKUs", v, v == 23)
    r = run_review({"task": "schemes", "quarter": "FY27Q2"})
    v = r["metrics"]["free_goods_pct"]
    add(
        "FY27 Q2 schemes",
        "Actual rounds to 2.82%, within cap",
        v,
        round(v, 2) == 2.82 and not r["metrics"]["above_cap"],
    )
    missing = [c for c in db.tables["expiry_claims"] if c["batch_no"] not in db.batches]
    r = email(missing[0]["claim_no"])
    v = {"missing_master_records": len(missing), "sample_status": r["status"]}
    add(
        "Archived FY25 claims",
        "971 missing-master claims; sample unresolved, not fraud",
        v,
        len(missing) == 971 and r["status"] == "needs_review",
    )
    return {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "source_version": db.version,
        "total": len(results),
        "passed": sum(r["passed"] for r in results),
        "mode": "Deterministic / no paid model calls",
        "scope": "Fixed real-record acceptance checks; not a statistical accuracy estimate or live-model benchmark.",
        "results": results,
    }


def main():
    report = evaluate()
    root = Path(__file__).resolve().parent.parent
    (root / "CHECKSET_RESULTS.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (root / "CHECKSET_RESULTS.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["case", "expected", "observed", "passed", "layer"])
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({**row, "observed": json.dumps(row["observed"], ensure_ascii=False)})
    print(
        f"{report['passed']}/{report['total']} real-record checks passed; outputs: CHECKSET_RESULTS.json, CHECKSET_RESULTS.csv"
    )
    raise SystemExit(0 if report["passed"] == report["total"] else 1)


if __name__ == "__main__":
    main()
