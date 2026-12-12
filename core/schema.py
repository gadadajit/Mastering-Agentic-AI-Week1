"""Portfolio CSV schema: one row per security, with all accounts combined into that row.

Market value comes from market_value when it is filled in, otherwise from
quantity x current_price. If both are given and differ by more than 1%,
the row is flagged.

Headers are flexible: CamelCase ("AverageCost"), spaces ("Average Cost") and the
aliases below are all mapped onto the standard column names.
"""

REQUIRED_COLUMNS = ["ticker", "asset_type", "quantity", "avg_cost"]
# At least one of these two must be filled in for each row:
VALUE_COLUMNS = ["current_price", "market_value"]
OPTIONAL_COLUMNS = ["asset_name", "risk_class", "industry"]

ALL_COLUMNS = ["ticker", "asset_name", "asset_type", "quantity", "avg_cost",
               "current_price", "market_value", "risk_class", "industry"]

# Other header names (after normalising) that are accepted for each standard column
COLUMN_ALIASES = {
    "symbol": "ticker",
    "name": "asset_name", "security_name": "asset_name", "description": "asset_name",
    "type": "asset_type", "security_type": "asset_type",
    "qty": "quantity", "shares": "quantity",
    "average_cost": "avg_cost", "avg_price": "avg_cost", "average_price": "avg_cost", "cost_basis_per_share": "avg_cost",
    "price": "current_price", "last_price": "current_price",
    "value": "market_value", "current_value": "market_value",
    "risk": "risk_class", "risk_classification": "risk_class", "risk_level": "risk_class", "risk_bucket": "risk_class",
    "sector": "industry",
}

ASSET_TYPES = {"Stock", "ETF"}
RISK_CLASSES = {"Low", "Moderate", "High"}

VALUE_MISMATCH_TOLERANCE = 0.01  # 1%
