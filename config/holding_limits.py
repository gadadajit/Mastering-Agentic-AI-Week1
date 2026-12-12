"""Maximum weight of a single holding, as a fraction of DESIRED portfolio size.

Confirmed rules:
- M7 stocks: up to 10% each. For M7 stocks this REPLACES the Low-risk limit.
- Other Low-risk holdings: strictly under 5% each (5.0% itself is a breach).
- Moderate-risk holdings: up to 2.5% each (2.5% is allowed).
- High-risk holdings: up to 1.5% each (1.5% is allowed).
- There is no minimum M7 allocation.
"""

# "inclusive": True  -> weight == limit is allowed
# "inclusive": False -> weight must be strictly below the limit
M7_LIMIT = {"max": 0.10, "inclusive": True}

RISK_LIMITS = {
    "Low":      {"max": 0.05,  "inclusive": False},
    "Moderate": {"max": 0.025, "inclusive": True},
    "High":     {"max": 0.015, "inclusive": True},
}
