# Mastering-Agentic-AI-Week1
A simple project is built through vibe coding.

## Personal Equity Portfolio Manager (Phase 1)

A Streamlit app that runs on your own computer and analyses a combined US stock and ETF portfolio from a CSV.
It does not connect to the internet, has no database and never places trades.

### Setup
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
pytest
```

### CSV format
See `sample_data/portfolio_template.csv`. Use one row per security, with all accounts combined into that row.

| Column | Required | Notes |
|---|---|---|
| ticker | yes | Each ticker can appear only once |
| asset_name | no | |
| asset_type | yes | `Stock` or `ETF` |
| quantity | yes | |
| avg_cost | yes | Used to work out the invested amount (and the cash ratio) |
| current_price / market_value | at least one | `market_value` is used if it is filled in; a difference of more than 1% from quantity × current_price is flagged |
| risk_class | no | `Low` / `Moderate` / `High`; needed if the ticker is not mapped in config. `RiskClassification` is also accepted. |
| industry | no | Semiconductor / Healthcare / Software / Financial / Consumer / Other. Used when the ticker is not mapped in config. |

Headers are flexible: `AverageCost`, `Average Cost` and `average_cost` all work (see `COLUMN_ALIASES` in `core/schema.py`).
For risk level and industry, the mappings in config take priority over the CSV. Any difference is shown as a warning.

### Configuration (`config/`)
| File | Contents |
|---|---|
| risk_profiles.py | Target split across Low/Moderate/High risk for each profile |
| holding_limits.py | Limits per holding: M7 up to 10%, other Low under 5%, Moderate up to 2.5%, High up to 1.5% |
| ticker_mappings.py | M7 list, risk level and industry of each ticker |
| etf_lookthrough.py | How each ETF splits across industries |
| industry_targets.py | Industry priority weights (defaults) |
| valuation.py | Nasdaq-100 P/E entered by hand, and the cash target for each valuation band |

All values in config are assumptions you set up yourself. They are not live market data.
