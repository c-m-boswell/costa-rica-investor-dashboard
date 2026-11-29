# Costa Rica Economic Dashboard for a Tourist-Rental Investor

[![Refresh and verify data](https://github.com/c-m-boswell/costa-rica-investor-dashboard/actions/workflows/refresh.yml/badge.svg)](https://github.com/c-m-boswell/costa-rica-investor-dashboard/actions/workflows/refresh.yml)

> **Is Costa Rica's economy, and its tourism sector in particular, growing and stable enough to justify
> buying property to rent to tourists, and what risks should a US-dollar investor watch?**

A Streamlit dashboard of 8 economic indicators for Costa Rica, built only from official sources:

- the central bank (BCCR);
- the statistics institute (INEC);
- the tourism board (ICT);
- the US Bureau of Labor Statistics (BLS);
- the World Bank.

It refreshes on demand, falls back to committed snapshots if a source is down, and comes with a
verification package showing the data match official publications.

**Live app:** [https://costa-rica-investor-dashboard-nlowjeul5ucfzgmjlwnpfk.streamlit.app/](https://costa-rica-investor-dashboard-nlowjeul5ucfzgmjlwnpfk.streamlit.app/) · **Verification:** [VERIFICATION.md](VERIFICATION.md),
[verification/report.md](verification/report.md) · **Sources:** [docs/data_sources.md](docs/data_sources.md)

![Dashboard screenshot](docs/img/dashboard-local.png)

## What it shows

| # | Card | Series (code) | Shown as |
|---|---|---|---|
| 1 | Exchange rate, nominal and real | BCCR reference sell rate (318); BCCR ITCER (24329); INEC CPI; BLS CPI-U | Daily colones per US$. Bilateral real exchange rate and inverted ITCER, both rebased to a 10-year mean of 100, with a ±1 SD band and a valuation label. |
| 2 | Inflation | INEC CPI, June 2026 = 100 (BCCR 98404) | Year-over-year %, with the BCCR target band of 2–4%. |
| 3 | Monetary policy rate | BCCR TPM (3541) | Step line, with markers at each change. |
| 4 | Economic activity | IMAE trend-cycle, total (94995) and régimen definitivo (95058), 2022 = 100 | Year-over-year %. |
| 5 | Tourist arrivals | ICT monthly arrivals, total and United States | 12-month rolling totals, in millions. |
| 6 | Tourism revenue | BCCR balance of payments, travel credits (24011) | Rolling 4-quarter total in US$ millions, and its year-over-year %. |
| 7 | Lodging activity | IMAE accommodation & food services, trend-cycle (95044) | Year-over-year %, with a 3-month average. Substitutes for the hotel index (IMAH), which BCCR doesn't publish; it includes restaurants. |
| 8 | Political stability | World Bank WGI score (GOV_WGI_PV.SC), Costa Rica, Panama, Mexico | Annual score, 0–100. |

Every card shows:
- a metadata footer: units, frequency, a linked source, the latest observation, the transformation,
  and the quotation convention for exchange rates;
- a "Why it matters for a tourist-rental investor" sentence.

## Setup

Requires Python 3.12.

```bash
git clone https://github.com/c-m-boswell/costa-rica-investor-dashboard.git
cd costa-rica-investor-dashboard
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Secrets

| Name | Required | What it is |
|---|---|---|
| `BCCR_TOKEN` | yes | Token for the BCCR SDDE API. To get one, register at https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/, then go to **Mi Perfil → Generar token**. The classic BCCR web service is no longer available. |
| `BCCR_EMAIL` | optional | The email you registered with BCCR. It's used only to check your subscription. |
| `BLS_API_KEY` | optional | A free key from https://data.bls.gov/registrationEngine/. Without it, the keyless BLS v1 API is used. |

Credentials are never committed or printed.

- **App:** reads `st.secrets`.
- **Scripts and CI:** read environment variables.
- **Local runs:** both also fall back to `.streamlit/secrets.toml`, which is git-ignored.

For local use, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in.

## Run locally

```bash
streamlit run app.py
```

- Live data is cached for 24 hours. **Refresh data** clears the cache and refetches every series.
- If a fetch fails, the card shows the committed snapshot from `data/` with a warning naming its date.
- `DASHBOARD_OFFLINE=1 streamlit run app.py` serves the snapshots only, with no network calls.

## Refresh, verify, test

```bash
python scripts/refresh_data.py        # fetch every series, update data/ snapshots + data/refresh_log.json
python scripts/verify_data.py         # write verification/report.md and report.csv (exit 1 on failure)
python -m pytest                      # unit tests, verification tests, app smoke test
python scripts/build_ict_backfill.py  # rebuild the ICT arrivals history from official ICT files
```

The [scheduled workflow](.github/workflows/refresh.yml) runs every Monday, and on manual trigger. It:
- refetches every series;
- runs the verification and the tests;
- commits `data/` and `verification/` when they change.

## Deploy to Streamlit Community Cloud

1. Sign in at https://share.streamlit.io with GitHub and click **Create app**, then **Deploy a public
   app from GitHub**.
2. Choose repository `c-m-boswell/costa-rica-investor-dashboard`, branch `main`, main file `app.py`.
3. Open **Advanced settings**:
   - set **Python version** to 3.12;
   - in **Secrets**, paste:
     ```toml
     BCCR_TOKEN = "your-token"
     BCCR_EMAIL = "you@example.com"
     BLS_API_KEY = ""
     ```
4. Click **Deploy**. To change secrets later, open the app's **⋮ menu → Settings → Secrets**.

## GitHub Actions secrets

The refresh workflow needs these secrets. To add them, open the repository, go to **Settings →
Secrets and variables → Actions → New repository secret**, and add:
- `BCCR_TOKEN`;
- optionally `BCCR_EMAIL` and `BLS_API_KEY`.

Then go to **Actions → Refresh and verify data → Run workflow** to run it once.

## Project layout

```
app.py                       Streamlit app
dashboard/
  config.py                  series registry: codes, catalog URLs, units, frequency; ICT source files
  fetchers.py                BCCR SDDE API, BLS, World Bank, ICT report parser
  ict_parse.py               ICT PDF table parsing, checked against published totals
  data.py                    live fetch with fallback to snapshots
  storage.py                 snapshot CSV + metadata JSON
  transforms.py              YoY, rolling totals, RER, rebasing, ITCER inversion, valuation label
  indicators.py              what each card and KPI displays
  charts.py, cards.py        Plotly helpers; card texts
data/                        snapshots (date,value,series_id) + .meta.json, ICT backfill, refresh log
scripts/                     refresh_data.py, verify_data.py, build_ict_backfill.py, discover_bccr.py
verification/               reference_values.yaml, report.md, report.csv
docs/                        data_sources.md, evidence/ (BCCR catalogs and code checks)
tests/                       pytest suite
PROMPT.md                    the original build brief
```
