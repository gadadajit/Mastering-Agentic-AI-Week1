"""Tests for validation, analysis and recommendations (PRD sections 5 and 8)."""
from pathlib import Path

import pandas as pd
import pytest

from core.analytics import analyse
from core.validator import has_errors, validate

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data" / "sample_portfolio.csv"
NO_VAL = {"pe_current": None, "pe_5y_avg": None, "as_of": None, "source": "test"}
HIGH_VAL = {"pe_current": 35.0, "pe_5y_avg": 28.0, "as_of": None, "source": "test"}
FAIR_VAL = {"pe_current": 29.0, "pe_5y_avg": 28.0, "as_of": None, "source": "test"}


def df(rows):
    cols = ["ticker", "asset_name", "asset_type", "quantity", "avg_cost", "current_price", "market_value", "risk_class"]
    return pd.DataFrame(rows, columns=cols, dtype=str)


def run(rows, desired=100_000, profile="Moderate", cash=0, val=NO_VAL):
    h, issues = validate(df(rows))
    assert not has_errors(issues), issues
    return analyse(h, desired, profile, cash, val)


# ---------- validation (acceptance criteria 1-2)
def test_sample_file_is_valid():
    h, issues = validate(pd.read_csv(SAMPLE, dtype=str))
    assert not has_errors(issues)
    assert len(h) == 7


@pytest.mark.parametrize("rows, column", [
    ([["AAPL", "", "Stock", "1", "10", "20", "", ""], ["aapl", "", "Stock", "1", "10", "20", "", ""]], "ticker"),
    ([["XYZ", "", "Bond", "1", "10", "20", "", "Low"]], "asset_type"),
    ([["XYZ", "", "Stock", "1", "", "20", "", "Low"]], "avg_cost"),
    ([["XYZ", "", "Stock", "-3", "10", "20", "", "Low"]], "quantity"),
    ([["XYZ", "", "Stock", "1", "10", "", "", "Low"]], "current_price"),
    ([["XYZ", "", "Stock", "1", "10", "20", "", ""]], "risk_class"),
    ([["XYZ", "", "Stock", "1", "10", "20", "", "Extreme"]], "risk_class"),
])
def test_invalid_rows_are_blocked(rows, column):
    h, issues = validate(df(rows))
    assert has_errors(issues)
    assert any(i["column"] == column and i["severity"] == "Error" for i in issues)
    assert all(i["row"] is not None for i in issues if i["severity"] == "Error")  # issues point to a CSV line


def test_missing_columns():
    h, issues = validate(pd.DataFrame({"ticker": ["AAPL"], "quantity": ["1"]}))
    assert h is None and has_errors(issues)


def test_camelcase_and_alias_headers_with_industry_column():
    raw = pd.DataFrame(
        [["JPM", "JPMorgan", "Stock", "60", "200", "290", "17400", "Low", "Financial"],
         ["AVGO", "Broadcom", "Stock", "20", "170", "340", "6800", "Moderate", "semiconductor"],
         ["XYZ", "Unknown", "Stock", "1", "10", "10", "", "High", "Energy"]],
        columns=["Ticker", "AssetName", "AssetType", "Quantity", "AverageCost", "CurrentPrice",
                 "MarketValue", "RiskClassification", "Industry"], dtype=str)
    h, issues = validate(raw)
    assert not has_errors(issues), issues
    h = h.set_index("ticker")
    assert h.loc["JPM", "risk"] == "Low" and h.loc["JPM", "industry_weights"] == {"Financial": 1.0}
    assert h.loc["AVGO", "industry_weights"] == {"Semiconductor": 1.0}
    assert h.loc["XYZ", "industry_weights"] == {"Other": 1.0}
    assert any(i["column"] == "industry" and i["severity"] == "Warning" for i in issues)


def test_value_mismatch_is_warning_and_market_value_wins():
    h, issues = validate(df([["AAPL", "", "Stock", "10", "100", "200", "2500", ""]]))
    assert not has_errors(issues)
    assert any(i["severity"] == "Warning" for i in issues)
    assert h.loc[0, "market_value"] == 2500


# ---------- rules (acceptance criterion 4)
def test_low_risk_limit_is_strict_and_m7_gets_10pct():
    r = run([["JNJ", "", "Stock", "1", "100", "5000", "", "Low"],      # exactly 5%  -> breach (strict)
             ["MSFT", "", "Stock", "1", "100", "8000", "", ""],        # 8% M7       -> ok
             ["SOXX", "", "ETF", "1", "100", "2500", "", ""],          # 2.5% Mod    -> ok (inclusive)
             ["IGV", "", "ETF", "1", "100", "1600", "", ""]])          # 1.6% High   -> breach
    b = r["holdings"].set_index("ticker")["breach"]
    assert b["JNJ"] and not b["MSFT"] and not b["SOXX"] and b["IGV"]


def test_cash_ratio_uses_invested_amount():
    r = run([["AAPL", "", "Stock", "10", "100", "300", "", ""]], cash=200)
    assert r["summary"]["invested"] == 1000
    assert r["summary"]["cash_ratio"] == pytest.approx(0.20)


def test_etf_lookthrough_does_not_double_count():  # acceptance criterion 5
    h, _ = validate(pd.read_csv(SAMPLE, dtype=str))
    r = analyse(h, 100_000, "Moderate", 5_000, NO_VAL)
    assert r["industry"]["actual_value"].sum() == pytest.approx(h["market_value"].sum())


def test_reduce_only_when_valuation_high():
    rows = [["JNJ", "", "Stock", "1", "100", "7000", "", "Low"]]  # 7% > 5% limit
    fair = run(rows, val=FAIR_VAL)["recommendations"].set_index("ticker")
    high = run(rows, val=HIGH_VAL)["recommendations"].set_index("ticker")
    none = run(rows, val=NO_VAL)["recommendations"].set_index("ticker")
    assert fair.loc["JNJ", "action"] == "No additional buying"
    assert none.loc["JNJ", "action"] == "No additional buying"
    assert high.loc["JNJ", "action"] == "Reduce"
    assert high.loc["JNJ", "indicative_amount"] == pytest.approx(2000)


def test_buys_respect_cash_reserve_and_limits():
    h, _ = validate(pd.read_csv(SAMPLE, dtype=str))
    r = analyse(h, 100_000, "Moderate", 20_000, NO_VAL)
    recs, hold = r["recommendations"], r["holdings"].set_index("ticker")
    buys = recs[recs["action"] == "Buy"]
    assert buys["indicative_amount"].sum() <= r["cash"]["deployable"] + 0.01
    for _, b in buys.iterrows():
        if b["ticker"] in hold.index:
            assert b["indicative_amount"] <= hold.loc[b["ticker"], "headroom"] + 0.01
    # The cash reserve is still met after buying
    spent = buys["indicative_amount"].sum()
    assert (20_000 - spent) / (r["summary"]["invested"] + spent) >= r["cash"]["reserve_pct"] - 1e-9


def test_industry_priority_orders_buys():
    # Same Low bucket and the same headroom. Healthcare is underweight, Consumer is overweight.
    r = run([["AAPL", "", "Stock", "1", "100", "3000", "", ""],     # Consumer
             ["TSLA", "", "Stock", "1", "100", "3000", "", ""],     # Consumer
             ["ZZZ", "", "Stock", "1", "100", "1000", "", "Low"]],  # Other (unmapped)
            cash=100_000)
    recs = r["recommendations"].set_index("ticker")
    assert recs.loc[["AAPL", "TSLA", "ZZZ"], "buy_priority"].notna().all()
    assert recs.loc["ZZZ", "buy_priority"] < recs.loc["AAPL", "buy_priority"]


def test_every_recommendation_has_reason_and_rule():  # acceptance criterion 6
    h, _ = validate(pd.read_csv(SAMPLE, dtype=str))
    recs = analyse(h, 100_000, "High", 10_000, HIGH_VAL)["recommendations"]
    assert recs["reason"].str.len().gt(0).all() and recs["rules"].str.len().gt(0).all()
    assert set(recs["action"]) <= {"Buy", "Hold", "Reduce", "No additional buying"}
