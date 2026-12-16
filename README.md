# VALORA AI

VALORA AI is a financial analysis workspace for historical statements, ratios, an integrated three-statement forecast, DCF, trading comparables, scenarios, sensitivity, a grounded research note, and Excel, PDF and CSV exports.

It is an analytical tool. It is not investment advice.

## Run it locally

Use two terminals from this folder.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

The API creates a SQLite database on startup (`backend/valora.db`) and a local account:

- Email: `demo@valora.ai`
- Password: `ValoraDemo#1`

Sign in on Settings, then use Save study. Change the password if the machine is shared.

Copy `.env.example` to `.env` when you add provider keys. The application runs without them. Yahoo Finance is the default market-data source. If Yahoo rate-limits a request, the screen says so and does not fill in numbers. The labeled demonstration company (`DEMO`, Northwind Industrial) exercises the full model without a network call.

## PostgreSQL

```powershell
docker compose up db
```

Set `DATABASE_URL=postgresql+psycopg://valora:valora@localhost:5432/valora` and run:

```powershell
cd backend
.\.venv\Scripts\alembic upgrade head
```

Startup also calls `create_all`, so a fresh local SQLite file does not need a manual migration. Use Alembic when you want the migration history on PostgreSQL. Do not run `alembic upgrade` against a database that was already created with `create_all` unless you stamp the revision.

`docker compose up --build` starts Postgres, the API and the web app together.

## Data rules

- Consolidated standardised statements are what the connected providers return. Standalone Indian statutory statements are marked unavailable.
- Every displayed market figure carries a source and retrieval time where the provider supplies them.
- Missing lines stay blank.
- Equity risk premium (default 5%) and terminal growth (default 2.5%) are editable assumptions, not retrieved yields.
- US listings can use the Yahoo `^TNX` 10-year yield, with the index convention documented on the WACC panel. That yield is not applied to Indian listings.
- A bank is flagged from its sector and industry. Industrial ratios and unlevered FCFF are labeled as not the standard bank valuation.
- The forecast does not force the balance sheet to balance. Cash comes from the cash flow statement. A revolver is an explicit financing line. Differences stay visible.
- Segment forecasting runs only when Financial Modeling Prep returns segment revenue.

## Credentials

| Variable | Used for |
| --- | --- |
| `FMP_API_KEY` | Financial Modeling Prep stable API. Preferred when `DATA_PROVIDER=auto`. |
| `ALPHAVANTAGE_API_KEY` | Alpha Vantage statements and overview. |
| `OPENAI_API_KEY` | Optional narrative layer. Without it, the analyst stays deterministic. |
| `JWT_SECRET` | Required in production. The development default is rejected when `ENV=production`. |
| `SEC_USER_AGENT` | SEC EDGAR filing index for US tickers. Statement numbers are not parsed from XBRL. |

## Tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest
```

The suite covers WACC, a hand-calculated Gordon DCF, the three-statement identity, the revolver, missing-data blocking, ratios, bank treatment, comps, sensitivity, the demonstration company, Excel formulas, PDF and CSV output, and sign-in.

## Layout

- `backend/app/engine` — ratios, WACC, DCF, three-statement model, comps, scenarios, sensitivity. No network access.
- `backend/app/data` — provider adapters.
- `backend/app/services` — retrieval and valuation orchestration.
- `backend/app/ai` — fact pack and number checks.
- `backend/app/exports` — Excel formulas, PDF, CSV.
- `frontend` — Next.js research workspace.
- `DEVELOPMENT_LOG.md` — what has been tested and what is still open.
