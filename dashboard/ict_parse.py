"""Parsers for ICT arrivals PDFs.

ICT PDFs print numbers with a space as the thousands separator, so the extracted text
"321 992 331 967 ..." does not by itself say where one number ends. These functions
split rows of digit groups into numbers under explicit constraints:

* a number is a leading group of 1-3 digits followed by groups of exactly 3 digits;
* a row of months followed by a row total must satisfy sum(months) == total;
* multi-year tables must have each column's months sum to that column's TOTAL row.

A row is accepted only when exactly one split satisfies the constraints.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
             "setiembre", "octubre", "noviembre", "diciembre"]


class IctParseError(ValueError):
    pass


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).upper()


def _splits(tokens: list[str], max_groups: int, max_count: int | None = None,
            target: int | None = None) -> list[list[int]]:
    """All ways to read `tokens` (digit groups) as a sequence of numbers.

    `max_count` caps how many numbers a split may contain and `target` (if given) is the
    required sum; both prune the search, which is otherwise exponential in row length.
    """
    results: list[list[int]] = []

    def rec(i: int, acc: list[int]) -> None:
        if target is not None and sum(acc) > target:
            return
        if i == len(tokens):
            if target is None or sum(acc) == target:
                results.append(acc.copy())
            return
        if max_count is not None and len(acc) >= max_count:
            return
        head = tokens[i]
        if not (1 <= len(head) <= 3) or (len(head) > 1 and head[0] == "0"):
            return
        num = head
        for j in range(i, min(i + max_groups, len(tokens))):
            if j > i:
                if len(tokens[j]) != 3:
                    break
                num += tokens[j]
            acc.append(int(num))
            rec(j + 1, acc)
            acc.pop()
            if len(results) > 100_000:  # pathological input
                raise IctParseError("too many candidate splits")

    rec(0, [])
    return results


def split_row_with_total(tokens: list[str], max_month_groups: int = 2, max_total_groups: int = 3,
                         n_months: int | None = None) -> tuple[list[int], int]:
    """Split a row of month values followed by their total. Returns (months, total).

    Monthly arrivals are below 1,000,000 (at most 2 groups); totals can have 3 groups.
    """
    candidates = set()
    for k in (1, 2, 3)[:max_total_groups]:
        if k > len(tokens):
            break
        tail = tokens[-k:]
        if not (1 <= len(tail[0]) <= 3) or any(len(t) != 3 for t in tail[1:]):
            continue
        total = int("".join(tail))
        for months in _splits(tokens[:-k], max_month_groups, max_count=n_months or 12, target=total):
            if not months:
                continue
            if n_months is not None and len(months) != n_months:
                continue
            if sum(months) == total:
                candidates.add((tuple(months), total))
    if len(candidates) != 1:
        raise IctParseError(f"expected exactly one consistent split, found {len(candidates)}: {' '.join(tokens)[:120]}")
    months, total = candidates.pop()
    return list(months), total


def split_row_fixed(tokens: list[str], n: int, max_groups: int = 2) -> list[list[int]]:
    """All splits of a row into exactly n numbers (used with column-sum checks)."""
    return [s for s in _splits(tokens, max_groups, max_count=n) if len(s) == n]


_NUM_ROW = re.compile(r"^(?P<label>[^\d]+?)\s+(?P<nums>\d{1,3}(?: \d{1,3})*)\s*$")


def _row(line: str) -> tuple[str, list[str]] | None:
    m = _NUM_ROW.match(line.strip())
    if not m:
        return None
    return _norm(m.group("label")).strip(), m.group("nums").split()


@dataclass
class CountryMonthTable:
    year: int
    total: list[int]  # monthly values available (Jan..)
    total_sum: int
    us: list[int]
    us_sum: int


def parse_country_month_table(text: str) -> CountryMonthTable:
    """Parse the first 'TODAS LAS VÍAS ... SEGÚN ZONAS Y PAÍSES ... POR MES <year>' table.

    Works for yearbooks (Cuadro 1) and monthly reports (Cuadro 1). Reads the TOTAL and
    ESTADOS UNIDOS rows, each of which ends with its row total.
    """
    lines = text.splitlines()
    start = None
    year = None
    for i, line in enumerate(lines):
        # Title may wrap onto the next line, so look at two lines together.
        u = _norm(line + " " + (lines[i + 1] if i + 1 < len(lines) else ""))
        if "TODAS LAS VIAS" in _norm(line) and "PAISES" in u and "POR MES" in u:
            m = re.search(r"POR MES[.,]?\s*(\d{4})", u)
            if m:
                start, year = i, int(m.group(1))
                break
    if start is None or year is None:
        raise IctParseError("country-by-month table not found")

    total_row = us_row = None
    for line in lines[start + 1:]:
        if _norm(line).startswith("CUADRO"):
            break
        r = _row(line)
        if not r:
            continue
        label, toks = r
        if total_row is None and label == "TOTAL":
            total_row = toks
        elif us_row is None and label == "ESTADOS UNIDOS":
            us_row = toks
        if total_row and us_row:
            break
    if not (total_row and us_row):
        raise IctParseError(f"TOTAL/ESTADOS UNIDOS rows not found for {year}")
    tot, tot_sum = split_row_with_total(total_row)
    us, us_sum = split_row_with_total(us_row, n_months=len(tot))
    if any(u > t for u, t in zip(us, tot)):
        raise IctParseError(f"US arrivals exceed total in {year}")
    return CountryMonthTable(year, tot, tot_sum, us, us_sum)


def parse_multi_year_table(text: str, title_keyword: str) -> dict[int, list[int]]:
    """Parse a 'month rows x year columns' table (e.g. Anuario 2017, Cuadros 13 and 19).

    `title_keyword` is matched (accent-insensitively) against the table title line.
    Returns {year: [12 monthly values]}. Validates that each column sums to the TOTAL row.
    """
    lines = text.splitlines()
    key = _norm(title_keyword)
    try:
        start = next(i for i, ln in enumerate(lines) if key in _norm(ln))
    except StopIteration as exc:
        raise IctParseError(f"table '{title_keyword}' not found") from exc
    years: list[int] | None = None
    totals: list[int] | None = None
    rows: dict[int, list[list[int]]] = {}
    for line in lines[start + 1:start + 40]:
        u = _norm(line).strip()
        if u.startswith("CUADRO") or u.startswith("FUENTE"):
            if rows:
                break
        if years is None and re.fullmatch(r"(\d{4}\s+)+\d{4}", u):
            years = [int(y) for y in u.split()]
            continue
        r = _row(line)
        if not r or years is None:
            continue
        label, toks = r
        n = len(years)
        if label == "TOTAL":
            totals = [s for s in _splits(toks, 3, max_count=n) if len(s) == n]  # resolved below
        elif label.lower() in MONTHS_ES:
            rows[MONTHS_ES.index(label.lower())] = split_row_fixed(toks, n)
        if len(rows) == 12 and totals:
            break
    if years is None or totals is None or len(rows) != 12:
        raise IctParseError(f"incomplete table '{title_keyword}'")
    # Resolve each month row: keep candidates consistent with column totals.
    chosen: list[list[int]] = []
    for m in range(12):
        cands = rows[m]
        if len(cands) == 1:
            chosen.append(cands[0])
        else:
            raise IctParseError(f"ambiguous row {MONTHS_ES[m]} in '{title_keyword}' ({len(cands)} splits)")
    # The TOTAL row is accepted only if exactly one reading equals the column sums.
    col_sums = [sum(r[j] for r in chosen) for j in range(len(years))]
    matches = [t for t in totals if t == col_sums]
    if len(matches) != 1:
        raise IctParseError(f"{title_keyword}: monthly columns {col_sums} do not match the TOTAL row")
    return {y: [r[j] for r in chosen] for j, y in enumerate(years)}
