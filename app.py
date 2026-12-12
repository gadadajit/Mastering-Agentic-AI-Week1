"""Personal Equity Portfolio Manager: Streamlit app (Phase 1).

Run with:  streamlit run app.py
Tab 1 "Input": upload the CSV, enter the settings, validate and run the analysis.
Tab 2 "Analysis": dashboard, rule checks, allocation charts, recommendations, exports.
Uploaded data stays in this session's memory only. Nothing is written to disk or logged.
"""
from __future__ import annotations

import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config.risk_profiles import RISK_PROFILES
from config.valuation import get_valuation_inputs
from core.analytics import analyse, assess_valuation
from core.schema import ALL_COLUMNS
from core.validator import has_errors, validate

DISCLAIMER = ("Recommendations are based only on your uploaded CSV, the settings you entered and the "
              "rules configured in this app. They are not live market data and not financial advice.")
ACTUAL_COLOR = "#257de0"   # one series in a single colour; the target is a neutral reference mark
TARGET_COLOR = "#666666"
RESULT_ICON = {"Pass": "✅ Pass", "Gap": "⚠️ Gap", "Breach": "❌ Breach", "Info": "ℹ️ Info"}
ACTION_ICON = {"Buy": "🟢 Buy", "Hold": "⚪ Hold", "Reduce": "🔴 Reduce",
               "No additional buying": "🟡 No additional buying"}

st.set_page_config(page_title="Equity Portfolio Buddy", page_icon="📊", layout="wide")
st.title("📊 Personal Equity Portfolio Manager")
st.caption(DISCLAIMER)


# ------------------------------------------------------------------ helpers
def money(v):
    return "—" if v is None or pd.isna(v) else f"${v:,.0f}"


def pct(v, d=1):
    return "—" if v is None or pd.isna(v) else f"{v:.{d}%}"


def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def target_vs_actual_chart(labels, actual, target, title):
    """Horizontal bars for actual weights, with a neutral tick for each target."""
    fig = go.Figure()
    fig.add_bar(y=labels, x=[a * 100 for a in actual], orientation="h", name="Actual",
                marker=dict(color=ACTUAL_COLOR, cornerradius=4),
                hovertemplate="%{y}<br>Actual: %{x:.1f}%<extra></extra>")
    ty = [l for l, t in zip(labels, target) if t is not None and not pd.isna(t)]
    tx = [t * 100 for t in target if t is not None and not pd.isna(t)]
    fig.add_scatter(y=ty, x=tx, mode="markers", name="Target",
                    marker=dict(symbol="line-ns", size=22, line=dict(width=3, color=TARGET_COLOR)),
                    hovertemplate="%{y}<br>Target: %{x:.1f}%<extra></extra>")
    fig.update_layout(title=title, height=80 + 46 * len(labels), bargap=0.35,
                      margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.15),
                      xaxis=dict(ticksuffix="%", showgrid=True, gridcolor="rgba(128,128,128,0.2)", zeroline=False),
                      yaxis=dict(autorange="reversed"))
    return fig


# ------------------------------------------------------------------ tabs
tab_input, tab_analysis = st.tabs(["📥 Input", "📈 Analysis"])

with tab_input:
    left, right = st.columns([3, 2], gap="large")

    with right:
        st.subheader("Portfolio settings")
        desired = st.number_input("Desired total portfolio size (USD)", min_value=0.0,
                                  value=100_000.0, step=1_000.0, format="%.2f")
        profile = st.radio("Risk profile", list(RISK_PROFILES), index=1, horizontal=True)
        t = RISK_PROFILES[profile]
        st.caption(f"Target mix: Low {t['Low']:.0%} / Moderate {t['Moderate']:.0%} / High {t['High']:.0%}"
                   " of desired size")
        cash = st.number_input("Available cash (USD)", min_value=0.0, value=0.0, step=500.0, format="%.2f")

        val = assess_valuation(get_valuation_inputs())
        with st.container(border=True):
            st.markdown(f"**Market valuation (configured):** {val['status']}")
            st.caption(val["note"] + " Source: " + str(val.get("source"))
                       + (f", as of {val['as_of']}" if val.get("as_of") else "")
                       + ". Edit config/valuation.py to change it.")

    with left:
        st.subheader("Portfolio CSV")
        st.caption("One row per security, with all your accounts combined into that row.")
        st.download_button("Download CSV template", to_csv(pd.DataFrame(columns=ALL_COLUMNS)),
                           "portfolio_template.csv", "text/csv")
        upload = st.file_uploader("Upload consolidated portfolio CSV", type=["csv"])

        holdings, issues = None, []
        if upload is not None:
            try:
                raw = pd.read_csv(io.BytesIO(upload.getvalue()), dtype=str, skipinitialspace=True)
                holdings, issues = validate(raw)
            except Exception:
                raw = None
                issues = [{"row": None, "ticker": None, "column": None, "severity": "Error",
                           "message": "Could not read the file as a CSV. Check that it is comma-separated "
                                      "with a header row."}]

            if raw is not None:
                st.markdown(f"**Preview** ({len(raw)} rows)")
                st.dataframe(raw, width="stretch", hide_index=True)

            errors = [i for i in issues if i["severity"] == "Error"]
            warnings = [i for i in issues if i["severity"] == "Warning"]
            if errors:
                # Acceptance criterion 2: never leave an old result on screen for an invalid file.
                st.session_state.pop("result", None)
                st.error(f"{len(errors)} error(s) found. Fix them in the CSV and upload it again. "
                         "No analysis runs until they are fixed.")
            elif warnings:
                st.warning(f"Valid, with {len(warnings)} warning(s). You can run the analysis.")
            else:
                st.success(f"Valid: {len(holdings)} holdings ready.")
            if issues:
                st.dataframe(pd.DataFrame(issues).rename(columns={"row": "CSV line"}),
                             width="stretch", hide_index=True)

    st.divider()
    blocked = upload is None or has_errors(issues) or holdings is None or desired <= 0
    if desired <= 0:
        st.warning("Enter a desired portfolio size greater than 0.")
    elif holdings is not None and holdings["market_value"].sum() > desired:
        st.warning("The current market value is more than the desired portfolio size, "
                   "so holding weights will add up to more than 100%.")

    if st.button("▶ Run Analysis", type="primary", disabled=blocked):
        try:
            st.session_state["result"] = analyse(holdings, desired, profile, cash, get_valuation_inputs())
            st.session_state["validated"] = holdings
            st.session_state["run_key"] = (upload.file_id, desired, profile, cash)
            st.success("Analysis complete. Open the **📈 Analysis** tab.")
        except Exception:
            st.session_state.pop("result", None)
            st.error("The analysis could not be completed. Check the CSV values and the configuration.")

    current_key = (upload.file_id if upload is not None else None, desired, profile, cash)


with tab_analysis:
    res = st.session_state.get("result")
    if res is None:
        st.info("Upload a CSV and click **Run Analysis** on the Input tab.")
        st.stop()
    if st.session_state.get("run_key") != current_key:
        st.warning("The inputs have changed since this analysis ran. Click **Run Analysis** again to update it.")

    s, cash_info = res["summary"], res["cash"]
    st.info("ℹ️ " + DISCLAIMER + " Market values come from your CSV. Valuation and mappings come from config.")

    # ---- Dashboard
    st.subheader("Dashboard")
    c = st.columns(6)
    c[0].metric("Market value (CSV)", money(s["market_value"]),
                f"{money(s['unrealised_pl'])} unrealised", delta_color="normal")
    c[1].metric("Invested amount", money(s["invested"]), help="Sum of quantity × average cost")
    c[2].metric("Available cash", money(s["available_cash"]),
                f"{pct(s['cash_ratio'])} of invested", delta_color="off")
    c[3].metric("Desired size", money(s["desired_size"]),
                f"{money(s['size_gap'])} to reach it", delta_color="off")
    c[4].metric("Risk profile", s["risk_profile"])
    c[5].metric("Market valuation", s["valuation_status"])
    st.caption(f"Cash band: **{cash_info['band']}** ({cash_info['band_label']}) → {cash_info['status']}. "
               f"Cash that can be invested while keeping the reserve: **{money(cash_info['deployable'])}**.")

    # ---- Rule checks
    st.subheader("Rule checks")
    rc = res["rule_checks"].copy()
    rc["result"] = rc["result"].map(RESULT_ICON)
    st.dataframe(rc, width="stretch", hide_index=True,
                 column_config={"area": "Area", "rule": "Rule", "result": "Result", "detail": "Detail"})

    # ---- Allocation
    st.subheader("Allocation analysis")
    risk, ind = res["risk"], res["industry"]
    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(target_vs_actual_chart(list(risk["bucket"]), list(risk["actual_pct"]),
                                               list(risk["target_pct"]), "Risk buckets (% of desired size)"),
                        width="stretch")
        rv = risk.copy()
        for col in ("target_pct", "actual_pct"):
            rv[col] = rv[col].map(pct)
        for col in ("target_value", "actual_value", "gap_value"):
            rv[col] = rv[col].map(money)
        st.dataframe(rv.rename(columns={"bucket": "Bucket", "target_pct": "Target %", "actual_pct": "Actual %",
                                        "target_value": "Target $", "actual_value": "Actual $",
                                        "gap_value": "Gap $", "status": "Status"}),
                     width="stretch", hide_index=True)
    with g2:
        st.plotly_chart(target_vs_actual_chart(list(ind["industry"]), list(ind["actual_pct"]),
                                               list(ind["target_pct"]),
                                               "Industry look-through (% of market value)"),
                        width="stretch")
        st.caption(f"ETF value is split across industries using config/etf_lookthrough.py. "
                   f"Industry total {money(ind['actual_value'].sum())} = portfolio market value "
                   f"{money(s['market_value'])}, so nothing is counted twice.")
        iv = ind.copy()
        iv["target_pct"] = iv["target_pct"].map(lambda v: pct(v, 0))
        iv["actual_pct"] = iv["actual_pct"].map(pct)
        iv["actual_value"] = iv["actual_value"].map(money)
        iv["diff_pct"] = iv["diff_pct"].map(lambda v: "—" if v is None or pd.isna(v) else f"{v * 100:+.1f} pp")
        st.dataframe(iv.rename(columns={"industry": "Industry", "target_pct": "Target %", "actual_pct": "Actual %",
                                        "actual_value": "Actual $", "diff_pct": "Difference", "status": "Status"}),
                     width="stretch", hide_index=True)

    st.markdown("**Individual holdings vs limits** (weights are % of desired portfolio size)")
    h = res["holdings"]
    hv = pd.DataFrame({
        "Ticker": h["ticker"], "Type": h["asset_type"], "Risk": h["risk"], "Risk source": h["risk_source"],
        "M7": h["is_m7"].map({True: "Yes", False: ""}), "Industry": h["industries"], "Industry source": h["industry_source"],
        "Market value": h["market_value"].map(money), "Value source": h["value_source"], "Weight": h["weight_pct"].map(lambda v: pct(v, 2)),
        "Limit": h["limit_rule"], "Status": h["breach"].map({True: "❌ Breach", False: "✅ Within limit"}),
        "Room under limit": h["headroom"].map(money),
    })
    st.dataframe(hv, width="stretch", hide_index=True)

    # ---- Recommendations
    st.subheader("Recommendations (suggestions only)")
    recs = res["recommendations"]
    rv = recs.copy()
    rv["action"] = rv["action"].map(ACTION_ICON)
    rv["indicative_amount"] = rv["indicative_amount"].map(lambda v: money(v) if v else "—")
    rv["weight_pct"] = rv["weight_pct"].map(lambda v: pct(v, 2))
    st.dataframe(rv[["ticker", "action", "indicative_amount", "reason", "rules", "risk", "weight_pct", "limit"]]
                 .rename(columns={"ticker": "Ticker", "action": "Action", "indicative_amount": "Indicative amount",
                                  "reason": "Reason", "rules": "Rule(s)", "risk": "Risk",
                                  "weight_pct": "Weight", "limit": "Limit"}),
                 width="stretch", hide_index=True)
    total_buy = recs.loc[recs["action"] == "Buy", "indicative_amount"].sum()
    st.caption(f"Total suggested buys: {money(total_buy)} of {money(cash_info['deployable'])} cash available to invest. "
               "Buy amounts are based on the risk-bucket gaps. Industry weights only set the buying order.")

    # ---- Export
    st.subheader("Export")
    e1, e2, e3 = st.columns(3)
    validated = st.session_state["validated"].copy()
    validated["industry_weights"] = validated["industry_weights"].astype(str)
    e1.download_button("Validated holdings (CSV)", to_csv(validated), "validated_holdings.csv", "text/csv")
    summary_df = pd.concat([
        pd.DataFrame([{"area": "Summary", "rule": k, "result": "", "detail": v} for k, v in s.items()]),
        res["rule_checks"]], ignore_index=True)
    e2.download_button("Analysis summary (CSV)", to_csv(summary_df), "analysis_summary.csv", "text/csv")
    e3.download_button("Recommendations (CSV)", to_csv(recs), "recommendations.csv", "text/csv")
