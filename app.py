"""FastAPI interface for the Python LangGraph decision assistant."""

import os
from datetime import date
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from agent.graph import run_review, run_question, graph
from agent.data import repository, FILES
from agent.analytics import overview, quarterly_metrics
from agent.llm import model_configured
from agent.config import SNAPSHOT, RULE_SOURCES

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Sankalp Channel Decision Assistant", version="1.0.0")


class Review(BaseModel):
    task: Literal["claims", "inventory", "schemes", "batch"] = "claims"
    reference: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=12000)
    stockist_code: str = Field(default="", pattern=r"^(STK\d{4})?$")
    received_date: str = ""
    snapshot_date: str = ""
    cnf_code: str = Field(default="CF-N02", pattern=r"^CF-[NESW]\d{2}$")
    sku_code: str = Field(default="", pattern=r"^(PFL\d{4})?$")
    quarter: str = Field(default="", pattern=r"^(FY\d{2}Q[1-4])?$")
    donor_keep_months: float = Field(default=4, ge=0, le=12)
    use_model: bool = False
    status_only: bool = False

    @field_validator("received_date", "snapshot_date")
    @classmethod
    def valid_date(cls, value):
        if value:
            return date.fromisoformat(value).isoformat()
        return value

    @field_validator("reference")
    @classmethod
    def normalize_ref(cls, value):
        return value.strip().upper()


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=12000)


class BatchReview(BaseModel):
    references: list[str] = Field(min_length=1, max_length=30)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "model_key_set": model_configured(),
        "mode": "optional model available" if model_configured() else "deterministic",
        "snapshot_date": SNAPSHOT,
    }


@app.get("/api/catalog")
def catalog():
    db = repository()
    return {
        "emails": [
            {
                k: r[k]
                for k in (
                    "email_id",
                    "from_name",
                    "subject",
                    "body",
                    "received_date",
                    "stockist_code_by_mailbox_rule",
                )
            }
            for r in sorted(db.emails.values(), key=lambda r: r["email_id"])
        ],
        "locations": sorted({(r["cnf_code"], r["cnf_city"]) for r in db.tables["cnf_stock_snapshot"]}),
        "snapshots": sorted({r["snapshot_date"] for r in db.tables["cnf_stock_snapshot"]}),
        "quarters": sorted(quarterly_metrics()),
        "skus": [{"code": r["sku_code"], "name": r["product_description"]} for r in db.skus.values()],
        "policy_sources": RULE_SOURCES,
        "source_version": db.version,
    }


@app.get("/api/overview")
def dashboard():
    return overview()


@app.get("/api/graph")
def graph_description():
    return {"mermaid": graph.get_graph().draw_mermaid()}


@app.get("/api/validation")
def validation():
    from agent.evaluate import evaluate

    return evaluate()


@app.post("/api/review")
def review(body: Review):
    try:
        return run_review(body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/batch-review")
def batch_review(body: BatchReview):
    # Bounded deterministic batch; no hidden model spend.
    return {
        "results": [
            run_review({"task": "claims", "reference": ref.strip().upper()}) for ref in body.references
        ]
    }


@app.post("/api/ask")
def ask(body: Ask):
    return run_question(body.question)


@app.get("/api/source/{filename}/{row}")
def source_row(filename: str, row: int):
    record = repository().raw.get(filename, {}).get(row)
    if record is None:
        raise HTTPException(404, "Source record not found")
    return {
        "file": filename,
        "row": row,
        "record": record,
        "row_convention": "CSV record position including header; not physical multiline text line",
    }


@app.get("/api/data/{filename}")
def source_file(filename: str):
    if filename not in {f"{name}.csv" for name in FILES}:
        raise HTTPException(404, "Source file not found")
    return FileResponse(ROOT / "data" / filename, media_type="text/csv", filename=filename)


@app.get("/api/policy/{filename}")
def policy_file(filename: str):
    if filename not in {
        "01_company_and_channel_overview.pdf",
        "02_trade_terms_and_returns_policy.pdf",
        "03_cnf_agreement_and_sop.pdf",
    }:
        raise HTTPException(404, "Policy document not found")
    return FileResponse(ROOT / "data" / filename, media_type="application/pdf")


@app.get("/")
def index():
    return FileResponse(ROOT / "public" / "index.html")


if not os.getenv("VERCEL"):
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=ROOT / "public"), name="public")
