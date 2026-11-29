"""Text shown on each card: why it matters, transformation notes, and which series it uses."""
from __future__ import annotations

GUIDING_QUESTION = (
    "Is Costa Rica's economy, and its tourism sector in particular, growing and stable enough to justify "
    "buying property to rent to tourists, and what risks should a US-dollar investor watch?"
)
INVESTOR_LENS = (
    "Rental income is earned in US dollars, operating costs (cleaning, maintenance, utilities, management, "
    "local taxes) are paid in colones, and guests are mostly foreign visitors (the US is the largest market), "
    "plus some domestic travelers."
)

# Card id -> series it draws on (drives fallback warnings and footers).
CARD_SERIES = {
    "exchange_rate": ["fx_sell", "itcer", "cpi_cr", "cpi_us"],
    "inflation": ["cpi_cr", "cpi_cr_yoy_official"],
    "policy_rate": ["tpm"],
    "activity": ["imae_total", "imae_rd"],
    "arrivals": ["arrivals_total", "arrivals_us"],
    "travel": ["travel_credits"],
    "lodging": ["lodging"],
    "stability": ["wgi_pv_cri", "wgi_pv_pan", "wgi_pv_mex"],
}

WHY = {
    "exchange_rate": "Your rent arrives in dollars but your costs are paid in colones, so a stronger colón "
                     "(a lower nominal rate, a higher real index) squeezes your margin and makes Costa Rica "
                     "pricier for US guests.",
    "inflation": "Local inflation raises your colón operating costs (cleaning, maintenance, utilities, wages); "
                 "low, stable inflation keeps those costs predictable.",
    "policy_rate": "It drives colón lending rates, which matters if the purchase is financed locally.",
    "activity": "The domestic economy (régimen definitivo) drives domestic travel demand and local cost "
                "pressures; free-trade-zone exports can lift the total without helping local tourism.",
    "arrivals": "Foreign visitors, mostly from the US, are your main guests; the 12-month total shows the demand "
                "trend without the seasonal swings.",
    "travel": "Visitor spending in dollars measures the size of the market your rental competes for, not just "
              "the number of people.",
    "lodging": "It is the closest official monthly measure of lodging demand, covering both foreign and "
               "domestic guests.",
    "stability": "Political stability protects property rights and Costa Rica's tourism brand; Panama and Mexico "
                 "are competing destinations.",
}

TRANSFORMATION = {
    "fx_sell": "Panel A: none (daily values as published). Panel B: calendar-month average, used in the "
               "bilateral real exchange rate.",
    "fx_buy": "None (used for spot checks only).",
    "itcer": "Inverted (mean ÷ value × 100) so up = stronger colón, then rebased so the latest 120-month "
             "mean = 100.",
    "cpi_cr": "Year-over-year % change calculated from the index; also an input to the bilateral real "
              "exchange rate.",
    "cpi_cr_yoy_official": "None (used to cross-check the calculated rate).",
    "cpi_us": "Input to the bilateral real exchange rate.",
    "tpm": "None (step line; markers where the rate changed).",
    "imae_total": "Year-over-year % change calculated from the trend-cycle index.",
    "imae_rd": "Year-over-year % change calculated from the trend-cycle index.",
    "imae_total_yoy_official": "None (cross-check).",
    "imae_rd_yoy_official": "None (cross-check).",
    "arrivals_total": "12-month rolling sum, shown in millions.",
    "arrivals_us": "12-month rolling sum, shown in millions.",
    "travel_credits": "Rolling 4-quarter sum; year-over-year % change of that sum.",
    "lodging": "Year-over-year % change (same month a year earlier); 3-month moving average of that change.",
    "lodging_yoy_official": "None (cross-check).",
    "wgi_pv_cri": "None.",
    "wgi_pv_pan": "None.",
    "wgi_pv_mex": "None.",
}

DATE_CONVENTIONS = """
| Frequency | Dated as |
|---|---|
| Daily | The calendar date as published by BCCR (weekends and holidays carry the published value). |
| Monthly | The **first day of the month** (BCCR's month-end dates are converted). |
| Quarterly | The **last day of the quarter**, as published by BCCR. |
| Annual | **31 December** of the year. |
"""
