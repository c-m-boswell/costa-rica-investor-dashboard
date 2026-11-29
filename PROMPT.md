# Build Prompt: Costa Rica Economic Dashboard for a Tourist-Rental Property Investor

## 1. Goal

Build a Streamlit dashboard that tracks 8 economic indicators for Costa Rica from official sources. It should refresh on demand and come with proof that the data is accurate and can be refreshed. Host the code in a new GitHub repository under the user **c-m-boswell** (suggested name: `costa-rica-investor-dashboard`) and deploy it on **Streamlit Community Cloud**.

**Guiding question (show this at the top of the dashboard):**

> Is Costa Rica's economy, and its tourism sector in particular, growing and stable enough to justify buying property to rent to tourists, and what risks should a US-dollar investor watch?

**Investor lens (show as one sentence under the question):** Rental income is earned in US dollars, operating costs (cleaning, maintenance, utilities, management, local taxes) are paid in colones, and guests are mostly foreign visitors (the US is the largest market), plus some domestic travelers.

## 2. Deliverables

1. A working Streamlit app (`app.py`) deployed to Streamlit Community Cloud.
2. A GitHub repo with code, committed data snapshots, tests and a README.
3. A verification package: `scripts/verify_data.py`, a generated `verification/report.md`, a written `VERIFICATION.md`, and a scheduled GitHub Actions workflow that refreshes and re-verifies the data.
4. This prompt, saved in the repo as `PROMPT.md`.

## 3. Ground rules

- **Official sources only:** the central bank (BCCR), the national statistics institute (INEC), the tourism board (ICT), the US Bureau of Labor Statistics (BLS) and the World Bank. No news sites, aggregators or social media as data sources.
- **Never hard-code or commit credentials.** Read `BCCR_EMAIL`, `BCCR_TOKEN` and the optional `BLS_API_KEY`:
  - from `st.secrets` in the app;
  - from environment variables in scripts and CI.

  Add `.streamlit/secrets.toml` to `.gitignore` and commit a `.streamlit/secrets.toml.example` with placeholder values. Never print tokens in logs or error messages.
- **Don't guess series codes.** Look up each code in the source's own catalog, record the code and the catalog URL in the config, and confirm it by fetching data.
- **If a series can't be retrieved, or its history doesn't reach back to January 2015,** stop and tell me what you found. Propose the closest official substitute before continuing.
- **Ask me before** creating the GitHub repo, pushing, or doing anything that needs my accounts.
- **Work in the phases in section 9.** Commit after each phase with a clear message.

## 4. Data sources and access

### BCCR (Banco Central de Costa Rica)
- The user will register for the free web-service token at https://www.bccr.fi.cr/indicadores-economicos/servicio-web. Access requires the registered email plus the token.
- **Classic endpoint:** `https://gee.bccr.fi.cr/Indicadores/Suscripciones/WS/wsindicadoreseconomicos.asmx/ObtenerIndicadoresEconomicosXML`
  - Parameters: `Indicador`, `FechaInicio` and `FechaFinal` (dd/mm/yyyy), `Nombre`, `SubNiveles` (N), `CorreoElectronico`, `Token`.
- In 2025 the BCCR moved its indicators website to a new system (https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/). Before building:
  - confirm the classic web service still works;
  - check whether the BCCR now documents a newer API for that system; if so, use it.
- Find each indicator's code in the BCCR catalog.
  - The legacy codes 317 (reference rate, buy) and 318 (reference rate, sell) are a good first test. Confirm them anyway.

### INEC
- The consumer price index (IPC) is produced by INEC.
- Retrieve it through the BCCR service if the BCCR republishes it there. Otherwise use INEC's own files.
- Cite INEC as the source either way.

### ICT (Instituto Costarricense de Turismo)
- Monthly international arrivals reports ("Llegadas internacionales") are posted as files on ict.go.cr, under Estadísticas → Informes estadísticos.
- There is no API (see indicator 5 for how to handle this).

### BLS
- US CPI-U, all items, US city average, not seasonally adjusted. Series `CUUR0000SA0`.
- API: `https://api.bls.gov/publicAPI/v2/timeseries/data/`. Use `BLS_API_KEY` if present; otherwise use the keyless v1 endpoint.
- Cache results, because keyless calls are rate-limited.

### World Bank
- API: `https://api.worldbank.org/v2/country/{codes}/indicator/{indicator}?format=json`, for the Worldwide Governance Indicators (WGI).

## 5. Sample period and data handling

- **Display:** January 2015 to the latest observation.
- **Fetch:** from January 2014, so that year-over-year changes start in January 2015 and the 10-year average has enough history.
- **Storage:** save each series as a tidy CSV in `data/` (columns: `date`, `value`, `series_id`), plus a metadata JSON with:
  - source and source URL;
  - code;
  - units;
  - frequency;
  - `fetched_at`;
  - first and last observation dates.
- **Caching:** fetch live with `st.cache_data` (24-hour expiry).
- **Fallback:** if a live fetch fails, use the last committed snapshot. Show a visible warning on that chart naming the snapshot's date.
- **Date conventions:** pick one and state it in the methodology tab. For example: monthly data dated the first day of the month, quarterly data dated the last day of the quarter.

## 6. The 8 indicators

Every chart card must show a metadata footer with:
- units;
- data frequency;
- source, linked;
- latest observation date;
- any transformation applied;
- for exchange rates, the quotation convention.

Each card also gets one plain-English sentence starting "Why it matters for a tourist-rental investor:".

### 1. Exchange rate: nominal and real (one card, two panels)

**Panel A: Nominal rate.**
- Series: BCCR reference exchange rate, sell side, colones per 1 US dollar, daily.
- Chart the daily values.
- Quotation note: "Colones per US dollar. A higher number means a weaker colón, so your dollar income buys more locally."

**Panel B: Real value of the colón vs. its 10-year average.**

*Main line: bilateral real exchange rate against the US.*
- Formula: `RER_t = (CPI_CR_t / CPI_US_t) / E_t`, where:
  - `E_t` is the monthly average of the daily colones-per-USD rate;
  - `CPI_CR` is the INEC CPI index;
  - `CPI_US` is BLS CPI-U.
- A higher value means a stronger colón in real terms: Costa Rica is more expensive for dollar earners and US visitors.
- Rebase so the trailing 10-year mean (latest 120 months) equals 100.

*Second line: BCCR's multilateral real effective exchange rate index (Índice de tipo de cambio efectivo real multilateral, ITCER), monthly.*
- Check the BCCR methodology for the index's direction. Central American real exchange rate indices usually rise with real depreciation.
- If that's the case here, invert it (`mean / value × 100`) so both lines read "up = stronger colón".
- Rebase it the same way, and explain both steps in the card note.

*Valuation band and label.*
- Shade a band of ±1 standard deviation around 100, calculated over the same 120 months.
- Label, based on the latest bilateral value; show it on the card and in the KPI row along with the % deviation from 100:
  - above +1 SD: "Overvalued vs. 10-year average";
  - below −1 SD: "Undervalued vs. 10-year average";
  - otherwise: "Near 10-year average".
- Note on the card that the 10-year window rolls forward with each refresh.

### 2. Inflation

- Series: INEC consumer price index (IPC), all items, monthly.
- Show the year-over-year % change, calculated from the index.
- Cross-check the calculated changes against the officially published year-over-year rate.
- Shade the BCCR target band: 3% ± 1 percentage point (2% to 4%).
- State the index's base period.

### 3. Monetary policy rate

- Series: BCCR Tasa de Política Monetaria (TPM), % per year.
- Draw it as a step line, with markers where the rate changed.
- Why it matters: it drives colón lending rates, which matters if the purchase is financed locally.

### 4. Economic activity: whole economy vs. domestic economy

- Series: BCCR Monthly Index of Economic Activity (IMAE), trend-cycle version (*serie tendencia-ciclo*), monthly. Two lines:
  - **total**;
  - **régimen definitivo**, which excludes free trade zones and approximates the local economy that domestic tourists come from.
- Show the year-over-year % change.
- State the national-accounts reference year, and note that recent months are revised.

### 5. International tourist arrivals

- Source: ICT monthly reports of arrivals through all ports of entry. Two lines: **total** and **United States**.
- Show the 12-month rolling total (in millions) for both.
- The caption shows the latest month, its year-over-year change, and the US share of the last 12 months.
- Shade the 2020–2021 COVID-19 period.
- ICT has no API. Build two things:
  - **(a) A backfill CSV** for January 2014 to latest, using ICT's official monthly, half-year and annual reports. Record which files you used in `docs/data_sources.md`.
  - **(b) A fetcher** that finds and parses the newest monthly file on ICT's statistics pages and appends it.

  If parsing fails, use the committed CSV and show the fallback warning.

### 6. Tourism revenue in US dollars

- Series: BCCR balance of payments, services, travel (*viajes*) credits, US$ millions, quarterly.
- Show the rolling 4-quarter total and its year-over-year % change.
- Shade the 2020–2021 COVID-19 period.

### 7. Lodging activity

- Series: BCCR Monthly Hotel Activity Index (Índice Mensual de la Actividad Hotelera, IMAH), monthly.
- Show the year-over-year % change (same month a year earlier, which avoids seasonality) with a 3-month moving average.

**Checks and fallbacks:**
- **First, confirm the IMAH has current data.** The BCCR suspended its hotel survey in 2025, and the related hotel occupancy series ends in December 2024. Don't use the occupancy series.
- **If the IMAH's current base doesn't reach back to 2015,** splice in the older base series by linking the ratio at an overlapping month. Document how.
- **If the IMAH is discontinued or not current,** use the IMAE activity "Actividades de alojamiento y de servicio de comidas" (hotels & restaurants), trend-cycle, year-over-year. Note on the card that it includes restaurants.

Card note: covers both foreign and domestic guests, and is the closest official measure of lodging demand.

### 8. Political stability

- Source: World Bank WGI, "Political Stability and Absence of Violence/Terrorism".
- Use the 0–100 score (`GOV_WGI_PV_SC`, 2025 revision) if the API serves it. Otherwise use the estimate (`GOV_WGI_PV_EST`, roughly −2.5 to +2.5) and label it accordingly.
- Annual; new data usually comes out each October.
- Show Costa Rica plus Panama and Mexico as reference lines (competing destinations).
- Note that the score is annual, lagged and based on perceptions.

## 7. Dashboard layout

- **Header:** title, guiding question, and the investor-lens sentence.
- **Data status bar:**
  - "Data last refreshed: <timestamp>";
  - a **Refresh data** button that clears the cache, refetches every series, and shows each series' status (OK / using snapshot / failed);
  - a link to the verification report.
- **KPI row:** each item shows its latest observation date.
  - nominal exchange rate;
  - real-exchange-rate valuation label and % deviation;
  - inflation (year over year);
  - policy rate;
  - domestic-economy activity (year over year);
  - arrivals (12-month total, year over year);
  - WGI score.
- **Chart grid:**
  - two columns on desktop;
  - Plotly charts with hover values;
  - a zero line on % change charts;
  - no dual y-axes;
  - consistent colors across cards.
- **Date-range control,** defaulting to January 2015 to latest.
- **"Data & methodology" tab:**
  - a table of every series: source, code, units, frequency, transformation, first and last observation, row count, `fetched_at`;
  - a CSV download for each series;
  - the date conventions.

## 8. Verification (required deliverable)

### 8.1 Automated data checks

`scripts/verify_data.py` runs locally and in CI, and writes `verification/report.md` and `verification/report.csv`. For every series it checks:

- **Format:** dates parse, values are numeric, no duplicate dates, sorted.
- **Coverage:** first observation on or before January 2015 (or a documented exception); no unexpected gaps.
- **Plausible ranges:**
  - colones per USD: 400–750;
  - inflation (yearly): −5% to 15%;
  - policy rate: 0–15%;
  - WGI score: 0–100;
  - set sensible ranges for the rest.
- **Freshness:** the latest observation is within the normal publication lag. A stale series is flagged as "stale", not treated as a failure.
  - daily: within 7 days;
  - monthly: within 100 days of month-end;
  - quarterly: within 200 days of quarter-end;
  - annual: within 30 months.
- **Transformations:** recalculate the year-over-year changes, rolling totals and rebasing independently, and confirm they match what the app displays.

### 8.2 Spot checks against official publications

Create `verification/reference_values.yaml` with at least 2 reference values per indicator. Each entry has: date, value, units, the official URL where you found it, and the date you accessed it.

The script compares the dashboard's value to each reference:
- published levels must match exactly, allowing for rounding;
- rates must be within ±0.05 percentage points.

Look up the reference values in official releases yourself. The figures below come from press reports of official releases. Confirm each one against the official source before using it:
- **ICT arrivals:**
  - 2,943,991 in full-year 2025;
  - 144,010 in October 2026;
  - 2,454,330 in January–October 2026.
- **BCCR IMAE (trend-cycle):** +4.6% year over year in March 2026.
- **INEC inflation:** 0.34% year over year in September 2026.
- **BCCR reference exchange rates on 30 October 2026:** ₡450.80 buy, ₡455.44 sell.
- **Travel receipts:** US$5,571 million in 2025.
- **Policy rate:** 3.25% after the April 2026 cut. Check for later changes.

### 8.3 Unit tests

Write `pytest` tests with small synthetic inputs for:
- year-over-year change;
- rolling totals;
- rebasing to the 10-year mean;
- the real exchange rate formula;
- the ITCER inversion;
- the ±1 SD valuation label;
- the fallback-to-snapshot path (simulate a failed fetch).

### 8.4 Proof of refresh

1. **Scheduled workflow:** `.github/workflows/refresh.yml` runs weekly and on manual trigger. It:
   - installs dependencies;
   - fetches every series using GitHub repository secrets;
   - runs `verify_data.py` and the tests;
   - commits the updated `data/` and `verification/` folders if anything changed.

   Add the workflow's status badge to the README.
2. **In the app:** the refresh button and timestamps described in section 7.
3. **`VERIFICATION.md`** containing:
   - the methodology;
   - a summary table of check results;
   - the spot-check table with official links;
   - links to successful workflow runs and the commits they produced;
   - a checklist for me to capture before-and-after screenshots of clicking Refresh in the deployed app.

## 9. Phases and checkpoints

1. **Source discovery.**
   - Test access to every source.
   - Find and confirm every code.
   - Confirm history back to 2014 and the latest observation.
   - Write `docs/data_sources.md`.
   - **Stop and report to me** before building the app, including any series that needs a substitute.
2. **Data layer:** fetchers, snapshots, metadata, fallback logic, tests.
3. **Transformations:** a transformation module and its tests.
4. **Streamlit app:**
   - build the layout in section 7;
   - run it locally with `streamlit run app.py`;
   - check that every card renders with a complete metadata footer.
5. **Verification:** the script, reference values, report, `VERIFICATION.md` draft and GitHub Actions workflow.
6. **Publish:**
   - README covering setup, secrets, running locally, and deploying to Streamlit Community Cloud (including where to paste secrets);
   - ask me, then create the repo and push;
   - guide me through deployment and through adding the GitHub Actions secrets;
   - run the workflow once and finish `VERIFICATION.md`.
