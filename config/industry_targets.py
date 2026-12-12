"""Industry priority weights (editable defaults, not hard caps).

These weights show industry exposure and rank buy candidates.
They do NOT size buy amounts; buy amounts come from the risk-bucket gap.
Holdings outside the five priority industries (e.g. gold ETF IAUM) go in OTHER,
which has no target.
"""

OTHER = "Other"

INDUSTRY_TARGETS = {
    "Semiconductor": 0.35,
    "Healthcare":    0.20,
    "Software":      0.20,
    "Financial":     0.15,
    "Consumer":      0.10,
}

INDUSTRIES = tuple(INDUSTRY_TARGETS) + (OTHER,)
