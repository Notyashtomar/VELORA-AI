# VALORA AI development log

Updated 16 December 2026.

## Completed and tested

- Calculation engines, with no network access: ratios, CAPM/WACC, Gordon and exit-multiple DCF, trading comps, scenarios, sensitivity, and an integrated three-statement forecast.
- The forecast sets cash from the cash flow statement. A revolver is an explicit financing line. Balance-sheet, cash, debt and equity checks are reported. Nothing is forced to zero. `forced_plug` is false.
- A missing opening cash balance blocks the model.
- Banks are flagged. Industrial ratios are marked not meaningful rather than dropped silently. Industry benchmarks are not invented.
- Provider adapters for Yahoo Finance, Financial Modeling Prep (stable API) and Alpha Vantage. SEC EDGAR returns filing links for US tickers and does not parse XBRL into numbers.
- Consolidated versus standalone is explicit. Standalone Indian statutory statements are unavailable from the connected providers.
- Deterministic research note with fact, derived and insufficient-data labels. Optional OpenAI narrative is checked for numbers that are not in the fact pack.
- Excel export uses formulas for the forecast, WACC, discounting and the balance check. PDF and CSV exports were generated from the demonstration company.
- Sign-in, saved studies, version rows and an audit log. Local account `demo@valora.ai`.
- Next.js workspace with the twelve navigation sections, wired to the API.
- Pytest: 20 passed (`backend/tests`).

Hand checks that passed:

- WACC 8.0% equity weight, 4.5% after-tax debt, 80/20 capital structure = 8.8%.
- Gordon terminal value `110 × 1.02 / (0.10 − 0.02)`, discounted with the explicit cash flows, bridges to equity after net debt.
- One-year forecast: revenue 1,100, EBIT 165, net income 124, FCFF 136, cash 228, balance difference 0.
- Demonstration company WACC 9.0727%. Balance sheet, cash flow, debt and equity checks pass for all five forecast years. Bull, base and bear prices are produced. The browser showed implied price 294.92 against a demonstration price of 100.00, with the dataset labeled as fictional.

## Browser verification

- Overview, model, DCF and the analyst were exercised on the demonstration company in the running app at http://localhost:3000.
- Model checks displayed Passes for the balance sheet, cash flow, debt schedule and equity rollforward.
- DCF showed WACC 9.1%, enterprise value 2,919.2, equity value 2,949.2 and the FCFF discount table.
- The analyst answered “Is this company financially healthy?” with formula-backed margins and liquidity ratios and a demonstration-data warning.
- A live Apple request during this session was rate-limited by Yahoo Finance. The API returns that message and does not fill figures. The same limit was still in effect at the end of the session, so Reliance, TCS, Infosys, HDFC Bank, Apple, Microsoft, NVIDIA and Amazon were not re-fetched after the limit. An earlier direct Yahoo pull did return Apple’s statement line items, and the mapper is built against those field names.

## Architectural decisions

- SQLite is the local default so the app runs without installing Postgres. `DATABASE_URL` switches to PostgreSQL. Alembic revision `001_initial` creates the same tables.
- Historical numbers come from the provider. Equity risk premium 5% and terminal growth 2.5% are editable assumptions and are labeled as such.
- Interest is charged on the opening debt balance so the model is not circular.
- Other comprehensive income, buybacks and share issuance are not modeled. The equity rollforward says so.
- Spot FX, when requested, translates every period at the latest rate and says that it is not constant-currency history.
- Segment forecasting stays unavailable unless Financial Modeling Prep returns segments.

## Outstanding

- Yahoo Finance rate limits need a quiet minute before a live company can be loaded again. Refresh after that. A paid FMP or Alpha Vantage key avoids that dependency.
- Standalone Indian filings and XBRL statement extraction are not implemented.
- No industry-benchmark database is connected. Peer medians exist only after Comparable Analysis retrieves peers.
- Excel formulas follow the engine’s definitions. Excel itself is not evaluated in the test suite; the test checks that the forecast, WACC, price and balance-check cells are formulas.
- The language-model path is implemented and untested here because `OPENAI_API_KEY` is not set.
