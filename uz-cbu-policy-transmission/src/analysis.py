"""Policy-rate pass-through and the tone of CBU press releases.

1. UZONIA: event study around each policy-rate change since 2022 (daily data).
2. Lending and deposit rates: local projections on monthly data 2019-2026,
   cumulative response to a 1 pp change of the policy rate, 0-12 months.
3. Tone index of rate-decision press releases vs decisions and inflation.

Usage:  python src/analysis.py   -> results/*.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"
DAYS = (1, 5, 10, 20)
LP_HORIZONS = range(0, 13)
LP_SERIES = {"loan_rate": "Кредиты, все", "loan_rate_individuals": "Кредиты физлицам", "loan_rate_legal": "Кредиты юрлицам",
             "deposit_rate": "Депозиты, все", "deposit_rate_individuals": "Депозиты физлиц", "deposit_rate_legal": "Депозиты юрлиц"}


def uzonia_events(uz: pd.DataFrame) -> pd.DataFrame:
    uz = uz.reset_index(drop=True)
    changes = uz.index[uz.policy_rate.diff().fillna(0) != 0]
    rows = []
    for i in changes:
        d_rate = uz.policy_rate[i] - uz.policy_rate[i - 1]
        base = uz.uzonia[i - 1]
        row = {"effective_date": uz.date[i].date(), "rate_before": uz.policy_rate[i - 1], "rate_after": uz.policy_rate[i],
               "change": d_rate, "uzonia_before": base}
        for k in DAYS:
            j = i + k - 1  # k-th trading day on the new rate
            if j < len(uz):
                row[f"uzonia_d{k}"] = uz.uzonia[j]
                row[f"passthrough_d{k}"] = (uz.uzonia[j] - base) / d_rate
        rows.append(row)
    return pd.DataFrame(rows)


def local_projections(m: pd.DataFrame) -> pd.DataFrame:
    """y(t+h) - y(t-1) = a + b_h * dP(t) + c1 * dy(t-1) + c2 * dP(t-1) + e, HAC standard errors."""
    dp = m.policy_rate.diff()
    rows = []
    for col, name in LP_SERIES.items():
        y = m[col]
        for h in LP_HORIZONS:
            df = pd.DataFrame({"lhs": y.shift(-h) - y.shift(1), "dp": dp, "dy_l1": y.diff().shift(1), "dp_l1": dp.shift(1)}).dropna()
            X = sm.add_constant(df[["dp", "dy_l1", "dp_l1"]])
            fit = sm.OLS(df.lhs, X).fit(cov_type="HAC", cov_kwds={"maxlags": h + 1})
            b, se = fit.params["dp"], fit.bse["dp"]
            rows.append({"series": col, "series_name": name, "h": h, "beta": b, "se": se,
                         "lo90": b - 1.645 * se, "hi90": b + 1.645 * se, "n": int(fit.nobs)})
    return pd.DataFrame(rows)


def spreads(m: pd.DataFrame, uz: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col, name in [("loan_rate", "Кредиты, все"), ("deposit_rate", "Депозиты, все")]:
        s = m[col] - m.policy_rate
        rows.append({"series": col, "series_name": name, "mean_spread": s.mean(), "min_spread": s.min(), "max_spread": s.max()})
    s = uz.uzonia - uz.policy_rate
    rows.append({"series": "uzonia", "series_name": "UZONIA (дневные данные)", "mean_spread": s.mean(), "min_spread": s.min(), "max_spread": s.max(),
                 "share_within_1pp": (s.abs() <= 1).mean()})
    return pd.DataFrame(rows)


def tone_summary(dec: pd.DataFrame) -> pd.DataFrame:
    g = dec.groupby("decision").tone.agg(["count", "mean", "median"]).reset_index()
    order = {"повышение": 0, "без изменений": 1, "снижение": 2}
    return g.sort_values("decision", key=lambda s: s.map(order))


def tone_vs_inflation(dec: pd.DataFrame) -> dict:
    """Correlate tone with inflation and expectations from project 1, matched to the month before the meeting."""
    path = ROOT.parent / "uz-inflation-forecast" / "data" / "processed" / "monthly.csv"
    if not path.exists():
        return {}
    infl = pd.read_csv(path, parse_dates=["date"]).set_index("date")
    d = dec.copy()
    d["month"] = (pd.to_datetime(d.meeting_date) - pd.DateOffset(months=1)).dt.to_period("M").dt.to_timestamp()
    d = d.join(infl[["cpi_yoy", "core_yoy", "exp_households"]], on="month")
    d["next_change"] = d.change.shift(-1)
    out = {"corr_tone_cpi": d.tone.corr(d.cpi_yoy), "corr_tone_core": d.tone.corr(d.core_yoy),
           "corr_tone_expectations": d.tone.corr(d.exp_households)}
    nxt = d.dropna(subset=["next_change"])
    out["tone_before_next_cut"] = nxt[nxt.next_change < 0].tone.mean()
    out["tone_before_next_hold"] = nxt[nxt.next_change == 0].tone.mean()
    out["tone_before_next_hike"] = nxt[nxt.next_change > 0].tone.mean()
    out["n_before_cut"] = int((nxt.next_change < 0).sum())
    out["n_before_hike"] = int((nxt.next_change > 0).sum())
    return out


def main() -> None:
    RES.mkdir(exist_ok=True)
    uz = pd.read_csv(PROC / "uzonia_daily.csv", parse_dates=["date"]).sort_values("date")
    m = pd.read_csv(PROC / "monthly.csv", parse_dates=["month"]).set_index("month")
    dec = pd.read_csv(PROC / "decisions.csv")

    ev = uzonia_events(uz)
    ev.round(4).to_csv(RES / "uzonia_events.csv", index=False)
    print("UZONIA around policy-rate changes\n" + ev.round(2).to_string(index=False))
    print("mean pass-through:", {k: round(ev[f'passthrough_d{k}'].mean(), 2) for k in DAYS})

    lp = local_projections(m)
    lp.round(4).to_csv(RES / "lp_passthrough.csv", index=False)
    print("\nLocal projections (cumulative pp per 1 pp of policy rate)")
    print(lp[lp.h.isin([0, 3, 6, 12])].pivot(index="series_name", columns="h", values="beta").round(2).to_string())
    print(lp[lp.h.isin([6, 12])][["series_name", "h", "beta", "lo90", "hi90", "n"]].round(2).to_string(index=False))

    sp = spreads(m, uz)
    sp.round(3).to_csv(RES / "spreads.csv", index=False)
    print("\nSpreads to the policy rate\n" + sp.round(2).to_string(index=False))

    ts = tone_summary(dec)
    ts.round(3).to_csv(RES / "tone_by_decision.csv", index=False)
    print("\nTone by decision\n" + ts.round(2).to_string(index=False))
    tv = tone_vs_inflation(dec)
    pd.Series(tv).round(3).to_csv(RES / "tone_vs_inflation.csv", header=["value"])
    print("\nTone vs inflation\n", {k: round(v, 2) for k, v in tv.items()})


if __name__ == "__main__":
    main()
