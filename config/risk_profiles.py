"""Target risk-bucket allocation for each risk profile.

Targets are fractions of the user's DESIRED portfolio size (PRD section 5).
Each profile's three weights must add up to 1.0.
"""

RISK_BUCKETS = ("Low", "Moderate", "High")

RISK_PROFILES = {
    "Low":      {"Low": 0.70, "Moderate": 0.20, "High": 0.10},
    "Moderate": {"Low": 0.60, "Moderate": 0.25, "High": 0.15},
    "High":     {"Low": 0.50, "Moderate": 0.30, "High": 0.20},
}
