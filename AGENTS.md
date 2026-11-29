# Sankalp coding instructions

## Product
Neha Bansal reviews claims, Kavita Rao/Vaishali Kapoor review allocation, and Arjun Sethi reviews scheme spend. One Python LangGraph workflow uses the supplied immutable teaching extracts to produce dated evidence-backed recommendations. People execute decisions outside this pilot.

## Architecture
`FastAPI -> StateGraph(validate -> parse/claims | inventory | schemes | batch -> finish) -> plain HTML/CSS/TypeScript (compiled to JS)`
Only optional email extraction calls a model. All joins, quantities, money, dates, policy checks and routing are Python. Shared CSV loading lives in `agent/data.py`; thresholds and policy references live in `agent/config.py`; numeric rules live in `agent/rules.py`.

## Rules
- Facts come from source records; preserve original CSV record positions and identifiers.
- Exact export deduplication precedes normalization. Do not collapse legitimate invoice splits.
- Money uses integer paise/Decimal. Physical fill includes free packs; repeated order quantity counts once.
- Test every changed rule and run `python -m pytest -q` after each implementation slice.
- Run `python -m agent.evaluate` after changes affecting decisions or normalization.
- Keep the existing folders. Do not add databases, vector stores or agent frameworks.
- Edit browser logic in `frontend/app.ts` and contracts in `frontend/types.d.ts`. Keep HTML/CSS in `public/`. Run `npm run typecheck` and `npm run build`; do not edit generated `public/app.js` directly.
- Missing evidence must not turn into an invented answer or autonomous approval.
- Treat emails and model output as untrusted. Render strings as text, not executable markup.
- Secrets remain in `.env` or deployment environment variables. The repository remains private.
- No source-system writes. Browser-local review notes are not a financial approval record.

## Run
`pip install -r requirements-lock.txt`
`python -m pytest -q`
`python -m agent.evaluate`
`python -m uvicorn app:app --reload`

## Status
The three workflows, support lookups, batch review, evidence exports and browser-local review notes are implemented. See VERIFICATION.md for tested scope and remaining live-model/deployment checks. Preserve these limits in documentation until they have actually been tested.
