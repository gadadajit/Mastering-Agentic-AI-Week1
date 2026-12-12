"""Ticker reference data: M7 membership, risk level and industry of each stock.

PLACEHOLDERS: only the M7 stocks and the PRD's example ETFs are filled in.
Review the industry choices below and add your own tickers.

Risk level used for a holding:
  1. the ticker's entry in TICKER_RISK, if there is one;
  2. otherwise the CSV's risk_class column;
  3. otherwise the row fails validation.
"""

# M7 stocks: Low risk, up to 10% each. GOOG and GOOGL both count as Alphabet.
M7_TICKERS = {"AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "META", "NVDA", "TSLA"}

TICKER_RISK = {
    # M7 (always Low)
    "AAPL": "Low", "MSFT": "Low", "GOOGL": "Low", "GOOG": "Low",
    "AMZN": "Low", "META": "Low", "NVDA": "Low", "TSLA": "Low",
    # ETF examples from the PRD
    "SOXX": "Moderate",
    "IAUM": "Low",
    "IGV":  "High",
}

# Industry for individual stocks. ETFs are mapped in etf_lookthrough.py instead.
# PLACEHOLDER: industries chosen from the five priority industries. Please review.
STOCK_INDUSTRY = {
    "NVDA": "Semiconductor",
    "MSFT": "Software",
    "GOOGL": "Software",
    "GOOG": "Software",
    "META": "Software",
    "AAPL": "Consumer",
    "AMZN": "Consumer",
    "TSLA": "Consumer",
}
