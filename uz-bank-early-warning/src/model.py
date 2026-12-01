"""Early-warning model: which banks will see NPL ratio rise by >= 2 pp within 12 months.

Validation is strictly out-of-time: for each test year, models are trained only on
origins whose 12-month outcome was already known on 1 January of that year.
Usage:  python src/model.py   -> results/*.csv
"""
from __future__ import annotations

from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
H = 12               # horizon, months
EVENT_PP = 2.0       # deterioration threshold, percentage points of NPL ratio
MIN_LOANS = 500.0    # bn UZS; smaller portfolios give unstable ratios
TEST_YEARS = (2023, 2024, 2025)
TOP_K = 5

FEATURES = {
    "npl_ratio": "Доля NPL, %",
    "npl_chg_3": "Изменение доли NPL за 3 мес., п.п.",
    "npl_chg_6": "Изменение доли NPL за 6 мес., п.п.",
    "loan_growth_12": "Рост кредитов за 12 мес., %",
    "loan_growth_3": "Рост кредитов за 3 мес., %",
    "retail_share": "Доля кредитов физлицам, %",
    "retail_growth_12": "Рост кредитов физлицам за 12 мес., %",
    "capital_ratio": "Капитал / активы, %",
    "ltd": "Кредиты / депозиты, %",
    "deposit_growth_12": "Рост депозитов за 12 мес., %",
    "log_assets": "Размер банка (log активов)",
    "state_owned": "Банк с гос. долей",
    "sector_npl": "Доля NPL по системе, %",
    "sector_loan_growth_12": "Рост кредитов по системе за 12 мес., %",
}


def wide(p: pd.DataFrame, col: str, dates: pd.DatetimeIndex) -> pd.DataFrame:
    return p.pivot_table(index="date", columns="bank_id", values=col).reindex(dates)


def build_features() -> pd.DataFrame:
    p = pd.read_csv(ROOT / "data/processed/panel.csv", parse_dates=["date"])
    dates = pd.date_range(p.date.min(), p.date.max(), freq="MS")
    W = {c: wide(p, c, dates) for c in ["npl_ratio", "npl", "loans_npl_base", "loans", "loans_individuals",
                                        "capital", "assets", "deposits"]}
    W["state_owned"] = wide(p.assign(state_owned=p.state_owned.astype(float)), "state_owned", dates).ffill()
    growth = lambda df, k: (df / df.shift(k) - 1) * 100
    F = {
        "npl_ratio": W["npl_ratio"],
        "npl_chg_3": W["npl_ratio"] - W["npl_ratio"].shift(3),
        "npl_chg_6": W["npl_ratio"] - W["npl_ratio"].shift(6),
        "loan_growth_12": growth(W["loans"], 12),
        "loan_growth_3": growth(W["loans"], 3),
        "retail_share": W["loans_individuals"] / W["loans"] * 100,
        "retail_growth_12": growth(W["loans_individuals"], 12),
        "capital_ratio": W["capital"] / W["assets"] * 100,
        "ltd": W["loans"] / W["deposits"] * 100,
        "deposit_growth_12": growth(W["deposits"], 12),
        "log_assets": np.log(W["assets"]),
        "state_owned": W["state_owned"],
    }
    sector_npl = W["npl"].sum(axis=1, min_count=1) / W["loans_npl_base"].sum(axis=1, min_count=1) * 100
    sector_loans = W["loans"].sum(axis=1, min_count=1)
    target_chg = W["npl_ratio"].shift(-H) - W["npl_ratio"]
    rows = []
    for name, frame in F.items():
        rows.append(frame.stack(future_stack=True).rename(name))
    X = pd.concat(rows, axis=1)
    X.index.names = ["date", "bank_id"]
    X = X.reset_index()
    X["sector_npl"] = X.date.map(sector_npl)
    X["sector_loan_growth_12"] = X.date.map(growth(sector_loans.to_frame(), 12).iloc[:, 0])
    X["loans_npl_base"] = W["loans_npl_base"].stack(future_stack=True).reindex(pd.MultiIndex.from_frame(X[["date", "bank_id"]])).values
    X["npl_chg_future"] = target_chg.stack(future_stack=True).reindex(pd.MultiIndex.from_frame(X[["date", "bank_id"]])).values
    X["event"] = np.where(X.npl_chg_future.notna(), (X.npl_chg_future >= EVENT_PP).astype(float), np.nan)
    X = X[(X.loans_npl_base >= MIN_LOANS) & X.npl_ratio.notna()].copy()
    # tame growth rates of small or restructured banks
    for c in ["loan_growth_12", "loan_growth_3", "retail_growth_12", "deposit_growth_12"]:
        X[c] = X[c].clip(-60, 200)
    X["bank"] = X.bank_id.map(p.drop_duplicates("bank_id").set_index("bank_id").bank)
    return X.reset_index(drop=True)


def make_models() -> dict:
    return {
        "logit": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000)),
        "lightgbm": lambda: lgb.LGBMClassifier(n_estimators=250, learning_rate=0.03, num_leaves=7, min_child_samples=25,
                                               subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                                               reg_lambda=1.0, random_state=0, n_jobs=1, verbose=-1),
    }


def fit_predict(kind: str, train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    feats = list(FEATURES)
    tr = train.dropna(subset=feats + ["event"])
    te = test[feats].copy()
    model = make_models()[kind]()
    if kind == "logit":
        te = te.fillna(tr[feats].median())
    model.fit(tr[feats], tr["event"].astype(int))
    return model.predict_proba(te)[:, 1]


def evaluate(X: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    preds = []
    labelled = X[X.event.notna()]
    for year in TEST_YEARS:
        start = pd.Timestamp(year, 1, 1)
        train = labelled[labelled.date <= start - pd.DateOffset(months=H)]
        test = labelled[(labelled.date >= start) & (labelled.date < pd.Timestamp(year + 1, 1, 1))].copy()
        test["test_year"] = year
        test["score_npl_level"] = test.npl_ratio
        test["score_npl_trend"] = test.npl_chg_6
        for kind in ("logit", "lightgbm"):
            test[f"score_{kind}"] = fit_predict(kind, train, test)
        test["n_train"] = len(train.dropna(subset=list(FEATURES)))
        preds.append(test)
    P = pd.concat(preds, ignore_index=True)
    rows = []
    for model in ("npl_level", "npl_trend", "logit", "lightgbm"):
        col = f"score_{model}"
        for scope, g in [("all", P)] + [(str(y), P[P.test_year == y]) for y in TEST_YEARS]:
            g = g.dropna(subset=[col])
            top = g.sort_values(col, ascending=False).groupby("date").head(TOP_K)
            rows.append({
                "model": model, "scope": scope, "n": len(g), "events": int(g.event.sum()),
                "base_rate": g.event.mean(),
                "roc_auc": roc_auc_score(g.event, g[col]),
                "avg_precision": average_precision_score(g.event, g[col]),
                f"precision_top{TOP_K}": top.event.mean(),
                f"recall_top{TOP_K}": top.event.sum() / max(g.event.sum(), 1),
            })
    return P, pd.DataFrame(rows).round(4)


def current_ranking(X: pd.DataFrame, model: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit on every labelled origin and score the latest month; explain with SHAP values."""
    feats = list(FEATURES)
    labelled = X[X.event.notna()].dropna(subset=feats + ["event"])
    latest = X[X.date == X.date.max()].copy()
    m = make_models()[model]()
    m.fit(labelled[feats], labelled.event.astype(int))
    latest["risk"] = m.predict_proba(latest[feats])[:, 1]
    if model == "lightgbm":
        contrib = m.predict(latest[feats], pred_contrib=True)[:, :-1]
    else:
        scaler, lr = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
        z = (latest[feats].fillna(labelled[feats].median()) - scaler.mean_) / scaler.scale_
        contrib = z.to_numpy() * lr.coef_[0]
    C = pd.DataFrame(contrib, columns=feats, index=latest.index)
    drivers = []
    for i, r in latest.iterrows():
        top = C.loc[i].sort_values(ascending=False)
        drivers.append("; ".join(FEATURES[k] for k in top.index[:3] if top[k] > 0))
    latest["top_drivers"] = drivers
    importance = C.abs().mean().sort_values(ascending=False).rename("mean_abs_contribution").reset_index()
    importance["feature_name"] = importance["index"].map(FEATURES)
    cols = ["date", "bank_id", "bank", "risk", "npl_ratio", "npl_chg_6", "loan_growth_12", "retail_share",
            "capital_ratio", "state_owned", "loans_npl_base", "top_drivers"]
    return latest[cols].sort_values("risk", ascending=False), importance.rename(columns={"index": "feature"})


# ------------------------------------------------------------------ protocol B
# Written after protocol A failed. Fixed before looking at 2025 outcomes:
#  - training starts in 2022 (2020-21 is another regime: event rate 50% / 28% vs 6-13% later);
#  - bank-specific features only: the task is to rank banks within a month;
#  - features for the scorecard are selected on 2023-2024 only;
#  - 2025 origins are the single test set.
REGIME_START = pd.Timestamp("2022-01-01")
SELECT_YEARS = (2023, 2024)
TEST_YEAR_B = 2025
BANK_FEATURES = [f for f in FEATURES if not f.startswith("sector_")]


def within_month_auc(df: pd.DataFrame, col: str) -> float:
    vals = [roc_auc_score(g.event, g[col]) for _, g in df.dropna(subset=[col]).groupby("date") if g.event.nunique() == 2]
    return float(np.mean(vals)) if vals else np.nan


def select_scorecard(labelled: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for f in BANK_FEATURES:
        aucs = {y: within_month_auc(labelled[labelled.date.dt.year == y], f) for y in SELECT_YEARS}
        sign = 1 if all(a >= 0.55 for a in aucs.values()) else -1 if all(a <= 0.45 for a in aucs.values()) else 0
        rows.append({"feature": f, "feature_name": FEATURES[f], **{f"auc_{y}": aucs[y] for y in SELECT_YEARS}, "sign": sign})
    return pd.DataFrame(rows)


def scorecard(df: pd.DataFrame, sel: pd.DataFrame) -> pd.Series:
    """Average within-month percentile rank of the selected features (direction from the selection years)."""
    parts = []
    for r in sel[sel.sign != 0].itertuples():
        parts.append(df.groupby("date")[r.feature].rank(pct=True) * r.sign + (1 - r.sign) / 2)
    return pd.concat(parts, axis=1).mean(axis=1)


def fit_predict_b(kind: str, train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    tr = train.dropna(subset=BANK_FEATURES + ["event"])
    te = test[BANK_FEATURES].fillna(tr[BANK_FEATURES].median()) if kind == "logit" else test[BANK_FEATURES]
    model = make_models()[kind]()
    model.fit(tr[BANK_FEATURES], tr.event.astype(int))
    return model.predict_proba(te)[:, 1]


def metrics_row(model: str, g: pd.DataFrame, col: str) -> dict:
    g = g.dropna(subset=[col])
    top = g.sort_values(col, ascending=False).groupby("date").head(TOP_K)
    return {"model": model, "n": len(g), "events": int(g.event.sum()), "base_rate": g.event.mean(),
            "within_month_auc": within_month_auc(g, col), "roc_auc": roc_auc_score(g.event, g[col]),
            "avg_precision": average_precision_score(g.event, g[col]),
            f"precision_top{TOP_K}": top.event.mean(), f"recall_top{TOP_K}": top.event.sum() / max(g.event.sum(), 1)}


def evaluate_b(X: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    labelled = X[X.event.notna() & (X.date >= REGIME_START)]
    sel = select_scorecard(labelled[labelled.date.dt.year.isin(SELECT_YEARS)])
    test = labelled[labelled.date.dt.year == TEST_YEAR_B].copy()
    train = labelled[labelled.date <= pd.Timestamp(TEST_YEAR_B, 1, 1) - pd.DateOffset(months=H)]
    test["score_npl_trend"] = test.npl_chg_6
    test["score_scorecard"] = scorecard(test, sel)
    for kind in ("logit", "lightgbm"):
        test[f"score_{kind}"] = fit_predict_b(kind, train, test)
    M = pd.DataFrame([metrics_row(m, test, f"score_{m}") for m in ("npl_trend", "scorecard", "logit", "lightgbm")])
    M["n_train"] = len(train.dropna(subset=BANK_FEATURES))
    return test, M.round(4), sel.round(4)


def current_ranking_b(X: pd.DataFrame, sel: pd.DataFrame) -> pd.DataFrame:
    latest = X[X.date == X.date.max()].copy()
    latest["risk_score"] = scorecard(latest, sel)
    labelled = X[X.event.notna() & (X.date >= REGIME_START)]
    latest["risk_logit"] = fit_predict_b("logit", labelled, latest)
    cols = ["date", "bank_id", "bank", "risk_score", "risk_logit", "npl_ratio", "npl_chg_3", "npl_chg_6",
            "retail_share", "loan_growth_12", "capital_ratio", "state_owned", "loans_npl_base"]
    return latest[cols].sort_values("risk_score", ascending=False)


def main() -> None:
    RES.mkdir(exist_ok=True)
    X = build_features()
    X.to_csv(ROOT / "data/processed/features.csv", index=False)
    lab = X[X.event.notna()]
    print(f"features: {len(X)} rows; labelled {len(lab)}, events {int(lab.event.sum())} ({lab.event.mean():.1%}), "
          f"origins {lab.date.min():%Y-%m}..{lab.date.max():%Y-%m}")

    # protocol A: all history, all features, test 2023-2025 (decided up front)
    P, M = evaluate(X)
    P.to_csv(RES / "a_oos_predictions.csv", index=False)
    M.to_csv(RES / "a_metrics.csv", index=False)
    print("\nPROTOCOL A\n" + M.to_string(index=False))

    # protocol B: post-2022 regime, bank features, selection 2023-24, test 2025
    T, MB, sel = evaluate_b(X)
    T.to_csv(RES / "b_oos_predictions.csv", index=False)
    MB.to_csv(RES / "b_metrics.csv", index=False)
    sel.to_csv(RES / "b_feature_selection.csv", index=False)
    print("\nPROTOCOL B: selection\n" + sel.to_string(index=False))
    print("\nPROTOCOL B: test 2025\n" + MB.to_string(index=False))

    R = current_ranking_b(X, sel)
    R.round(3).to_csv(RES / "risk_ranking.csv", index=False)
    print("\nCURRENT RANKING\n" + R.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
