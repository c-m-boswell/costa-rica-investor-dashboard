"""Source-format parsers: BCCR, BLS, World Bank and ICT (synthetic inputs, no network)."""
import pytest

from dashboard.fetchers import FetchError, find_latest_ict_report, parse_bccr_series, parse_bls, parse_wgi
from dashboard.ict_parse import (IctParseError, parse_country_month_table, parse_multi_year_table,
                                 split_row_with_total)


def test_parse_bccr_series_drops_nulls():
    payload = {"estado": True, "mensaje": "Consulta exitosa", "datos": [{"codigoIndicador": "318", "series": [
        {"fecha": "2026-10-30", "valorDatoPorPeriodo": 455.44},
        {"fecha": "2026-10-31", "valorDatoPorPeriodo": None}]}]}
    df = parse_bccr_series(payload)
    assert df["value"].tolist() == [455.44]


def test_parse_bccr_series_errors():
    with pytest.raises(FetchError):
        parse_bccr_series({"estado": False, "mensaje": "Token inválido", "datos": []})
    with pytest.raises(FetchError):
        parse_bccr_series({"estado": True, "datos": []})


def test_parse_bls_skips_annual_and_records_gaps():
    payload = {"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"data": [
        {"year": "2025", "period": "M13", "value": "320.0", "footnotes": [{}]},
        {"year": "2025", "period": "M11", "value": "324.1", "footnotes": [{}]},
        {"year": "2025", "period": "M10", "value": "-", "footnotes": [
            {"code": "X", "text": "Data unavailable due to the 2025 lapse in appropriations"}]},
    ]}]}}
    df, gaps = parse_bls(payload)
    assert df["date"].tolist() == ["2025-11-01"]
    assert gaps == [{"date": "2025-10-01", "reason": "Data unavailable due to the 2025 lapse in appropriations"}]


def test_parse_wgi():
    payload = [{"page": 1}, [
        {"countryiso3code": "CRI", "date": "2025", "value": 87.04},
        {"countryiso3code": "PAN", "date": "2025", "value": 69.87},
        {"countryiso3code": "PAN", "date": "2024", "value": None},
    ]]
    out = parse_wgi(payload)
    assert out["CRI"]["date"].tolist() == ["2025-12-31"] and len(out["PAN"]) == 1


def test_find_latest_ict_report_picks_newest_recientes_link():
    html = """
    <a href="/en/documents/estad%C3%ADsticas/informes-estad%C3%ADsticos/recientes/2893-2025.html">pdf 2026(1.12 MB)</a>
    <a href="/es/documentos-institucionales/estad%C3%ADsticas/informes-estad%C3%ADsticos/recientes/3276-x.html">pdf 2025(1008 KB)</a>
    <a href="/es/documentos/anuarios/3297-anuario-de-turismo-2025.html">pdf 2027(1 MB)</a>
    """
    year, url = find_latest_ict_report(html)
    assert year == 2026 and url.endswith("2893-2025.html") and url.startswith("https://www.ict.go.cr/")


# ------------------------------------------------------------------ ICT number splitting
def test_split_row_with_total_resolves_space_separated_thousands():
    # Anuario 2020, Estados Unidos: months include values under 1,000 during COVID closures.
    toks = "136 807 146 639 72 093 260 285 361 200 261 1 473 6 120 24 616 45 660 434 775".split()
    months, total = split_row_with_total(toks)
    assert total == 434775
    assert months == [136807, 146639, 72093, 260, 285, 361, 200, 261, 1473, 6120, 24616, 45660]


def test_split_row_with_total_partial_year():
    toks = "100 000 200 000 300 000".split()  # Jan, Feb, YTD total
    assert split_row_with_total(toks) == ([100000, 200000], 300000)


def test_split_row_rejects_inconsistent_rows():
    with pytest.raises(IctParseError):
        split_row_with_total("100 000 200 000 999 999".split())


SAMPLE_REPORT = """CUADRO 1
LLEGADAS INTERNACIONALES DE TURISTAS A COSTA RICA,
TODAS LAS VÍAS, SEGÚN ZONAS Y PAÍSES POR MES 2026
PAÍSES Y/O 2026
ZONAS Enero Febrero Marzo
TOTAL 321 992 331 967 379 818 1 033 777
AMÉRICA DEL NORTE 224 641 230 248 279 226 734 115
ESTADOS UNIDOS 165 662 171 365 219 621 556 648
CUADRO 2
TOTAL 1 1 2
"""


def test_parse_country_month_table():
    t = parse_country_month_table(SAMPLE_REPORT)
    assert t.year == 2026
    assert t.total == [321992, 331967, 379818] and t.total_sum == 1033777
    assert t.us == [165662, 171365, 219621]


SAMPLE_MULTI = """CUADRO 19
LLEGADAS INTERNACIONALES DE ESTADOS UNIDOS A COSTA RICA, POR MES. 2015-2016
Año
2015 2016
TOTAL 1 200 000 900 000
""" + "\n".join(f"{m} 100 000 75 000" for m in [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Setiembre", "Octubre",
    "Noviembre", "Diciembre"]) + "\nFuente: ICT\n"


def test_parse_multi_year_table_with_column_sum_check():
    out = parse_multi_year_table(SAMPLE_MULTI, "ESTADOS UNIDOS A COSTA RICA, POR MES")
    assert out[2015] == [100000] * 12 and out[2016] == [75000] * 12


def test_parse_multi_year_table_rejects_bad_totals():
    with pytest.raises(IctParseError):
        parse_multi_year_table(SAMPLE_MULTI.replace("1 200 000", "1 200 001"), "ESTADOS UNIDOS A COSTA RICA")
