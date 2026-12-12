"""Market valuation (Nasdaq-100 P/E) and the cash target for each valuation band.

Phase 1: you enter the values below by hand. They are NOT live market data.
A later phase can fetch them from the internet by replacing get_valuation_inputs()
alone. Nothing else needs to change.

If either P/E is None, valuation is "Not configured". In that case
the app never suggests Reduce and uses the Fair cash band.
"""

# ---- Enter by hand ---------------------------------------------------------
# PLACEHOLDER values, not real market data. They are set so the current P/E is
# BELOW the 5-year average (-14.3% -> "Cheap"). Replace them with real figures
# whenever you have them. Set either one to None to turn valuation off.
NASDAQ100_PE_CURRENT = 24.0
NASDAQ100_PE_5Y_AVG = 28.0
VALUATION_AS_OF = "2026-12-11"
VALUATION_SOURCE = "Manually configured (placeholder)"
# ---------------------------------------------------------------------------

# How far the current P/E is from the 5-year average: (current / avg) - 1
CHEAP_BELOW = -0.10   # more than 10% below average -> Cheap
HIGH_ABOVE = 0.10     # more than 10% above average -> High; anything in between -> Fair

# Cash ratio = available cash / invested amount (sum of quantity x average cost)
CASH_BANDS = {
    "Cheap": {"min": 0.00, "max": 0.10, "label": "Cash below 10%"},
    "Fair":  {"min": 0.10, "max": 0.15, "label": "Cash 10-15%"},
    "High":  {"min": 0.20, "max": 0.20, "label": "Cash target 20% (maximum)"},
}


def get_valuation_inputs():
    """Return the valuation inputs. Swap this function out to fetch them online later."""
    return {
        "pe_current": NASDAQ100_PE_CURRENT,
        "pe_5y_avg": NASDAQ100_PE_5Y_AVG,
        "as_of": VALUATION_AS_OF,
        "source": VALUATION_SOURCE,
    }
