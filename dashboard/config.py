"""Series registry: every series the dashboard uses, with its official code and catalog URL.

Codes were looked up in each publisher's own catalog and confirmed by fetching
data (see docs/data_sources.md and docs/evidence/).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CACHE_DIR = ROOT / ".cache"

# Fetch from January 2013 so that 12-month windows (rolling totals, 3-month averages
# of year-over-year changes) and their own year-over-year changes are complete from
# January 2015, the start of the display window.
FETCH_START = "2013-01-01"
DISPLAY_START = "2015-01-01"

BCCR_API = "https://apim.bccr.fi.cr/SDDE/api/Bccr.GE.SDDE.Publico.Indicadores.API"
BCCR_TABLE_URL = "https://sdd.bccr.fi.cr/es/IndicadoresEconomicos/Inicio/Contenedor/{container}?Cuadro={table}"
BCCR_API_STANDARD = (
    "https://gee.bccr.fi.cr/indicadoreseconomicos/Documentos/DocumentosMetodologiasNotasTecnicas/"
    "Estandar_API_SDDE.pdf"
)
BLS_V1 = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
BLS_V2 = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
WB_API = "https://api.worldbank.org/v2/country/{codes}/indicator/{indicator}"
ICT_STATS_PAGE = "https://www.ict.go.cr/es/estadisticas/informes-estadisticos.html"

REPO_URL = "https://github.com/c-m-boswell/costa-rica-investor-dashboard"
VERIFICATION_REPORT_URL = f"{REPO_URL}/blob/main/verification/report.md"

DAILY, MONTHLY, QUARTERLY, ANNUAL = "daily", "monthly", "quarterly", "annual"


@dataclass(frozen=True)
class SeriesSpec:
    id: str
    name: str
    source: str  # publisher shown on the card
    source_url: str  # official table / catalog page
    code: str  # publisher's code
    units: str
    frequency: str
    job: str  # fetch job that produces this series
    catalog_url: str = ""  # where the code was looked up
    notes: str = ""
    display: bool = True  # False for cross-check-only series


def _bccr(id_, name, code, table, container, units, freq, *, source="BCCR", notes="", display=True):
    return SeriesSpec(
        id=id_,
        name=name,
        source=source,
        source_url=BCCR_TABLE_URL.format(container=container, table=table),
        code=str(code),
        units=units,
        frequency=freq,
        job=f"bccr_{code}",
        catalog_url=f"{BCCR_API}/indicadoresEconomicos/descargar?idioma=ES",
        notes=notes,
        display=display,
    )


SERIES: dict[str, SeriesSpec] = {
    s.id: s
    for s in [
        # 1. Exchange rate
        _bccr("fx_sell", "Reference exchange rate, sell (venta)", 318, 1, 6, "colones per US$", DAILY,
              notes="Quotation: colones per 1 US dollar."),
        _bccr("fx_buy", "Reference exchange rate, buy (compra)", 317, 1, 6, "colones per US$", DAILY,
              notes="Quotation: colones per 1 US dollar. Used for spot checks.", display=False),
        _bccr("itcer", "ITCER multilateral, moving weights", 24329, 856, 525, "index, Jan 1997 = 100", MONTHLY,
              notes="BCCR convention: an increase means a real depreciation of the colón."),
        # 2. Inflation (INEC CPI, republished by BCCR)
        _bccr("cpi_cr", "Consumer price index (IPC), all items", 98404, 1016, 969, "index, June 2026 = 100", MONTHLY,
              source="INEC (via BCCR)",
              notes="BCCR carries the full history rescaled to the June 2026 base."),
        _bccr("cpi_cr_yoy_official", "CPI, official year-over-year change", 98407, 1016, 969, "%", MONTHLY,
              source="INEC (via BCCR)", notes="Cross-check for the calculated rate.", display=False),
        # 3. Policy rate
        _bccr("tpm", "Monetary policy rate (TPM)", 3541, 223, 358, "% per year", DAILY),
        # 4. Economic activity (IMAE, trend-cycle, reference year 2022)
        _bccr("imae_total", "IMAE, total, trend-cycle", 94995, 944, 1588, "index, 2022 = 100", MONTHLY),
        _bccr("imae_total_yoy_official", "IMAE total trend-cycle, official YoY", 95262, 944, 1588, "%", MONTHLY,
              display=False),
        _bccr("imae_rd", "IMAE, régimen definitivo, trend-cycle", 95058, 945, 1589, "index, 2022 = 100", MONTHLY,
              notes="Excludes free-trade-zone (special regime) firms."),
        _bccr("imae_rd_yoy_official", "IMAE régimen definitivo trend-cycle, official YoY", 95323, 945, 1589, "%",
              MONTHLY, display=False),
        # 6. Travel credits (balance of payments, BPM6)
        _bccr("travel_credits", "Balance of payments: travel (viajes) credits", 24011, 342, 768, "US$ millions",
              QUARTERLY, notes="Services exports: travel. BPM6."),
        # 7. Lodging: IMAE lodging & food services (substitute for the discontinued IMAH)
        _bccr("lodging", "IMAE, accommodation and food service activities, trend-cycle", 95044, 947, 1591,
              "index, 2022 = 100", MONTHLY,
              notes="Substitute for the hotel activity index (IMAH), which BCCR does not publish; includes restaurants."),
        _bccr("lodging_yoy_official", "IMAE accommodation & food, official YoY", 95311, 947, 1591, "%", MONTHLY,
              display=False),
        # 5. Tourist arrivals (ICT)
        SeriesSpec("arrivals_total", "International tourist arrivals, all ports of entry", "ICT",
                   ICT_STATS_PAGE, "Llegadas internacionales, todas las vías: TOTAL", "persons", MONTHLY, "ict",
                   catalog_url=ICT_STATS_PAGE,
                   notes="Overnight foreign visitors (DGME records); excludes residents, cruise passengers, crews."),
        SeriesSpec("arrivals_us", "International tourist arrivals from the United States", "ICT",
                   ICT_STATS_PAGE, "Llegadas internacionales, todas las vías: Estados Unidos", "persons", MONTHLY,
                   "ict", catalog_url=ICT_STATS_PAGE,
                   notes="Arrivals by nationality (passport)."),
        # US CPI for the bilateral real exchange rate
        SeriesSpec("cpi_us", "US CPI-U, all items, US city average, NSA", "BLS",
                   "https://data.bls.gov/timeseries/CUUR0000SA0", "CUUR0000SA0", "index, 1982-84 = 100", MONTHLY,
                   "bls", catalog_url="https://www.bls.gov/cpi/data.htm"),
        # 8. Political stability (WGI score 0-100)
        *[
            SeriesSpec(f"wgi_pv_{iso.lower()}", f"Political Stability and Absence of Violence/Terrorism: {country}",
                       "World Bank (WGI)",
                       f"https://data.worldbank.org/indicator/GOV_WGI_PV.SC?locations={iso2}",
                       "GOV_WGI_PV.SC", "score, 0-100", ANNUAL, "wgi",
                       catalog_url="https://api.worldbank.org/v2/indicator/GOV_WGI_PV.SC?format=json",
                       notes="Annual, published with a lag; based on perceptions.")
            for iso, iso2, country in [("CRI", "CR", "Costa Rica"), ("PAN", "PA", "Panama"), ("MEX", "MX", "Mexico")]
        ],
    ]
}

WGI_COUNTRIES = {"CRI": "wgi_pv_cri", "PAN": "wgi_pv_pan", "MEX": "wgi_pv_mex"}
WGI_INDICATOR = "GOV_WGI_PV.SC"
BLS_SERIES = "CUUR0000SA0"


def jobs() -> dict[str, list[str]]:
    """Fetch job id -> series ids it produces."""
    out: dict[str, list[str]] = {}
    for s in SERIES.values():
        out.setdefault(s.job, []).append(s.id)
    return out


@dataclass(frozen=True)
class IctFile:
    key: str
    url: str
    kind: str  # "yearbook_country_month" | "multi_year" | "monthly_report"
    years: tuple[int, ...] = field(default_factory=tuple)
    label: str = ""


_ICT_DOCS = "https://www.ict.go.cr/es/documentos-institucionales/estadísticas/informes-estadísticos"

# Official ICT files used to build the arrivals backfill (data/ict_arrivals_backfill.csv).
ICT_BACKFILL_FILES: list[IctFile] = [
    IctFile("anuario_2017", f"{_ICT_DOCS}/anuarios/2005-2015/1103-2017-1.html", "multi_year", (2013, 2014, 2015, 2016),
            "Anuario de Turismo 2017, Cuadro 13 (total by month 2007-2017) and Cuadro 19 (US by month 2007-2017)"),
    *[
        IctFile(f"anuario_{y}", f"{_ICT_DOCS}/anuarios/2005-2015/{slug}.html", "yearbook_country_month", (y,),
                f"Anuario de Turismo {y}, Cuadro 1 (all ports, by country and month)")
        for y, slug in [
            (2017, "1103-2017-1"), (2018, "1349-2018-1"), (2019, "1583-2019-1"), (2020, "1900-2020-1"),
            (2021, "2073-2021-1"), (2022, "2269-2022-4"), (2023, "2571-2023-12"), (2024, "2863-2024-4"),
        ]
    ],
    IctFile("dic_2025", f"{_ICT_DOCS}/recientes/3276-2025-12-llegadas-internacionales.html", "monthly_report", (2025,),
            "Llegadas internacionales, December 2025 report, Cuadro 1 (all ports, by country and month)"),
]
ICT_ANNUAL_XLSX = IctFile(
    "series_2025", "https://www.ict.go.cr/en/documents/estadísticas/cifras-turísticas/3242-series-sitio-web-ict-2025.html",
    "xlsx", label="Series sitio web ICT 2025 (annual totals 1951-2025; by country 2017-2025)")
ICT_BACKFILL_CSV = DATA_DIR / "ict_arrivals_backfill.csv"
