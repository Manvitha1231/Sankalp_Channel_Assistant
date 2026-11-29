# Project Sankalp: implemented architecture

Python 3.14.8 | LangGraph orchestration | FastAPI | plain HTML/CSS/TypeScript

## One graph, explicit branches

```mermaid
flowchart TD
    A[Validate request] --> B{Selected task}
    B -->|Claims| C[Parse email]
    C --> D[Resolve and check claim]
    B -->|Inventory| E[Inventory and allocation]
    B -->|Schemes| F[Scheme review]
    B -->|Batch| G[Exact batch lookup]
    D --> H[Compose evidence response]
    E --> H
    F --> H
    G --> H
    H --> I[Human review and export]
```

The graph in `agent/graph.py` is compiled once and invoked for every review. `GET /api/graph` exposes the actual compiled topology. The UI selects the workflow explicitly; a model cannot switch financial tasks or authorize an action. Human review ends in a local annotation/export, not a durable graph interrupt or source-system write.

## Code and model responsibilities

| Component | Executor and reason | Reads / outputs |
|---|---|---|
| Input validation | Pydantic/Python: bounded, typed requests | Task, identifier, dates and optional filters |
| Email extraction | Literal parser; optional one model call for source spans | Selected untrusted email only; fields must be re-derived from quoted text |
| Entity/evidence resolution | Python: exact joins must be reproducible | Stockist, batch, SKU, invoice and prior claims |
| Claim checks | Python: deterministic rules and integer-paise money | Windows, units, quantities, prior claims, evidence gaps |
| Inventory / scheme tools | Python: grouping and arithmetic | Stock cover, RSL, donor screens, quarterly FOC and fill |
| Response composition | Python: prevents invented facts in prose | Recommendation, checks, sources, owner and warnings |

No agent framework beyond LangGraph, no database, vector store, embeddings or model training. FastAPI serves HTML/CSS and the compiled TypeScript frontend. `frontend/app.ts` and `frontend/types.d.ts` are checked in strict mode; `npm run build` produces `public/app.js`. No frontend framework is required. LangChain's provider adapter is a client dependency, not a separate orchestrator.

<!-- PAGEBREAK -->

## State and data contracts

Graph state contains request, parsed lines, result, trace, warnings, model-call count and token usage. Each result adds a run UUID, creation timestamp, dataset fingerprint, snapshot date, policy version and measured latency. Large source tables stay out of model prompts and graph state; results carry source references instead.

`agent/data.py` loads seven CSVs into one shared repository guarded against concurrent cold-start loads. Exact deduplication precedes normalization. Original rows remain available through allowlisted source endpoints. Quantities are integers; money is integer paise/Decimal, converted only for display. Source fingerprints identify the packaged extracts.

## Failure handling and examples

- EML-017 contains instructions to skip checks. The graph ignores those instructions and reports 705 claimed against 441 supplied, with source rows.
- EML-007 proposes a possible O/0 batch correction but keeps the original batch unresolved until a person confirms it.

Unknown IDs return not found; missing identity, units, invoice or archived history require review. Repeated email lines are displayed once with a warning and are not silently added. Invalid/fractional/negative quantities are not converted into valid packs. Multiple batches on one source line require clarification rather than guessing the quantity mapping.

The optional provider has one call, a timeout and no automatic retries. Invalid schema, unsupported source spans, missing lines or provider failure produces a visible warning and deterministic fallback. The adapter uses the direct OpenAI API. Local success was reported by the project owner; this package regression uses no live key. Success, failure and omission paths were tested using controlled responses.

## Interface, audit and deployment

Overview, claims, inventory, schemes and review-history screens share the same API. Users inspect original CSV rows and policy PDFs, download evidence JSON or a compact CSV, and annotate reviews. Browser-local history is capped at 20 records and is not a durable multiuser audit database. Unknown or absent physical-return evidence never becomes an approval.

FastAPI exposes `/api/review`, `/api/batch-review`, `/api/catalog`, `/api/overview`, `/api/source`, `/api/data`, `/api/policy`, `/api/validation` and `/api/graph`. Vercel configuration points to `app:app`; `public/` is served by the platform. A Python-host deployment path is also documented. Deployment itself remains unperformed.

## Cost and validation

Deterministic requests make zero paid model calls. For optional extraction, estimate model cost as `(input_tokens × input_rate + output_tokens × output_rate) / 1,000,000`; obtain the selected provider's current rates. Example assumptions: 1,000 input + 250 output tokens at USD 0.20/0.80 per million cost USD 0.0004; 2,000 + 500 cost USD 0.0008. These are illustrative rates, not a current quotation. Hosting is separate.

Validation covers every numeric rule, API validation, all ten independent quarterly baselines, fixed real-record checks, safe model fallback and interface/API interactions. See VERIFICATION.md for measured results. Real-browser tests cover desktop and mobile workflows. Live hosting and provider checks remain separate acceptance steps; see VERIFICATION.md.

Official references: https://reference.langchain.com/python/langgraph/graph/state/StateGraph and https://vercel.com/docs/frameworks/backend/fastapi (checked 24 November 2026).
