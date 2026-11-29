# Data sources

Source discovery was done on **2026-11-29**. Every code below was looked up in the
publisher's own catalog and confirmed by fetching data. The evidence is in
[`docs/evidence/`](evidence/):

- the BCCR catalogs as downloaded from the API;
- table metadata;
- code checks (first and last observation);
- spot checks.

Display window: January 2015 to latest. Fetch window: from January 2014. All BCCR series
below return data from December 2013.

## Access summary

| Source | Access method | Credentials |
|---|---|---|
| BCCR (Banco Central de Costa Rica) | **SDDE REST API**: `https://apim.bccr.fi.cr/SDDE/api/Bccr.GE.SDDE.Publico.Indicadores.API` | `BCCR_TOKEN` (Bearer). `BCCR_EMAIL` is used only for the optional subscription check. |
| INEC (CPI) | Republished by BCCR in the SDDE API (table 1016). Cited as INEC. | via BCCR token |
| ICT (tourist arrivals) | Official PDF/XLSX reports on ict.go.cr (no API) | none |
| BLS (US CPI-U) | `https://api.bls.gov/publicAPI/v2/timeseries/data/` with key; keyless v1 otherwise | optional `BLS_API_KEY` |
| World Bank (WGI) | `https://api.worldbank.org/v2/country/{codes}/indicator/{id}?format=json` | none |

### BCCR: the classic web service no longer works; we use the new SDDE API

- The classic SOAP/XML endpoint
  `https://gee.bccr.fi.cr/Indicadores/Suscripciones/WS/wsindicadoreseconomicos.asmx/ObtenerIndicadoresEconomicosXML`
  returned **HTTP 503** on 2026-11-29.
- The old registration page `https://www.bccr.fi.cr/indicadores-economicos/servicio-web`
  returns **404**.
- The BCCR moved all statistics to the new SDDE site on 1 November 2025.
- The replacement API is documented in the official standard
  [*Estándar electrónico para usar el nuevo SDDE*](https://gee.bccr.fi.cr/indicadoreseconomicos/Documentos/DocumentosMetodologiasNotasTecnicas/Estandar_API_SDDE.pdf)
  (effective 7 April 2025).
  - **Token:** register at https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/, then **Mi Perfil → Generar token**.
  - **Header:** `Authorization: Bearer <token>`.
  - **Series:** `GET /indicadoresEconomicos/{codigo}/series?fechaInicio=yyyy/mm/dd&fechaFin=yyyy/mm/dd&idioma=ES`
  - **Metadata:** `GET /indicadoresEconomicos/{codigo}/metadata?idioma=ES`
  - **Catalogs (XLSX):** `GET /indicadoresEconomicos/descargar?idioma=ES` and `GET /cuadro/descargar?idioma=ES`
- The token is a JWT whose `exp` claim is 253402300800, which is year 10000, so it does not expire in practice.
- BCCR dates are stamped:
  - daily series: the calendar day. Weekends and holidays carry a published value.
  - monthly series: the **last day of the month**.
  - quarterly series: the **last day of the quarter**.

Table links follow the pattern `https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/{container}?Cuadro={table}`.

## Series by indicator

### 1. Exchange rate: nominal and real

| Series | Code | Table (container) | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| Reference rate, **sell** (*venta*) | **318** | 1 (6) | Daily | colones per US$ | 2013-12-01 → 2026-11-29 |
| Reference rate, buy (*compra*), spot check only | 317 | 1 (6) | Daily | colones per US$ | 2013-12-01 → 2026-11-29 |
| ITCER multilateral, moving weights | **24329** | 856 (525) | Monthly | index, Jan 1997 = 100 | 2013-12-31 → 2026-09-30 |

- **Older series, not used:**
  - the fixed-weight multilateral index **322** (table 93) ends November 2014;
  - the bilateral-with-US index **323** (table 23) ends November 2014.

  24329 is the BCCR's current ITCER.
- **ITCER direction:** a rise means a **real depreciation** of the colón. The BCCR's
  [August 2024 monthly economic report](https://gee.bccr.fi.cr/indicadoreseconomicos/Documentos/Informe%20Mensual/2024/IMCE_agosto_2024.pdf),
  section 5, says an increase "implica una leve depreciación real de la moneda local". The data agrees:
  - June 2022: 98.6, with the colón at ₡692.6 per US$ (weak);
  - September 2026: 73.9, with the colón at ₡452.1 per US$ (strong).

  The app therefore inverts the ITCER (`mean / value × 100`) so that up = stronger colón.
- The bilateral real exchange rate is calculated from 318, the CPI (98404) and BLS CPI-U, as described in PROMPT.md §6.1.

### 2. Inflation (INEC CPI, retrieved through BCCR)

| Series | Code | Table | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| CPI level, **June 2026 = 100** | **98404** | 1016 (969) | Monthly | index | 2013-12-31 → 2026-10-31 |
| CPI official year-over-year % (for the cross-check) | **98407** | 1016 | Monthly | % | 2013-12-31 → 2026-10-31 |
| CPI level, Dec 2020 = 100 (old base, for reference) | 89635 | 51 (2035) | Monthly | index | 2013-12-31 → 2026-10-31 |

- **INEC changed the CPI base to June 2026 = 100.** The September 2026 release
  ([INEC](https://admin.inec.cr/sites/default/files/2026-10/coEconomIPC092026-01.pdf)) cites "IPC base junio 2026".
- BCCR series 98404 already carries the full history on the new base, back to 1976. Its ratio to
  the old-base series is constant at 0.916414 from 2014 on, so the history was simply rescaled and
  **year-over-year rates are identical** across bases (largest difference since 2015: 0.0000 pp).
  No splicing is needed.
- The year-over-year rate calculated from 98404 matches the official rate (98407) exactly since 2015.
- Source citation: **INEC**, Índice de Precios al Consumidor, via BCCR SDDE table 1016.

### 3. Monetary policy rate

| Series | Code | Table (container) | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| Tasa de Política Monetaria (TPM) | **3541** | 223 (358) | Daily | % per year | 2013-12-01 → 2026-11-29 (2.75%) |

Recent changes, from the series and the BCCR press releases:

| Effective date | Rate |
|---|---|
| 2025-12-19 | 3.25% |
| 2026-07-24 | 3.00% |
| 2026-11-27 | 2.75% |

**There was no April 2026 cut:** the rate stayed at 3.25% from December 2025 until July 2026.

### 4. Economic activity (IMAE, trend-cycle)

| Series | Code | Table (container) | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| IMAE total, trend-cycle, level | **94995** | 944 (1588) | Monthly | index, 2022 = 100 | 2013-12-31 → 2026-09-30 |
| IMAE total, trend-cycle, official YoY % (cross-check) | 95262 | 944 | Monthly | % | same |
| IMAE **régimen definitivo**, trend-cycle, level | **95058** | 945 (1589) | Monthly | index, 2022 = 100 | 2013-12-31 → 2026-09-30 |
| IMAE régimen definitivo, trend-cycle, official YoY % | 95323 | 945 | Monthly | % | same |

- **National-accounts reference year: 2022.** The IMAE was re-referenced to 2022 = 100.
  - The older 2017-reference tables (228 and 231) **stop at September 2025** and are not used.
  - The 2012- and 1991-reference tables are historical.
- The year-over-year rates calculated from the levels match the official rates exactly since 2015.
- Trend-cycle values for recent months are revised with every release. See the March 2026 note under *Reference-value findings*.

### 5. International tourist arrivals (ICT)

Arrivals are counted through all ports of entry ("todas las vías"). Two series:

- **Total arrivals**, by month;
- **arrivals of US nationals** (Estados Unidos), by month.

The ICT data comes from the Dirección General de Migración y Extranjería (DGME). It counts
foreign tourists who stay overnight and excludes residents, cruise passengers, crews and land
transport workers. ICT has no API. The backfill uses these official files from
https://www.ict.go.cr/es/estadisticas/informes-estadisticos.html:

| Data | File (ICT) | Table |
|---|---|---|
| Total arrivals by month, 2013–2025 | *Anuario de Turismo 2025*: `/es/documentos-institucionales/estadísticas/informes-estadísticos/anuarios/2005-2015/3297-anuario-de-turismo-2025.html` | Cuadro 6 |
| US arrivals by month, 2014–2016 (and 2007–2017) | *Anuario 2017*: `.../anuarios/2005-2015/1103-2017-1.html` | Cuadro 19 |
| US arrivals by month, 2017 | *Anuario 2017* | Cuadro 1 |
| US arrivals by month, 2018 | *Anuario 2018*: `.../anuarios/2005-2015/1349-2018-1.html` | Cuadro 1 |
| US arrivals by month, 2019 | *Anuario 2019*: `.../anuarios/2005-2015/1583-2019-1.html` | Cuadro 1 |
| US arrivals by month, 2020–2024 | *Anuarios 2020–2024*: `.../1900-2020-1.html`, `.../2073-2021-1.html`, `.../2269-2022-4.html`, `.../2571-2023-12.html`, `.../2863-2024-4.html` | Cuadro 1 (to be confirmed per file in Phase 2) |
| US and total by month, 2025 | December 2025 monthly report: `.../recientes/3276-2025-12-llegadas-internacionales.html` | Cuadro 1 |
| US and total by month, 2026 to date | Current-year monthly report ("pdf 2026", "recientes" section): `/en/documents/estadísticas/informes-estadísticos/recientes/2893-2025.html` | Cuadro 1 |
| Annual totals 1951–2025 (cross-check) | XLSX "Series sitio web ICT 2025": `/en/documents/estadísticas/cifras-turísticas/3242-series-sitio-web-ict-2025.html` | TV_1951-2025, Todas_vías |

**Fetcher design.** The live fetcher scrapes the "Informes estadísticos" page for the
current-year file in the "recientes" section and parses Cuadro 1. That table holds the TOTAL
and ESTADOS UNIDOS rows by month, with thousands separated by spaces. The parsed months are
appended to the committed backfill CSV. If parsing fails, the app uses the committed CSV and
shows the fallback warning.

**Consistency check.** US annual totals agree across editions. For example, 2016 is
1,233,277 in both the 2017 and 2025 yearbooks.

**Latest data.** October 2026 (report on the ICT site as of 2026-11-29).

### 6. Tourism revenue: balance of payments, travel credits

| Series | Code | Table (container) | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| Viajes, **credit** (Services → Exports → Viajes), BPM6 | **24011** | 342 (768) | Quarterly | US$ millions | 2013-12-31 → 2026-06-30 |

- In table 342, code 24024 is the travel **debit** (imports). Codes 25255 and 25268 (table 367)
  are seasonally adjusted. Codes 7, 1779, 3467 and 3478 are BPM5 series that end in 2015.
  None of these is used.
- Annual sum for 2025: **5,571.3**, which matches the published US$5,571 million.

### 7. Lodging activity: substitute for the IMAH

- **There is no Monthly Hotel Activity Index (IMAH) in the BCCR catalog.** A search of all
  indicator names for "actividad hotelera", "IMAH" and "hotel" found none.
- The related nights-sold index (**84953**) and occupancy rate (84954), table 874, **end in
  March 2025**. They were last published 2025-05-05.
- The BCCR's note on that table says publication was suspended indefinitely from May 2025.
  Occupancy is excluded as instructed.

The dashboard uses your planned fallback:

| Series | Code | Table (container) | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| IMAE, *Actividades de alojamiento y servicios de comida* (I), trend-cycle, level | **95044** | 947 (1591) | Monthly | index, 2022 = 100 | 2013-12-31 → 2026-09-30 |
| Same, official YoY % (cross-check) | 95311 | 947 | Monthly | % | same |

The card states that this measure **includes restaurants**. The year-over-year rate calculated
from 95044 matches 95311 exactly since 2015.

### 8. Political stability (World Bank WGI)

| Series | Code | Countries | Freq. | Units | Confirmed range |
|---|---|---|---|---|---|
| Political Stability and Absence of Violence/Terrorism, **score 0–100** | **GOV_WGI_PV.SC** | CRI, PAN, MEX | Annual | score 0–100 | 2012 → 2025 |
| (Estimate, −2.5 to +2.5; not used because the score is available) | GOV_WGI_PV.EST | | Annual | | 2012 → 2025 |

- The API also accepts the underscore form `GOV_WGI_PV_SC`. Catalog:
  https://api.worldbank.org/v2/indicator/GOV_WGI_PV.SC
- Latest values (2025): Costa Rica 87.04, Panama 69.87, Mexico 54.95.

### US CPI (for the real exchange rate)

| Series | Code | Freq. | Units | Confirmed |
|---|---|---|---|---|
| CPI-U, all items, US city average, NSA | **CUUR0000SA0** | Monthly | index, 1982–84 = 100 | latest 2026-10 = 337.511 |

The keyless v1 endpoint returns about 3 years per request, so the fetcher requests the history in chunks and caches the result.

## Date conventions (used in the app)

| Frequency | Stored as |
|---|---|
| Daily | the calendar date as published |
| Monthly | the **first day of the month**. BCCR month-end dates are converted. |
| Quarterly | the **last day of the quarter**, as published by BCCR |
| Annual | 31 December of the year |

## Reference-value findings (checked against the brief)

| Brief says | Official finding | Status |
|---|---|---|
| ICT arrivals 2025 = 2,943,991 | 2,943,991 (Anuario 2025, Cuadro 6; ICT XLSX) | ✅ confirmed |
| ICT October 2026 = 144,010 | 144,010 (ICT 2026 monthly report, Cuadro 1) | ✅ confirmed |
| ICT Jan–Oct 2026 = 2,454,330 | 2,454,330 (same report) | ✅ confirmed |
| INEC CPI year-over-year, Sep 2026 = 0.34% | 0.34% (INEC release, 7 Oct 2026); BCCR 98407 = 0.3431 | ✅ confirmed |
| BCCR reference rate 30 Oct 2026: 450.80 buy / 455.44 sell | 450.80 / 455.44 (codes 317/318) | ✅ confirmed |
| Travel receipts 2025 = US$5,571M | 5,571.3 (sum of 24011, 2025Q1–Q4) | ✅ confirmed |
| IMAE trend-cycle, Mar 2026 = +4.6% YoY | The original release ([BCCR](https://www.bccr.fi.cr/cr/es/noticias/listado-de-noticias/2026/indice-mensual-de-actividad-economica-para-marzo-del-2026.html)) said 4.6%. The **current vintage is 4.00%** (95262); trend-cycle values have been revised. The original and seasonally adjusted series show 4.63% and 4.64% for March 2026. | ⚠️ revised; spot check will use current-vintage values |
| Policy rate 3.25% "after the April 2026 cut" | 3.25% since 19 Dec 2025, with **no April 2026 cut**; 3.00% from 24 Jul 2026; **2.75% from 27 Nov 2026** ([BCCR, 26 Nov 2026](https://www.bccr.fi.cr/cr/es/noticias/comunicados-de-prensa/por-unanimidad-la-junta-directiva-del-bccr-acordo-reducir-la-tasa-de-politica-monetaria-en-25-puntos-base-para-ubicarla-en-2,75-porciento-anual.html)) | ❌ brief is inaccurate; corrected |
