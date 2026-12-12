"""Check the uploaded portfolio CSV and turn it into a clean holdings table.

Any issue with severity "Error" blocks the analysis. "Warning" issues are shown
to the user but don't stop the analysis.
Error messages never include whole rows of portfolio data.
"""
from __future__ import annotations

import re

import pandas as pd

from config.etf_lookthrough import ETF_INDUSTRY_WEIGHTS
from config.industry_targets import INDUSTRIES, OTHER
from config.ticker_mappings import M7_TICKERS, STOCK_INDUSTRY, TICKER_RISK
from core.schema import (ALL_COLUMNS, ASSET_TYPES, COLUMN_ALIASES, REQUIRED_COLUMNS,
                         RISK_CLASSES, VALUE_COLUMNS, VALUE_MISMATCH_TOLERANCE)

_INDUSTRY_LOOKUP = {i.lower(): i for i in INDUSTRIES}

ERROR, WARNING = "Error", "Warning"


def _issue(row, ticker, column, severity, message):
    # row is the line number in the CSV file (line 1 is the header).
    return {"row": row, "ticker": ticker, "column": column,
            "severity": severity, "message": message}


def _to_number(value):
    """Turn '$1,234.50' or ' 12 ' into a float. Blank -> None. Not a number -> NaN."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().replace("$", "").replace(",", "")
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return float("nan")


def _normalise_header(name) -> str:
    """'AverageCost' / 'Average Cost' / 'average-cost' -> 'average_cost', then apply aliases."""
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(name).strip())
    s = re.sub(r"[\s\-\.]+", "_", s).lower().strip("_")
    return COLUMN_ALIASES.get(s, s)


def _normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [_normalise_header(c) for c in df.columns]
    return df


def validate(raw: pd.DataFrame):
    """Return (holdings_df or None, issues list)."""
    issues: list[dict] = []
    df = _normalise_columns(raw)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if not any(c in df.columns for c in VALUE_COLUMNS):
        missing.append(" or ".join(VALUE_COLUMNS))
    if missing:
        issues.append(_issue(None, None, ", ".join(missing), ERROR,
                             "Required column(s) missing: " + ", ".join(missing)
                             + ". Download the template to see the expected headers."))
        return None, issues
    if df.empty:
        issues.append(_issue(None, None, None, ERROR, "The file has no holdings rows."))
        return None, issues

    for col in ALL_COLUMNS:
        if col not in df.columns:
            df[col] = None

    unknown = [c for c in df.columns if c not in ALL_COLUMNS]
    if unknown:
        issues.append(_issue(None, None, ", ".join(unknown), WARNING,
                             "Ignored unrecognised column(s): " + ", ".join(unknown)))

    records = []
    seen: dict[str, int] = {}
    for idx, r in df.iterrows():
        line = idx + 2  # header is line 1
        ticker = str(r["ticker"]).strip().upper() if pd.notna(r["ticker"]) else ""
        row_ok = True

        def err(col, msg):
            nonlocal row_ok
            row_ok = False
            issues.append(_issue(line, ticker or None, col, ERROR, msg))

        def warn(col, msg):
            issues.append(_issue(line, ticker or None, col, WARNING, msg))

        if not ticker:
            err("ticker", "Ticker is blank.")
        elif ticker in seen:
            err("ticker", f"Duplicate ticker (also on row {seen[ticker]}). "
                          "Combine all accounts into one row per security.")
        else:
            seen[ticker] = line

        at_raw = str(r["asset_type"]).strip() if pd.notna(r["asset_type"]) else ""
        asset_type = {"stock": "Stock", "etf": "ETF"}.get(at_raw.lower())
        if asset_type not in ASSET_TYPES:
            err("asset_type", f"Asset type '{at_raw or 'blank'}' is not supported. Use Stock or ETF.")

        qty = _to_number(r["quantity"])
        if qty is None or pd.isna(qty) or qty <= 0:
            err("quantity", "Quantity must be a number greater than 0.")

        avg_cost = _to_number(r["avg_cost"])
        if avg_cost is None or pd.isna(avg_cost) or avg_cost <= 0:
            err("avg_cost", "Average cost must be a number greater than 0 "
                            "(it is needed to work out the invested amount and cash ratio).")

        price = _to_number(r["current_price"])
        mv_in = _to_number(r["market_value"])
        for col, v in (("current_price", price), ("market_value", mv_in)):
            if v is not None and (pd.isna(v) or v <= 0):
                err(col, f"{col} must be a number greater than 0 if you fill it in.")
        price = price if price and not pd.isna(price) and price > 0 else None
        mv_in = mv_in if mv_in and not pd.isna(mv_in) and mv_in > 0 else None

        market_value = None
        value_source = None
        if mv_in is not None:
            market_value, value_source = mv_in, "market_value (CSV)"
            if price is not None and qty and not pd.isna(qty) and qty > 0:
                calc = qty * price
                if abs(calc - mv_in) / mv_in > VALUE_MISMATCH_TOLERANCE:
                    warn("market_value", "market_value differs from quantity x current_price "
                                         "by more than 1%. market_value is being used.")
        elif price is not None and qty and not pd.isna(qty) and qty > 0:
            market_value, value_source = qty * price, "quantity x current_price"
        elif row_ok:
            err("current_price", "Provide current_price or market_value.")

        csv_risk_raw = str(r["risk_class"]).strip() if pd.notna(r["risk_class"]) else ""
        csv_risk = csv_risk_raw.capitalize() if csv_risk_raw else None
        if csv_risk and csv_risk not in RISK_CLASSES:
            err("risk_class", f"Risk class '{csv_risk_raw}' is not valid. Use Low, Moderate or High.")
            csv_risk = None
        if ticker in TICKER_RISK:
            risk, risk_source = TICKER_RISK[ticker], "Configured mapping"
            if csv_risk and csv_risk != risk:
                warn("risk_class", f"CSV says {csv_risk}, but the configured mapping says "
                                   f"{risk}. The configured mapping is being used.")
        elif csv_risk:
            risk, risk_source = csv_risk, "CSV risk_class"
        else:
            risk, risk_source = None, None
            if ticker and not csv_risk_raw:  # an invalid value has already been reported above
                err("risk_class", "No risk level found. Add a risk_class column (Low/Moderate/High) "
                                  "to the CSV or map this ticker in config/ticker_mappings.py.")

        # Industry: configured mapping first, then the CSV's industry column, otherwise "Other".
        csv_ind_raw = str(r["industry"]).strip() if pd.notna(r["industry"]) else ""
        csv_ind = _INDUSTRY_LOOKUP.get(csv_ind_raw.lower()) if csv_ind_raw else None
        if csv_ind_raw and csv_ind is None:
            warn("industry", f"Industry '{csv_ind_raw}' is not one of {', '.join(INDUSTRIES)}. "
                             "It is counted as 'Other'.")
            csv_ind = OTHER
        configured = (ETF_INDUSTRY_WEIGHTS.get(ticker) if asset_type == "ETF"
                      else ({STOCK_INDUSTRY[ticker]: 1.0} if ticker in STOCK_INDUSTRY else None))
        if configured is not None:
            weights = configured
            if csv_ind and len(configured) == 1 and csv_ind not in configured:
                warn("industry", f"CSV says {csv_ind}, but the configured mapping says "
                                 f"{next(iter(configured))}. The configured mapping is being used.")
        elif csv_ind:
            weights = {csv_ind: 1.0}
        else:
            weights = {OTHER: 1.0}
            if ticker and asset_type in ASSET_TYPES:
                where = "config/etf_lookthrough.py" if asset_type == "ETF" else "config/ticker_mappings.py"
                warn("industry", f"No industry found. It is counted as 'Other'. Add an industry column "
                                 f"to the CSV or map this ticker in {where}.")

        if row_ok:
            name = r["asset_name"]
            records.append({
                "ticker": ticker,
                "asset_name": "" if pd.isna(name) else str(name).strip(),
                "asset_type": asset_type,
                "quantity": qty,
                "avg_cost": avg_cost,
                "current_price": price,
                "market_value": round(market_value, 2),
                "value_source": value_source,
                "invested": round(qty * avg_cost, 2),
                "risk": risk,
                "risk_source": risk_source,
                "is_m7": ticker in M7_TICKERS,
                "industry_weights": weights,
                "industry_source": ("Configured mapping" if configured is not None
                                    else "CSV industry" if csv_ind else "Default (Other)"),
            })

    holdings = pd.DataFrame(records) if records else None
    return holdings, issues


def has_errors(issues) -> bool:
    return any(i["severity"] == ERROR for i in issues)
