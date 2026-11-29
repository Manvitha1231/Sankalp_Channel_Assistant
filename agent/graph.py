"""One explicit LangGraph: request -> route -> evidence-backed review -> response."""

import re
import time
from datetime import datetime, timezone
from typing import TypedDict
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from agent.data import repository, ref
from agent.claims import review_request
from agent.analytics import review_inventory, review_scheme
from agent.config import SNAPSHOT
from agent.extraction import extract_literal
from agent.llm import extract_with_model, model_configured


class State(TypedDict, total=False):
    request: dict
    parsed_lines: list
    result: dict
    trace: list[str]
    warnings: list[str]
    model_calls: int
    token_usage: dict


def validate(state):
    return {"trace": ["validate_request"], "warnings": [], "model_calls": 0, "token_usage": {}}


def parse(state):
    req = state["request"]
    email = repository().emails.get(req.get("reference", ""))
    text = email["body"] if email else req.get("text", "")
    warnings = []
    calls = 0
    usage = {}
    lines = extract_literal(text)
    if req.get("use_model"):
        if not model_configured():
            warnings.append(
                "Model key unavailable. Deterministic extraction was used; no model call was made."
            )
        else:
            calls = 1
            try:
                parsed, usage = extract_with_model(text)
                if parsed:
                    # Exact-field comparison prevents model omission from hiding a literal claim line.
                    expected = {(x["batch_no"], x.get("qty"), x.get("invoice_no")) for x in lines}
                    actual = {(x["batch_no"], x.get("qty"), x.get("invoice_no")) for x in parsed}
                    if actual != expected:
                        raise ValueError("Model omitted or added claim lines.")
                    lines = parsed
                elif lines:
                    raise ValueError("Model omitted literal claim lines.")
            except Exception:
                warnings.append(
                    "Model extraction failed validation or the provider was unavailable. Literal extraction was used; confirm unresolved fields manually."
                )
    return {
        "parsed_lines": lines,
        "warnings": warnings,
        "model_calls": calls,
        "token_usage": usage,
        "trace": state["trace"] + ["parse_email"],
    }


def claims(state):
    return {
        "result": review_request(state["request"], state.get("parsed_lines")),
        "trace": state["trace"] + ["resolve_and_check_claim"],
    }


def inventory(state):
    return {
        "result": review_inventory(state["request"]),
        "trace": state["trace"] + ["inventory_and_allocation"],
    }


def schemes(state):
    return {"result": review_scheme(state["request"]), "trace": state["trace"] + ["scheme_review"]}


def batch(state):
    db = repository()
    code = state["request"].get("reference", "").strip().upper()
    b = db.batches.get(code)
    result = {
        "status": "not_found",
        "summary": "Batch not found in supplied master.",
        "items": [],
        "evidence": [],
    }
    if b:
        sku = db.skus[b["sku_code"]]
        result = {
            "status": "information",
            "summary": f"Exact master match for {code}.",
            "items": [
                {
                    **{k: v for k, v in b.items() if not k.startswith("_")},
                    "product": sku["product_description"],
                    "pack": sku["pack"],
                }
            ],
            "evidence": [ref(b), ref(sku)],
        }
    return {"result": result, "trace": state["trace"] + ["batch_lookup"]}


def finish(state):
    result = dict(state["result"])
    result["warnings"] = result.get("warnings", []) + state.get("warnings", [])
    result.update(
        snapshot_date=result.get("snapshot_date", SNAPSHOT),
        source_version=repository().version,
        model_calls=state["model_calls"],
        token_usage=state["token_usage"],
        owner=result.get("owner")
        or {
            "claims": "Neha Bansal · Commercial Finance",
            "inventory": "Kavita Rao / Vaishali Kapoor · Planning",
            "schemes": "Arjun Sethi · Sales Operations",
            "batch": "C&F reviewer",
        }[state["request"]["task"]],
        trace=state["trace"] + ["compose_evidence_response"],
        task=state["request"]["task"],
        answer=result["summary"],
        policy_version="CO-POL-014 v4.2",
        valuation="SKU master PTS; amounts are review exposure, not savings",
    )
    return {"result": result}


builder = StateGraph(State)
for name, node in [
    ("validate", validate),
    ("parse", parse),
    ("claims", claims),
    ("inventory", inventory),
    ("schemes", schemes),
    ("batch", batch),
    ("finish", finish),
]:
    builder.add_node(name, node)
builder.add_edge(START, "validate")
builder.add_conditional_edges(
    "validate",
    lambda s: s["request"]["task"],
    {"claims": "parse", "inventory": "inventory", "schemes": "schemes", "batch": "batch"},
)
builder.add_edge("parse", "claims")
for node in ("claims", "inventory", "schemes", "batch"):
    builder.add_edge(node, "finish")
builder.add_edge("finish", END)
graph = builder.compile()


def run_review(request):
    started = time.perf_counter()
    result = graph.invoke({"request": request}, config={"recursion_limit": 12})["result"]
    result.update(
        run_id=str(uuid4()),
        created_at=datetime.now(timezone.utc).isoformat(),
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
    )
    return result


def run_question(question):
    """Compatibility endpoint. Only routes known IDs/keywords; never invents filters."""
    from agent.extraction import BATCH, CLAIM

    email = re.search(r"\bEML-\d{3}\b", question, re.I)
    claim = CLAIM.search(question)
    batch_no = BATCH.search(question)
    if email or claim:
        match = email or claim
        return run_review(
            {"task": "claims", "reference": match[0].upper(), "status_only": "status" in question.lower()}
        )
    if batch_no:
        return run_review({"task": "batch", "reference": batch_no[0].upper()})
    return {
        "status": "needs_information",
        "answer": "Select a workflow and provide an email, claim or batch identifier. For example: EML-001 or K2300101.",
        "evidence": [],
        "model_calls": 0,
    }
