"""Suggested actions: Buy / Hold / Reduce / No additional buying.

Rules (PRD section 5 plus the decisions you confirmed):
- Reduce only when a holding is over its limit AND market valuation is High.
  If it's over its limit but valuation isn't High -> No additional buying.
- The buy amount comes from the RISK-BUCKET gap. Each under-target bucket's gap is
  split across that bucket's holdings in proportion to their headroom under their limits.
- Total buys never use more than the deployable cash (the cash reserve for the
  valuation band is kept).
- Industry weights only set the order in which cash is allocated
  (holdings in the most underweight industries go first). They never set the amount.
"""
from __future__ import annotations

import math

import pandas as pd

MIN_AMOUNT = 1.0  # $; smaller suggestions are treated as zero


def _industry_score(weights: dict, industry: pd.DataFrame) -> float:
    """Higher = the holding sits in more underweight industries. 'Other' (no target) scores 0."""
    gaps = industry.set_index("industry")["diff_pct"].to_dict()
    total = 0.0
    for ind, w in weights.items():
        d = gaps.get(ind)
        if d is not None and not pd.isna(d):
            total += w * -d
    return total


def recommend(holdings, risk, industry, cash_info, valuation, desired) -> pd.DataFrame:
    val_status = valuation["status"]
    bucket = risk.set_index("bucket")
    recs: dict[str, dict] = {}

    def add(row, action, amount, reason, rules, priority=None):
        recs[row["ticker"]] = {
            "ticker": row["ticker"], "action": action,
            "indicative_amount": math.floor(amount * 100) / 100,  # round down: never more than the cash or limit allows
            "reason": reason, "rules": "; ".join(rules), "risk": row["risk"],
            "weight_pct": row["weight_pct"], "limit": row["limit_rule"],
            "industries": row["industries"], "buy_priority": priority,
        }

    # 1. Holdings over their limit
    for _, r in holdings[holdings["breach"]].iterrows():
        if val_status == "High":
            add(r, "Reduce", r["excess"],
                f"Weight {r['weight_pct']:.2%} is over the {r['limit_rule']} and market valuation is High. "
                f"Reducing ${r['excess']:,.0f} brings it back to the limit.",
                ["Holding limit", "Valuation = High"])
        else:
            add(r, "No additional buying", 0.0,
                f"Weight {r['weight_pct']:.2%} is over the {r['limit_rule']}. Reduce is only suggested "
                f"when valuation is High (currently {val_status}).",
                ["Holding limit", f"Valuation = {val_status}"])

    # 2. Buy amounts from the risk-bucket gaps
    ok = holdings[~holdings["breach"]].copy()
    ok["score"] = ok["industry_weights"].apply(lambda w: _industry_score(w, industry))
    proposals = []
    for b, brow in bucket.iterrows():
        gap = brow["gap_value"]
        if gap <= MIN_AMOUNT:
            continue
        cands = ok[(ok["risk"] == b) & (ok["headroom"] > MIN_AMOUNT)]
        total_head = cands["headroom"].sum()
        if total_head <= 0:
            continue
        share = min(1.0, gap / total_head)
        for _, r in cands.iterrows():
            proposals.append((r, r["headroom"] * share))

    proposals.sort(key=lambda p: (-p[0]["score"], p[0]["ticker"]))
    remaining = cash_info["deployable"]
    bought_by_bucket = {b: 0.0 for b in bucket.index}
    for rank, (r, proposed) in enumerate(proposals, start=1):
        amt = min(proposed, remaining)
        gap = bucket.loc[r["risk"], "gap_value"]
        if amt >= MIN_AMOUNT:
            remaining -= amt
            bought_by_bucket[r["risk"]] += amt
            capped = " (limited by available cash)" if amt < proposed - MIN_AMOUNT else ""
            add(r, "Buy", amt,
                f"The {r['risk']} bucket is ${gap:,.0f} under target. This holding has "
                f"${r['headroom']:,.0f} of room under its {r['limit_rule']}{capped}. "
                f"Industry: {r['industries']}.",
                ["Risk-bucket gap", "Holding limit headroom",
                 f"Cash reserve ({cash_info['band']} band)", "Industry priority (ranking)"], rank)
        else:
            add(r, "Hold", 0.0,
                f"Buy candidate (the {r['risk']} bucket is under target), but there is no cash left above the "
                f"{cash_info['band']}-band reserve ({cash_info['reserve_pct']:.0%} of invested amount).",
                ["Risk-bucket gap", f"Cash reserve ({cash_info['band']} band)"], rank)

    # 3. Everything else
    for _, r in ok.iterrows():
        if r["ticker"] in recs:
            continue
        st = bucket.loc[r["risk"], "status"]
        if st == "Over target":
            add(r, "No additional buying", 0.0,
                f"The {r['risk']} bucket is already over its target.", ["Risk-bucket target"])
        elif r["headroom"] <= MIN_AMOUNT:
            add(r, "No additional buying", 0.0,
                f"At its {r['limit_rule']}.", ["Holding limit"])
        else:
            add(r, "Hold", 0.0, f"The {r['risk']} bucket is {st.lower()}. No change needed.",
                ["Risk-bucket target"])

    out = list(recs.values())

    # 4. Bucket gaps that existing holdings can't fill -> a new holding is needed
    for b, brow in bucket.iterrows():
        unfilled = brow["gap_value"] - bought_by_bucket[b]
        has_room = not ok[(ok["risk"] == b) & (ok["headroom"] > MIN_AMOUNT)].empty
        if unfilled > MIN_AMOUNT and not has_room and remaining >= MIN_AMOUNT:
            amt = min(unfilled, remaining)
            remaining -= amt
            out.append({
                "ticker": f"(new {b}-risk holding)", "action": "Buy", "indicative_amount": round(amt, 2),
                "reason": f"The {b} bucket is ${unfilled:,.0f} under target and no existing {b}-risk holding "
                          f"has room under its limit. Consider adding a new {b}-risk holding, preferably in "
                          f"an underweight industry.",
                "rules": "Risk-bucket gap; Holding limits; Cash reserve", "risk": b,
                "weight_pct": None, "limit": None, "industries": None, "buy_priority": None})
            out[-1]["indicative_amount"] = math.floor(amt * 100) / 100

    order = {"Reduce": 0, "Buy": 1, "No additional buying": 2, "Hold": 3}
    df = pd.DataFrame(out)
    df["_o"] = df["action"].map(order)
    return df.sort_values(["_o", "buy_priority", "ticker"], na_position="last").drop(columns="_o").reset_index(drop=True)
