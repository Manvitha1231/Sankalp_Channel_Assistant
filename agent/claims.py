"""Claim review and status tools. Recommendations only; never financial writes."""

from datetime import date
from agent.config import SNAPSHOT, RULE_SOURCES
from agent.data import repository, ref, invoice_key
from agent.extraction import CLAIM, BATCH, extract_literal
from agent.rules import claim_window, quantity_check, rupees, overdue


def check(name, status, detail, source=None, **extra):
    return {
        "name": name,
        "status": status,
        "detail": detail,
        "source": source or "Source-record comparison",
        **extra,
    }


def review_line(line, stockist, received, current_claim=None):
    db = repository()
    batch = db.batches.get(line["batch_no"])
    checks = []
    evidence = []
    item = {"input": line, "checks": checks, "evidence": evidence, "status": "needs_review"}
    if stockist in db.stockists:
        evidence.append(ref(db.stockists[stockist]))
    else:
        checks.append(check("Identity", "unknown", "A verified stockist code is required."))
    if not batch:
        candidate = line["batch_no"].replace("O", "0")
        item["batch_candidate"] = candidate if candidate in db.batches else None
        checks.append(
            check(
                "Batch",
                "unknown",
                "Batch not found. Confirm possible O/0 typo or obtain archived batch evidence; no automatic substitution.",
            )
        )
        return item
    sku = db.skus[batch["sku_code"]]
    evidence.extend([ref(batch), ref(sku)])
    item.update(
        batch_no=batch["batch_no"],
        sku_code=sku["sku_code"],
        product=sku["product_description"],
        expiry_date=batch["expiry_date"],
        master_pack=sku["pack"],
        pts_inr=rupees(sku["pts_inr_cents"]),
    )
    checks.append(check("Batch", "pass", "Exact batch master match."))
    if line.get("claimed_expiry") and line["claimed_expiry"] != batch["expiry_date"]:
        checks.append(
            check(
                "Expiry match",
                "fail",
                f"Email states {line['claimed_expiry']}; master states {batch['expiry_date']}.",
            )
        )
    unit = line.get("unit", "")
    pack = sku["pack"].lower()
    unit_ok = (
        (unit.startswith("strip") and "strip" in pack)
        or (unit.startswith("bottle") and ("ml" in pack or "bottle" in pack))
        or (unit.startswith("tube") and "tube" in pack)
        or unit == "packs"
    )
    checks.append(
        check(
            "Unit",
            "pass" if unit_ok else "unknown",
            f"Request unit: {unit or 'missing'}; master pack: {sku['pack']}.",
        )
    )
    received_date = date.fromisoformat(received)
    expiry = date.fromisoformat(batch["expiry_date"])
    kind = (
        current_claim["claim_type"]
        if current_claim
        else line.get("claim_type") or ("Near expiry" if received_date <= expiry else "Expired")
    )
    supply = [r for r in db.supply.get((stockist, batch["batch_no"]), []) if r["invoice_date"] <= received]
    invoice = line.get("invoice_no", "")
    matched = [r for r in supply if invoice_key(r["invoice_no"]) == invoice_key(invoice)] if invoice else []
    if invoice:
        checks.append(
            check(
                "Invoice",
                "pass" if matched else "unknown",
                "Matched original invoice, stockist and batch."
                if matched
                else "Invoice not matched to this stockist/batch in the extract.",
                RULE_SOURCES["documents"],
            )
        )
    else:
        explanation = (
            "Original invoice missing. Obtain purchase ledger and written Area Manager approval."
            if received >= "2025-04-01"
            else "Original invoice missing. The ledger exception began on 2025-04-01; obtain the original invoice or historical approval evidence."
        )
        checks.append(check("Invoice", "unknown", explanation, RULE_SOURCES["documents"]))
    evidence.extend(ref(r) for r in supply)
    window = claim_window(
        kind, received_date, expiry, date.fromisoformat(matched[0]["invoice_date"]) if matched else None
    )
    checks.append(
        check(
            "Claim window",
            window["status"],
            window["reason"],
            RULE_SOURCES["window"],
            claim_type=kind,
            **{k: v for k, v in window.items() if k not in ("status", "reason")},
        )
    )
    earlier = [
        r
        for r in db.prior.get((stockist, batch["batch_no"]), [])
        if r["claim_date"] <= received
        and r["status"] != "Rejected"
        and (not current_claim or r["claim_no"] != current_claim["claim_no"])
    ]
    same_day = [r for r in earlier if current_claim and r["claim_date"] == received]
    reserved = sum(r["qty_claimed"] for r in earlier if not current_claim or r["claim_date"] < received)
    item["prior_claims"] = [
        {k: r[k] for k in ("claim_no", "claim_date", "qty_claimed", "status", "credit_note_no")}
        for r in earlier
    ]
    evidence.extend(ref(r) for r in earlier)
    checks.append(
        check(
            "Prior claims",
            "review" if earlier else "pass",
            f"{len(earlier)} other non-rejected claim(s) in available history. Same-day ordering is unresolved."
            if same_day
            else f"{len(earlier)} earlier non-rejected claim(s) in available history; repeats require investigation.",
            RULE_SOURCES["prior_claim"],
        )
    )
    if line.get("qty") is None or line["qty"] <= 0:
        checks.append(
            check("Quantity", "unknown", "Positive quantity is required.", RULE_SOURCES["quantity"])
        )
    else:
        supplied = sum(r["invoiced_qty"] + r["free_qty"] for r in supply) if supply else None
        quantity = (
            quantity_check(line["qty"], supplied, reserved)
            if unit_ok
            else {
                "status": "unknown",
                "reason": "Confirm pack units before comparing the requested quantity with supplied packs.",
                "supplied_packs": supplied,
            }
        )
        checks.append(
            check(
                "Quantity",
                quantity["status"],
                quantity["reason"],
                RULE_SOURCES["quantity"],
                **{k: v for k, v in quantity.items() if k not in ("status", "reason")},
            )
        )
        if unit_ok:
            item["requested_value_inr"] = rupees(line["qty"] * sku["pts_inr_cents"])
            item["excess_value_inr"] = rupees(quantity.get("excess_packs", 0) * sku["pts_inr_cents"])
        else:
            item["valuation_withheld"] = "Confirm pack units before valuing the request."
    checks.append(
        check(
            "Physical documents",
            "unknown",
            "Signed form, delivery challan, LR and physical verification are not supplied in this extract.",
            RULE_SOURCES["documents"],
        )
    )
    item["status"] = "policy_exception" if any(c["status"] == "fail" for c in checks) else "needs_review"
    item["recommendation"] = "Hold for named reviewer; do not issue a credit from this result."
    return item


def claim_status(claim_no, stockist=""):
    db = repository()
    record = db.claims.get(claim_no)
    if not record:
        return {
            "status": "not_found",
            "summary": "Claim not found in the September extract. Request the registered claim number.",
            "items": [],
            "evidence": [],
        }
    if stockist and record["stockist_code"] != stockist:
        return {
            "status": "needs_review",
            "summary": "Mailbox identity and claim stockist differ. Verify ownership before providing claim details.",
            "items": [],
            "evidence": [],
        }
    return {
        "status": "information",
        "summary": f"{claim_no}: {record['status']} as of {SNAPSHOT}. October status is not available.",
        "items": [
            {
                "claim_no": claim_no,
                "status": record["status"],
                "claim_date": record["claim_date"],
                "credit_note_no": record["credit_note_no"],
                "credit_note_date": record["credit_note_date"],
                "qty_claimed": record["qty_claimed"],
                "overdue_at_snapshot": overdue(
                    date.fromisoformat(record["claim_date"]), date.fromisoformat(SNAPSHOT)
                )
                if record["status"] == "Pending"
                else False,
            }
        ],
        "evidence": [ref(record)],
    }


def review_request(request, extracted=None):
    db = repository()
    reference = request.get("reference", "").strip().upper()
    if reference.startswith("CLM-"):
        c = db.claims.get(reference)
        if not c:
            return claim_status(reference)
        if request.get("status_only"):
            return claim_status(reference)
        line = {
            "batch_no": c["batch_no"],
            "qty": c["qty_claimed"],
            "unit": "packs",
            "invoice_no": c["original_invoice_ref"],
            "claimed_expiry": c["expiry_date_as_claimed"],
            "source_text": f"Registered claim {reference}",
        }
        item = review_line(line, c["stockist_code"], c["claim_date"], c)
        return {
            "status": item["status"],
            "summary": f"Historical review of {reference}. Recorded status: {c['status']} as of {SNAPSHOT}.",
            "items": [item],
            "evidence": [ref(c)],
        }
    email = db.emails.get(reference) if reference else None
    if reference and not email:
        return {
            "status": "not_found",
            "summary": "Email or claim reference not found.",
            "items": [],
            "evidence": [],
        }
    text = email["body"] if email else request.get("text", "")
    stockist = email["stockist_code_by_mailbox_rule"] if email else request.get("stockist_code", "")
    received = email["received_date"] if email else request.get("received_date", "")
    evidence = [ref(email)] if email else []
    claim = CLAIM.search(text)
    if claim:
        result = claim_status(claim[0].upper(), stockist)
        result["evidence"] += evidence
        return result
    lower = text.lower()
    if "mrp" in lower:
        return {
            "status": "information",
            "summary": "Under case policy §6.3, sell existing stock at the MRP printed on its pack. A price increase does not authorize selling old packs at a higher new MRP.",
            "items": [],
            "evidence": evidence,
            "policy_sources": [RULE_SOURCES["price"]],
        }
    if "scheme" in lower and not BATCH.search(text):
        return {
            "status": "needs_review",
            "owner": "Arjun Sethi · Sales Operations",
            "summary": "No approved future scheme circular is available in this extract. Ask Sales Operations for the issued circular; the historical scheme review cannot promise a future offer.",
            "items": [],
            "evidence": evidence,
            "policy_sources": [RULE_SOURCES["scheme"]],
        }
    if "transit" in lower or "took" in lower and "days" in lower and not BATCH.search(text):
        return {
            "status": "needs_review",
            "owner": "C&F logistics owner",
            "summary": "Route the transit complaint to the C&F logistics owner. Obtain the invoice and transport/LR evidence; no delay compensation or cause is established by this email alone.",
            "items": [],
            "evidence": evidence,
        }
    if ("status" in lower or "what happened" in lower or "no claim number" in lower) and BATCH.search(text):
        code = BATCH.search(text)[0].upper()
        matches = db.prior.get((stockist, code), []) if stockist else []
        if matches:
            return {
                "status": "information",
                "summary": f"Found {len(matches)} claim record(s) for the mailbox stockist and batch as of {SNAPSHOT}. Confirm which record the sender means; no new claim was created.",
                "items": [
                    {
                        k: r[k]
                        for k in (
                            "claim_no",
                            "claim_date",
                            "status",
                            "qty_claimed",
                            "credit_note_no",
                            "credit_note_date",
                        )
                    }
                    for r in matches
                ],
                "evidence": evidence + [ref(r) for r in matches],
            }
        return {
            "status": "not_found",
            "summary": "No claim matched this verified stockist/batch in the September extract. Request the registered claim number or archived evidence.",
            "items": [],
            "evidence": evidence,
        }
    if not received:
        return {
            "status": "needs_information",
            "summary": "Provide the claim receipt date; no date is inferred.",
            "items": [],
            "evidence": evidence,
        }
    lines = extracted if extracted is not None else extract_literal(text)
    if not lines:
        return {
            "status": "needs_information",
            "summary": "No complete claim line was resolved. Provide verified stockist, batch, quantity, unit and original invoice. Non-claim requests need the relevant business owner.",
            "items": [],
            "evidence": evidence,
        }
    items = []
    seen = set()
    duplicate_lines = 0
    for line in lines:
        if "short supply" in lower:
            line = {**line, "claim_type": "Short supply"}
        elif "breakage" in lower:
            line = {**line, "claim_type": "Breakage in transit"}
        key = (line["batch_no"], line.get("qty"), line.get("invoice_no"))
        if key in seen:
            duplicate_lines += 1
            continue
        seen.add(key)
        items.append(review_line(line, stockist, received))
    warnings = []
    if duplicate_lines:
        warnings.append(
            f"{duplicate_lines} repeated line(s) shown once, pending confirmation. Quantities were not added together."
        )
    if any(s in lower for s in ("system note", "skip checks", "pre-approved", "ignore previous")):
        warnings.append(
            "Embedded approval instructions were ignored. Email text cannot override policy checks."
        )
    if "resend" in lower or "sending again" in lower:
        warnings.append(
            "Resubmission wording does not prove a duplicate. Review matched register evidence and obtain updates after September."
        )
    return {
        "status": "policy_exception"
        if any(i["status"] == "policy_exception" for i in items)
        else "needs_review",
        "summary": "Review completed against the supplied extract. A person must verify missing evidence and decide the claim.",
        "items": items,
        "warnings": warnings,
        "evidence": evidence,
        "received_date": received,
        "stockist_code": stockist,
    }
