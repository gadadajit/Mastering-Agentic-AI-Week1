"""How each ETF's value is split across industries.

Each ETF's industry weights must add up to 1.0. Look-through only splits an
ETF's own market value across industries, so the portfolio total is never
counted twice.

PLACEHOLDERS: simple single-industry splits. Replace them with real
weights when you have them.
"""

ETF_INDUSTRY_WEIGHTS = {
    "SOXX": {"Semiconductor": 1.0},
    "IGV":  {"Software": 1.0},
    "IAUM": {"Other": 1.0},   # gold, which is not one of the five industries
}
