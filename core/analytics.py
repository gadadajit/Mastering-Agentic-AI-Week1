"""Portfolio exposure calculations and rule checks. No UI code here.

Percentage bases (confirmed):
- Risk-bucket targets and holding limits are % of DESIRED portfolio size.
- Cash ratio = available cash / INVESTED amount (sum of quantity x average cost).
- Industry weights are % of current equity market value, using ETF look-through.
"""
from __future__ import annotations

import math

import pandas as pd

from config.holding_limits import M7_LIMIT, RISK_LIMITS
from config.industry_targets import INDUSTRIES, INDUSTRY_TARGETS, OTHER
from config.risk_profiles import RISK_BUCKETS, RISK_PROFILES
from config.valuation import CASH_BANDS, CHEAP_BELOW, HIGH_ABOVE

ON_TARGET_TOLERANCE = 0.01   # within 1 percentage point counts as "On target"
STRICT_LIMIT_EPSILON = 0.01  # $ kept under a strict (<) limit


# ---------------------------------------------------------------- valuation
def assess_valuation(inputs: dict) -> dict:
    pe, avg = inputs.get("pe_current"), inputs.get("pe_5y_avg")
    if not pe or not avg:
        return {"status": "Not configured", "band": "Fair", "premium": None, **inputs,
                "note": "Nasdaq-100 P/E is not set in config/valuation.py. The Fair cash band "
                        "is used and Reduce is never suggested."}
    premium = pe / avg - 1
    status = "Cheap" if premium < CHEAP_BELOW else "High" if premium > HIGH_ABOVE else "Fair"
    return {"status": status, "band": status, "premium": premium, **inputs,
            "note": f"Current P/E {pe:.1f} vs 5-year average {avg:.1f} ({premium:+.1%})."}


# ---------------------------------------------------------------- cash
def assess_cash(cash: float, invested: float, band_name: str) -> dict:
    band = CASH_BANDS[band_name]
    ratio = cash / invested if invested > 0 else None
    reserve_pct = band["min"]
    if ratio is None:
        status = "n/a"
    elif band_name == "Cheap":
        status = "Within band" if ratio < band["max"] else "Above band - cash can be deployed"
    elif band_name == "Fair":
        status = ("Below band - build cash" if ratio < band["min"] else
                  "Above band - cash can be deployed" if ratio > band["max"] else "Within band")
    else:  # High: target 20% (maximum)
        status = ("Below target - build cash" if ratio < band["min"] - 1e-9 else
                  "Above maximum - cash can be deployed" if ratio > band["max"] + 1e-9 else "On target")
    # Cash that can be spent while keeping the reserve after the purchase:
    # cash - x >= r * (invested + x)  =>  x <= (cash - r * invested) / (1 + r)
    deployable = max(0.0, (cash - reserve_pct * invested) / (1 + reserve_pct))
    deployable = math.floor(deployable * 100) / 100  # round down to the cent so the reserve is never broken
    return {"cash": cash, "invested": invested, "ratio": ratio, "band": band_name,
            "band_label": band["label"], "status": status,
            "reserve_pct": reserve_pct, "deployable": deployable}


# ---------------------------------------------------------------- holdings
def holding_limit(row) -> tuple[float, bool, str]:
    """(max fraction, inclusive, rule label). M7 stocks get the M7 limit instead of the Low limit."""
    if row["is_m7"]:
        return M7_LIMIT["max"], M7_LIMIT["inclusive"], "M7 limit <= 10%"
    lim = RISK_LIMITS[row["risk"]]
    sym = "<=" if lim["inclusive"] else "<"
    return lim["max"], lim["inclusive"], f"{row['risk']}-risk limit {sym} {lim['max']:.1%}"


def holdings_table(h: pd.DataFrame, desired: float) -> pd.DataFrame:
    t = h.copy()
    lims = t.apply(holding_limit, axis=1, result_type="expand")
    t["limit_pct"], t["limit_inclusive"], t["limit_rule"] = lims[0], lims[1], lims[2]
    t["weight_pct"] = t["market_value"] / desired
    t["breach"] = t.apply(lambda r: r["weight_pct"] > r["limit_pct"] if r["limit_inclusive"]
                          else r["weight_pct"] >= r["limit_pct"], axis=1)
    cap_value = t["limit_pct"] * desired - (~t["limit_inclusive"]) * STRICT_LIMIT_EPSILON
    t["headroom"] = (cap_value - t["market_value"]).clip(lower=0)
    t["excess"] = (t["market_value"] - t["limit_pct"] * desired).clip(lower=0)
    t["industries"] = t["industry_weights"].apply(
        lambda w: ", ".join(f"{k} {v:.0%}" if v < 1 else k for k, v in w.items()))
    return t


# ---------------------------------------------------------------- exposures
def risk_exposure(h: pd.DataFrame, desired: float, profile: str) -> pd.DataFrame:
    targets = RISK_PROFILES[profile]
    actual = h.groupby("risk")["market_value"].sum()
    rows = []
    for b in RISK_BUCKETS:
        a = float(actual.get(b, 0.0))
        tgt = targets[b] * desired
        gap = tgt - a
        diff_pct = a / desired - targets[b]
        status = ("On target" if abs(diff_pct) <= ON_TARGET_TOLERANCE else
                  "Under target" if diff_pct < 0 else "Over target")
        rows.append({"bucket": b, "target_pct": targets[b], "actual_pct": a / desired,
                     "target_value": tgt, "actual_value": a, "gap_value": gap, "status": status})
    return pd.DataFrame(rows)


def industry_exposure(h: pd.DataFrame) -> pd.DataFrame:
    """Split each holding's market value across industries (look-through).
    The total always equals the portfolio market value, so nothing is counted twice."""
    alloc = {i: 0.0 for i in INDUSTRIES}
    for _, r in h.iterrows():
        for ind, w in r["industry_weights"].items():
            alloc[ind if ind in alloc else OTHER] += r["market_value"] * w
    total = sum(alloc.values())
    rows = []
    for ind in INDUSTRIES:
        tgt = INDUSTRY_TARGETS.get(ind)
        act = alloc[ind] / total if total else 0.0
        diff = None if tgt is None else act - tgt
        status = ("No target" if tgt is None else
                  "On target" if abs(diff) <= ON_TARGET_TOLERANCE else
                  "Underweight" if diff < 0 else "Overweight")
        rows.append({"industry": ind, "target_pct": tgt, "actual_pct": act,
                     "actual_value": alloc[ind], "diff_pct": diff, "status": status})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- orchestration
def analyse(h: pd.DataFrame, desired: float, profile: str, cash: float, valuation_inputs: dict) -> dict:
    from core.recommender import recommend  # imported here to avoid a circular import

    valuation = assess_valuation(valuation_inputs)
    market_value = float(h["market_value"].sum())
    invested = float(h["invested"].sum())
    cash_info = assess_cash(cash, invested, valuation["band"])
    holdings = holdings_table(h, desired)
    risk = risk_exposure(h, desired, profile)
    industry = industry_exposure(h)
    recs = recommend(holdings, risk, industry, cash_info, valuation, desired)

    summary = {
        "desired_size": desired, "risk_profile": profile, "available_cash": cash,
        "market_value": market_value, "invested": invested,
        "unrealised_pl": market_value - invested,
        "cash_ratio": cash_info["ratio"], "cash_status": cash_info["status"],
        "deployable_cash": cash_info["deployable"],
        "valuation_status": valuation["status"],
        "size_gap": desired - market_value,
    }
    return {"summary": summary, "valuation": valuation, "cash": cash_info,
            "holdings": holdings, "risk": risk, "industry": industry,
            "recommendations": recs, "rule_checks": rule_checks(holdings, risk, industry, cash_info, valuation)}


def rule_checks(holdings, risk, industry, cash_info, valuation) -> pd.DataFrame:
    rows = []
    for _, r in risk.iterrows():
        rows.append({"area": "Risk allocation", "rule": f"{r['bucket']} bucket target {r['target_pct']:.0%}",
                     "result": "Pass" if r["status"] == "On target" else "Gap",
                     "detail": f"Actual {r['actual_pct']:.1%} of desired size ({r['status'].lower()}, "
                               f"gap ${r['gap_value']:,.0f})"})
    breaches = holdings[holdings["breach"]]
    if breaches.empty:
        rows.append({"area": "Holding limits", "rule": "Every holding within its limit",
                     "result": "Pass", "detail": f"{len(holdings)} holdings checked"})
    for _, r in breaches.iterrows():
        rows.append({"area": "Holding limits", "rule": f"{r['ticker']}: {r['limit_rule']}",
                     "result": "Breach",
                     "detail": f"Weight {r['weight_pct']:.2%} of desired size; ${r['excess']:,.0f} over the limit"})
    ratio = cash_info["ratio"]
    rows.append({"area": "Cash", "rule": f"{cash_info['band']} band: {cash_info['band_label']}",
                 "result": "Pass" if cash_info["status"] in ("Within band", "On target") else "Gap",
                 "detail": (f"Cash ratio {ratio:.1%} of invested amount - {cash_info['status']}"
                            if ratio is not None else "Invested amount is 0")})
    rows.append({"area": "Market valuation", "rule": "Nasdaq-100 P/E vs 5-year average",
                 "result": "Info", "detail": f"{valuation['status']}. {valuation['note']}"})
    for _, r in industry.iterrows():
        if r["target_pct"] is None or pd.isna(r["target_pct"]):
            detail = f"Actual {r['actual_pct']:.1%} (no target)"
        else:
            detail = f"Actual {r['actual_pct']:.1%} vs target {r['target_pct']:.0%} ({r['status'].lower()})"
        rows.append({"area": "Industry (no hard limit)", "rule": r["industry"],
                     "result": "Info", "detail": detail})
    return pd.DataFrame(rows)
