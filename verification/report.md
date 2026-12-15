# Verification report

Generated 2026-12-15T10:05:21+00:00 by `scripts/verify_data.py` from the snapshots in `data/`.

**Overall: FAIL** - 139 passed, 3 failed, 0 stale, 1 revised (first-release values later revised by the publisher).

Last data refresh (`data/refresh_log.json`): started 2026-12-15T10:04:38+00:00, 19 series fetched live, 0 kept their previous snapshot, 0 failed.

## Series checks

| Series | Code | Freq. | First | Last | Rows | Format | Coverage | Range | Freshness | Metadata |
|---|---|---|---|---|---|---|---|---|---|---|
| `fx_sell` | 318 | daily | 2013-01-01 | 2026-12-15 | 5097 | PASS | PASS | PASS | PASS | PASS |
| `fx_buy` | 317 | daily | 2013-01-01 | 2026-12-15 | 5097 | PASS | PASS | PASS | PASS | PASS |
| `itcer` | 24329 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `cpi_cr` | 98404 | monthly | 2013-01-01 | 2026-11-01 | 167 | PASS | PASS | PASS | PASS | PASS |
| `cpi_cr_yoy_official` | 98407 | monthly | 2013-01-01 | 2026-11-01 | 167 | PASS | PASS | PASS | PASS | PASS |
| `tpm` | 3541 | daily | 2013-01-01 | 2026-12-15 | 5097 | PASS | PASS | PASS | PASS | PASS |
| `imae_total` | 94995 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `imae_total_yoy_official` | 95262 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `imae_rd` | 95058 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `imae_rd_yoy_official` | 95323 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `travel_credits` | 24011 | quarterly | 2013-03-31 | 2026-06-30 | 54 | PASS | PASS | PASS | PASS | PASS |
| `lodging` | 95044 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `lodging_yoy_official` | 95311 | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `arrivals_total` | Llegadas internacionales, todas las vías: TOTAL | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `arrivals_us` | Llegadas internacionales, todas las vías: Estados Unidos | monthly | 2013-01-01 | 2026-10-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `cpi_us` | CUUR0000SA0 | monthly | 2013-01-01 | 2026-11-01 | 166 | PASS | PASS | PASS | PASS | PASS |
| `wgi_pv_cri` | GOV_WGI_PV.SC | annual | 2013-12-31 | 2025-12-31 | 13 | PASS | PASS | PASS | PASS | PASS |
| `wgi_pv_pan` | GOV_WGI_PV.SC | annual | 2013-12-31 | 2025-12-31 | 13 | PASS | PASS | PASS | PASS | PASS |
| `wgi_pv_mex` | GOV_WGI_PV.SC | annual | 2013-12-31 | 2025-12-31 | 13 | PASS | PASS | PASS | PASS | PASS |

Details for non-passing checks and documented gaps:

- `cpi_us` coverage: **PASS** - first 2013-01-01, last 2026-11-01; documented gaps: 2025-10-01 (Data unavailable due to the 2025 lapse in appropriations)
- `imae_total` spot check yoy 2026-09-01: **FAIL** - reference 2.4 (publication); dashboard 2.327; |difference| 0.073 pp (tol 0.05)
- `imae_rd` spot check yoy 2026-09-01: **FAIL** - reference 3.3 (publication); dashboard 3.113; |difference| 0.187 pp (tol 0.05)
- `imae_total` spot check yoy 2026-03-01: **REVISED** - reference 4.6 (publication); dashboard 4.034; |difference| 0.566 pp (tol 0.05)
- `lodging` spot check yoy 2026-09-01: **FAIL** - reference 2.57 (official table); dashboard 2.030; |difference| 0.540 pp (tol 0.05)

## Transformation checks (independent recalculation vs. what the app displays)

| Check | Status | Detail |
|---|---|---|
| cards computable | PASS | all 8 cards compute from the snapshots |
| inflation yoy | PASS | 155 values; max |difference| vs app = 0.00e+00 |
| inflation yoy range | PASS | min -3.28, max 12.13; allowed [-5, 15] |
| IMAE total yoy | PASS | 154 values; max |difference| vs app = 0.00e+00 |
| IMAE total yoy range | PASS | min -5.49, max 9.93; allowed [-25, 25] |
| IMAE régimen definitivo yoy | PASS | 154 values; max |difference| vs app = 0.00e+00 |
| IMAE régimen definitivo yoy range | PASS | min -10.07, max 11.44; allowed [-25, 25] |
| lodging yoy | PASS | 154 values; max |difference| vs app = 0.00e+00 |
| cpi_cr yoy vs official 98407 | PASS | 143 months since 2015; max |difference| 5.04e-09 pp (tolerance 0.05) |
| imae_total yoy vs official 95262 | PASS | 142 months since 2015; max |difference| 5.04e-09 pp (tolerance 0.05) |
| imae_rd yoy vs official 95323 | PASS | 142 months since 2015; max |difference| 4.79e-09 pp (tolerance 0.05) |
| lodging yoy vs official 95311 | PASS | 142 months since 2015; max |difference| 5.03e-09 pp (tolerance 0.05) |
| lodging yoy 3-month average | PASS | 152 values; max |difference| vs app = 1.42e-14 |
| arrivals 12-month total | PASS | 155 values; max |difference| vs app = 0.00e+00 |
| US arrivals 12-month total | PASS | 155 values; max |difference| vs app = 0.00e+00 |
| US share of last 12 months | PASS | 54.3243% (app 54.3243%) |
| travel credits rolling 4-quarter total | PASS | 51 values; max |difference| vs app = 9.09e-13 |
| travel credits rolling 4-quarter yoy | PASS | 47 values; max |difference| vs app = 5.68e-14 |
| bilateral RER = (CPI_CR/CPI_US)/E | PASS | 166 values; max |difference| vs app = 2.17e-19 |
| bilateral RER rebased (120-month mean = 100) | PASS | 166 values; max |difference| vs app = 5.68e-14 |
| rebased window mean = 100 | PASS | mean 100.0000000000 over 119 months (2016-12-01 to 2026-11-01) |
| ±1 SD band | PASS | SD 6.011550 (app 6.011550) |
| valuation label | PASS | latest 111.46 vs band [93.99, 106.01] -> 'Overvalued vs. 10-year average' (app 'Overvalued vs. 10-year average') |
| ITCER inverted and rebased | PASS | 166 values; max |difference| vs app = 2.84e-14 |

## Spot checks against official publications

Levels must match after rounding to the published precision; rates must be within ±0.05 pp. References and URLs: `verification/reference_values.yaml`.

| Indicator | Series | Period | Reference | Dashboard | Status | Source |
|---|---|---|---|---|---|---|
| exchange_rate | `fx_buy` | 2026-10-30 | 450.80 colones per US$ | 450.80 | PASS | [official table](https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/6?Cuadro=1) |
| exchange_rate | `fx_sell` | 2026-10-30 | 455.44 colones per US$ | 455.44 | PASS | [official table](https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/6?Cuadro=1) |
| exchange_rate | `itcer` | 2022-01-01 | 95.7 index, Jan 1997 = 100 | 95.7 | PASS | [publication](https://gee.bccr.fi.cr/indicadoreseconomicos/Documentos/Informe%20Mensual/2024/IMCE_agosto_2024.pdf) |
| inflation | `cpi_cr` | 2026-09-01 | 0.34 % | 0.343 | PASS | [publication](https://admin.inec.cr/sites/default/files/2026-10/coEconomIPC092026-01.pdf) |
| inflation | `cpi_cr` | 2026-08-01 | -0.17 % | -0.169 | PASS | [publication](https://admin.inec.cr/sites/default/files/2026-10/coEconomIPC092026-01.pdf) |
| inflation | `cpi_cr` | 2025-10-01 | -0.38 % | -0.378 | PASS | [publication](https://admin.inec.cr/sites/default/files/2026-10/coEconomIPC092026-01.pdf) |
| policy_rate | `tpm` | 2026-11-29 | 2.75 % per year | 2.75 | PASS | [publication](https://www.bccr.fi.cr/cr/es/noticias/comunicados-de-prensa/por-unanimidad-la-junta-directiva-del-bccr-acordo-reducir-la-tasa-de-politica-monetaria-en-25-puntos-base-para-ubicarla-en-2,75-porciento-anual.html) |
| policy_rate | `tpm` | 2026-09-24 | 3.00 % per year | 3.00 | PASS | [publication](https://www.bccr.fi.cr/cr/es/noticias/listado-de-noticias/2026/junta-directiva-del-bccr-acordo-mantener-la-tasa-de-politica-monetaria-en-3,00-por-ciento-anual-24-09-2026.html) |
| policy_rate | `tpm` | 2026-01-22 | 3.25 % per year | 3.25 | PASS | [publication](https://www.bccr.fi.cr/cr/es/noticias/comunicados-de-prensa/comunicado-politica-monetaria-01-2026.html) |
| activity | `imae_total` | 2026-09-01 | 2.4 % | 2.327 | FAIL | [publication](https://www.bccr.fi.cr/cr/es/noticias/listado-de-noticias/2026/comentario-sobre-la-economia-nacional-n-6-2026.html) |
| activity | `imae_rd` | 2026-09-01 | 3.3 % | 3.113 | FAIL | [publication](https://www.bccr.fi.cr/cr/es/noticias/listado-de-noticias/2026/comentario-sobre-la-economia-nacional-n-6-2026.html) |
| activity | `imae_rd` | 2026-03-01 | 3.8 % | 3.832 | PASS | [publication](https://www.bccr.fi.cr/cr/es/noticias/listado-de-noticias/2026/indice-mensual-de-actividad-economica-para-marzo-del-2026.html) |
| activity | `imae_total` | 2026-03-01 | 4.6 % | 4.034 | REVISED | [publication](https://www.bccr.fi.cr/cr/es/noticias/listado-de-noticias/2026/indice-mensual-de-actividad-economica-para-marzo-del-2026.html) |
| arrivals | `arrivals_total` | 2025-01-01 to 2025-12-01 | 2,943,991 persons | 2,943,991 | PASS | [publication](https://www.ict.go.cr/es/documentos-institucionales/estadísticas/informes-estadísticos/anuarios/2005-2015/3297-anuario-de-turismo-2025.html) |
| arrivals | `arrivals_total` | 2026-10-01 | 144,010 persons | 144,010 | PASS | [publication](https://www.ict.go.cr/en/documents/estadísticas/informes-estadísticos/recientes/2893-2025.html) |
| arrivals | `arrivals_total` | 2026-01-01 to 2026-10-01 | 2,454,330 persons | 2,454,330 | PASS | [publication](https://www.ict.go.cr/en/documents/estadísticas/informes-estadísticos/recientes/2893-2025.html) |
| arrivals | `arrivals_us` | 2025-01-01 to 2025-12-01 | 1,627,807 persons | 1,627,807 | PASS | [publication](https://www.ict.go.cr/es/documentos-institucionales/estadísticas/informes-estadísticos/recientes/3276-2025-12-llegadas-internacionales.html) |
| travel | `travel_credits` | 2025-03-31 to 2025-12-31 | 5,571 US$ millions | 5,571 | PASS | [official table](https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/768?Cuadro=342) |
| travel | `travel_credits` | 2026-06-30 | 1,321.7 US$ millions | 1,321.7 | PASS | [official table](https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/768?Cuadro=342) |
| lodging | `lodging` | 2026-09-01 | 2.57 % | 2.030 | FAIL | [official table](https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/1591?Cuadro=947) |
| lodging | `lodging` | 2026-03-01 | 5.31 % | 5.358 | PASS | [official table](https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/1591?Cuadro=947) |
| stability | `wgi_pv_cri` | 2025-12-31 | 87.04 score 0-100 | 87.04 | PASS | [official table](https://api.worldbank.org/v2/country/CRI/indicator/GOV_WGI_PV.SC?format=json&date=2025) |
| stability | `wgi_pv_pan` | 2025-12-31 | 69.87 score 0-100 | 69.87 | PASS | [official table](https://api.worldbank.org/v2/country/PAN/indicator/GOV_WGI_PV.SC?format=json&date=2025) |
| stability | `wgi_pv_mex` | 2025-12-31 | 54.95 score 0-100 | 54.95 | PASS | [official table](https://api.worldbank.org/v2/country/MEX/indicator/GOV_WGI_PV.SC?format=json&date=2025) |

Revised first-release values (not failures):

- activity `imae_total` 2026-03-01: published 4.6, current vintage 4.03. First release for March 2026 (trend-cycle 4.6%). Trend-cycle values are revised with each release; the current vintage reads about 4.0%.
