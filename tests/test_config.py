"""Checks that the configuration is internally consistent."""
import math

from config.etf_lookthrough import ETF_INDUSTRY_WEIGHTS
from config.holding_limits import M7_LIMIT, RISK_LIMITS
from config.industry_targets import INDUSTRIES, INDUSTRY_TARGETS
from config.risk_profiles import RISK_BUCKETS, RISK_PROFILES
from config.ticker_mappings import M7_TICKERS, STOCK_INDUSTRY, TICKER_RISK
from config.valuation import CASH_BANDS, CHEAP_BELOW, HIGH_ABOVE


def test_risk_profiles_sum_to_one():
    for profile, weights in RISK_PROFILES.items():
        assert set(weights) == set(RISK_BUCKETS), profile
        assert math.isclose(sum(weights.values()), 1.0), profile


def test_industry_targets_sum_to_one():
    assert math.isclose(sum(INDUSTRY_TARGETS.values()), 1.0)


def test_etf_lookthrough_weights_valid():
    for etf, weights in ETF_INDUSTRY_WEIGHTS.items():
        assert math.isclose(sum(weights.values()), 1.0), etf
        assert set(weights) <= set(INDUSTRIES), etf


def test_m7_are_low_risk():
    for t in M7_TICKERS:
        assert TICKER_RISK[t] == "Low", t


def test_ticker_risk_values_valid():
    assert set(TICKER_RISK.values()) <= set(RISK_BUCKETS)


def test_stock_industries_valid():
    assert set(STOCK_INDUSTRY.values()) <= set(INDUSTRIES)


def test_limits():
    assert M7_LIMIT["max"] == 0.10
    assert RISK_LIMITS["Low"] == {"max": 0.05, "inclusive": False}
    assert set(RISK_LIMITS) == set(RISK_BUCKETS)


def test_valuation_bands():
    assert CHEAP_BELOW < 0 < HIGH_ABOVE
    assert set(CASH_BANDS) == {"Cheap", "Fair", "High"}
