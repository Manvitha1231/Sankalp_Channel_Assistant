# Sankalp — Channel Decision Assistant

A channel decision-support application: **Python 3.14.8 + one LangGraph workflow + FastAPI + plain HTML/CSS/TypeScript**.

**Fictional FDE Academy teaching case. Pfizer Limited is not involved or an endorser. Keep this repository private.**

The application helps three named users make recurring decisions:

| User | Workflow | What the pilot produces |
|---|---|---|
| Neha Bansal, Commercial Finance | Claims review | Invoice/batch evidence, date windows, quantity limits, prior claims, missing documents and dated status |
| Kavita Rao / Vaishali Kapoor, Planning | Inventory and allocation | Zero stock, cover, shelf-life screens and conservative donor candidates |
| Arjun Sethi, Sales Operations | Scheme review | Actual quarterly free goods, portfolio cap comparison, SKU breakdown and concentration |

It never issues credit notes, approves payments or moves stock.

## Run locally in VS Code

1. Extract `Sankalp_Channel_Assistant.zip` and open the extracted `Sankalp_Channel_Assistant` folder in VS Code. The folder containing `app.py` is the project root.
2. Open **Terminal > New Terminal** and use Python 3.14.8:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
npm ci
npm run typecheck
npm run build
python -m pytest -q
python -m agent.evaluate
python -m uvicorn app:app --reload
```

3. Keep the terminal running and wait for `Application startup complete`, then open **http://127.0.0.1:8000**. API documentation is at **http://127.0.0.1:8000/docs**.
4. In VS Code, select `.venv/bin/python` with **Python: Select Interpreter**.

Windows PowerShell uses these first two commands instead:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
```

Then run the same `python -m pip`, test, evaluation and `uvicorn` commands above. Stop the server with `Ctrl+C`. The lockfile records the tested dependency versions; `requirements.txt` contains runtime dependencies and `requirements-dev.txt` adds Python test/lint tools.

## TypeScript frontend

Node.js 20 or newer is required to build or edit the frontend. The package includes generated `public/app.js` so FastAPI can serve the browser without Node at runtime.

- Edit `frontend/app.ts` for browser behavior and `frontend/types.d.ts` for API/DOM contracts.
- Run `npm ci`, then `npm run typecheck` and `npm run build` before starting or deploying the application.
- During development, run `npm run watch` in a second terminal; refresh the browser after a successful build.
- `npm run format:check` verifies frontend formatting. Both UI test commands rebuild automatically.
- Commit TypeScript sources, `tsconfig.json`, both npm manifests, and generated `public/app.js`. HTML intentionally loads `/app.js`; browsers execute the compiled output.
- The existing `.cjs` files are Node test harnesses, not application frontend source. TypeScript contracts are compile-time checks, not runtime API schema validation.

## First five things to try

1. **Claims review → EML-001 → Run review.** Expected: 38 packs, INR 5,749.40 requested value, physical evidence still required.
2. **Claims review → EML-017.** Expected: 705 claimed against 441 supplied; the embedded instruction to skip checks is ignored.
3. **Inventory → Lucknow → 2026-09-30.** Expected: 23 of 36 SKUs have zero stock.
4. **Scheme review → FY27 Q2.** Expected: free goods round to 2.82%; within the portfolio benchmark. This does not verify stockist inventory norms.
5. **Overview → Run validation.** Expected: 20/20 fixed real-record checks. Export evidence from a review and open a source-row link.

Two further awkward examples: EML-007 suggests an O/0 batch candidate without replacing the original; EML-027 returns not found for an unknown claim.

## Features

- Overview with reconciled quarterly metrics, trend and data-quality counts.
- Supplied-email selection, registered-claim review/status, custom email input and batch lookup.
- Deterministic parsing of literal batch/quantity/invoice forms, explicit box conversion and duplicate-line warning.
- Optional schema-constrained model extraction, with source-span and completeness checks. Every exact field is re-derived from quoted text; model numbers are not trusted.
- Claim windows, supply quantities including FOC, cumulative prior-claim screening and physical-document gaps.
- Invoice-free evidence route with the dated policy exception; archived history stays unresolved.
- Date-labelled claim status, including lookup by stockist/batch when the claim number is absent.
- Inventory filters by location, snapshot and SKU, editable donor reserve assumption, and source-linked batch eligibility.
- Scheme portfolio metrics and per-SKU descriptive breakdown.
- Bounded batch review of up to 30 references.
- Evidence JSON and review CSV downloads; original CSV row inspection and file download.
- Named-reviewer notes and history in browser local storage, with JSON export. These notes are local annotations, not server-side durable approvals.
- Graph trace, source fingerprint, latency, model-call count and reported token usage.

## Optional model connection

**No API key is needed for the default workflows or tests.** To enable the optional OpenAI extraction adapter:

```bash
cp .env.example .env
```

Set `OPENAI_API_KEY` in `.env`; `MODEL` defaults to `gpt-4o-mini`. Restart the server and select **Use optional model extraction**. A configured model must support structured tool/function outputs. Only the selected email text is sent; source CSVs are never pasted into a prompt. Leave external tracing disabled unless explicitly authorized.

There is one bounded model call with a timeout and no automatic retries. Invalid fields, omitted lines or provider errors fall back to conservative literal extraction with a visible warning. Unrecognized layouts still require manual clarification. No live provider call is included in the current test results; the adapter's success, failure and omission behavior was tested with controlled responses.

Examples: an ordinary `batch L2400579, 38 strips` line is grounded directly in its source; a returned batch or quantity absent from the original text is never used as an authoritative value.

## How to inspect the final output

A result contains: status/recommendation, named owner, data snapshot, checks, source rows, missing information, run ID, graph trace and model usage. Open **Source records** to inspect original values. **Download evidence JSON** includes all references, including aggregate source-row lists. CSV is a compact review table; use JSON for the full audit payload.

Choose **Record a human review**, enter a name and note, then save. Review history survives page reloads in the same browser. It does not follow you to another browser/device. Export the record for handoff.

Terminal examples:

```bash
python -m agent.cli --task claims --reference EML-017 --output claim-review.json
python -m agent.cli --task inventory --location CF-N02 --output inventory-review.json
python -m agent.cli --task schemes --quarter FY27Q2 --output scheme-review.json
python -m agent.cli --task batch --reference K2300101
```

## Data and financial interpretation

All seven source CSVs are included in `data/`. Source records are numbered from 2 because row 1 is the header; for multiline CSV fields this is record position, not physical text-line number. Financial/stock extracts end on **2026-09-30**; email dates extend into October. They are not live data.

- Remove 745 exact sales export duplicates and 23 exact claims duplicates **before** normalization.
- Normalize SKU/C&F aliases, dates and comma amounts; preserve original records for inspection.
- Physical fill = (invoiced + free packs) / order counted once per invoice/stockist/SKU.
- Valuation uses the case's SKU master PTS convention, not an inferred tax or margin calculation.
- Above-cap scheme spend may have CFO approval; exposure is not automatically unauthorized spending or savings.
- RSL uses batch manufacture-to-expiry duration provisionally. Donor reserves are planning assumptions; return to CDC takes up to 14 days before onward transit. No direct C&F transfer is proposed.
- Missing archived batches are not fraud. Prior claims are review candidates, not proven duplicate physical returns.

## Tests and reproducibility

```bash
python -m pytest -q
python -m agent.evaluate
ruff check .
ruff format --check .
```

The evaluator writes `CHECKSET_RESULTS.json` and `CHECKSET_RESULTS.csv` in the project root. The baseline test compares all ten quarters against the independent discovery calculations. See `VERIFICATION.md` for actual results and limitations.

Optional interface integration tests use Node.js 20 or newer and jsdom. They start the real Python API and exercise the DOM, not browser pixel layout:

```bash
npm ci
npm run test:ui
```

On Windows or if the Python environment is elsewhere, set `SANKALP_PYTHON` to its Python executable before running. Run the real-browser tests below to verify the workflows at desktop and mobile widths.

## Real-browser end-to-end tests

```bash
npm ci
npx playwright install chromium
npm run test:e2e
```

The test starts a Python API server automatically, exercises the real UI at desktop and mobile widths, verifies downloaded evidence and review persistence, and exits with a nonzero status on failure. Set `SANKALP_PYTHON` if your environment is not `.venv/bin/python`. To test a deployed application, set `SANKALP_BASE_URL` to its URL. Reports are written to `E2E_RESULTS.json`; screenshots stay outside the submitted package.

## Project layout

| Path | Responsibility |
|---|---|
| `app.py` | Typed HTTP API and static-page entrypoint |
| `agent/graph.py` | Shared state, nodes, conditional edges and compilation |
| `agent/data.py` | Immutable CSV loading, normalization, indexes and lineage |
| `agent/config.py`, `agent/rules.py` | Policy thresholds/citations and exact checks |
| `agent/claims.py`, `agent/analytics.py` | Claims, inventory and scheme tools |
| `agent/extraction.py`, `agent/llm.py` | Literal parsing, schema validation, optional provider adapter |
| `agent/cli.py`, `agent/evaluate.py` | Terminal workflow and fixed check set |
| `frontend/` | Strict TypeScript browser source and API/DOM contracts |
| `tsconfig.json` | Compiler configuration; blocks emission on type errors |
| `public/` | HTML, CSS and generated browser JavaScript |
| `data/` | Seven original case CSVs and policy source PDFs |
| `tests/` | Rule, API, adversarial, baseline and UI integration checks |
| `DISCOVERY.pdf`, `ARCHITECTURE.pdf` | Two-page assignment notes |
| `SUBMISSION_GUIDE.md`, `VERIFICATION.md` | Test instructions, submission checks and measured results |

## Deployment

Keep the code in a **private repository** as the brief requires. See `SUBMISSION_GUIDE.md` for the deployment acceptance checklist. The current test results cover the local application; hosting is not yet verified.

For Vercel:

1. Run `npm ci && npm run build` locally and commit the generated `public/app.js`. Import your private repository; select the folder containing `app.py` as the project root.
2. Select the Python 3.14 runtime (local verification used 3.14.8). FastAPI's `app` entrypoint and dependencies are declared in `pyproject.toml`; static assets are in `public/`.
3. Add `OPENAI_API_KEY` and `MODEL` only if using model extraction. Never put the key in frontend code.
4. Deploy, then verify `/api/health`, the home page, all three workflows, source-row links and the 20-case validation on another device.
5. Keep the pilot access restricted to the intended assignment audience. If you enable paid model calls, use platform access protection before sharing; the teaching pilot intentionally has no application login/rate-limit layer.

For a Python-capable host, build the frontend before packaging/deployment with `npm ci && npm run build`, then use `pip install -r requirements.txt` and `python -m uvicorn app:app --host 0.0.0.0 --port $PORT`.

Official implementation references (Python hosting support rechecked 28 November 2026):
- https://reference.langchain.com/python/langgraph/graph/state/StateGraph
- https://vercel.com/docs/frameworks/backend/fastapi
- https://vercel.com/docs/functions/runtimes/python/python-version

## Scope limits

No forecasting model, retrieval/vector database, ERP writes, tax-loss calculation, or financial auto-approval. Secondary-sales/stockist inventory, physical-return documents, WMS picks and tax-posting records are absent. Those decisions remain explicitly unresolved.
