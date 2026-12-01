"""Figures for the README and JSON sources for the dashboard.

Usage:  python src/report.py   -> results/figures/*.png, results/dashboard/*.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from model import BANK_FEATURES, FEATURES, within_month_auc

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = RES / "figures"
DASH = RES / "dashboard"
SRC = ROOT / "src"

BLUE, ORANGE, INK, INK2, GRID, NEUTRAL, RED = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7", "#8c8c8c", "#dc3c3d"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": "#c2c2c2",
    "axes.labelcolor": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "xtick.color": INK2, "ytick.color": INK2, "lines.linewidth": 2, "legend.frameon": False,
    "savefig.dpi": 200, "savefig.bbox": "tight", "figure.facecolor": "white",
})
PERIODS = {"2020–21": (2020, 2021), "2022": (2022, 2022), "2023": (2023, 2023), "2024": (2024, 2024), "2025": (2025, 2025)}


def title(ax, main: str, sub: str) -> None:
    ax.set_title(main, loc="left", fontsize=13, fontweight="bold", pad=24)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9.5, color=INK2, va="bottom")


def stability(X: pd.DataFrame) -> pd.DataFrame:
    lab = X[X.event.notna()]
    rows = []
    for f in BANK_FEATURES:
        row = {"feature": f, "feature_name": FEATURES[f]}
        for label, (y0, y1) in PERIODS.items():
            row[label] = within_month_auc(lab[lab.date.dt.year.between(y0, y1)], f)
        rows.append(row)
    return pd.DataFrame(rows)


def fig_sector(panel: pd.DataFrame, X: pd.DataFrame) -> None:
    q = panel.dropna(subset=["npl"])
    sec = q.groupby("date").apply(lambda g: g.npl.sum() / g.loans_npl_base.sum() * 100, include_groups=False)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(sec.index, sec.values, color=INK)
    ax.plot(sec.index[-1], sec.iloc[-1], "o", color=INK, ms=5)
    ax.annotate(f"{sec.iloc[-1]:.1f}%", (sec.index[-1], sec.iloc[-1]), xytext=(6, 0), textcoords="offset points", va="center")
    ax.set_ylim(0, max(7, sec.max() + 1))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    lab = X[X.event.notna()]
    rate = lab.groupby(lab.date.dt.year).event.mean() * 100
    txt = "Доля «событий» по году прогноза: " + ", ".join(f"{y}: {v:.0f}%" for y, v in rate.items())
    ax.text(0, -0.16, txt, transform=ax.transAxes, fontsize=9, color=INK2)
    title(ax, "Проблемные кредиты в банковской системе Узбекистана", "Доля NPL в кредитном портфеле банков, %; отчёты ЦБ по банкам")
    fig.savefig(FIG / "01_sector_npl.png")
    plt.close(fig)


def fig_stability(S: pd.DataFrame) -> None:
    cols = list(PERIODS)
    M = S[cols].to_numpy()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.grid(False)
    im = ax.imshow(M, cmap="RdBu_r", vmin=0.2, vmax=0.8, aspect="auto")
    ax.set_xticks(range(len(cols)), cols)
    ax.set_yticks(range(len(S)), S.feature_name)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{M[i, j]:.2f}".replace(".", ","), ha="center", va="center", fontsize=8.5,
                    color="white" if abs(M[i, j] - 0.5) > 0.2 else INK)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    title(ax, "Сигналы меняют знак от года к году",
          "AUC внутри месяца: >0,5 — признак указывает на рост NPL, <0,5 — на обратное")
    fig.savefig(FIG / "02_signal_stability.png")
    plt.close(fig)


def fig_eval(MB: pd.DataFrame) -> None:
    names = {"npl_trend": "Правило «NPL растёт»", "scorecard": "Простая оценка\n(розница + NPL за 3 мес.)",
             "logit": "Логистическая\nрегрессия", "lightgbm": "LightGBM"}
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = np.arange(len(MB))
    colors = [NEUTRAL if m != "scorecard" else BLUE for m in MB.model]
    ax.bar(x, MB.within_month_auc, color=colors, width=0.55)
    ax.axhline(0.5, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.text(len(MB) - 0.5, 0.51, "случайное угадывание", ha="right", va="bottom", fontsize=9, color=INK2)
    for i, v in enumerate(MB.within_month_auc):
        ax.text(i, v + 0.015, f"{v:.2f}".replace(".", ","), ha="center", fontsize=10)
    ax.set_xticks(x, [names[m] for m in MB.model])
    ax.set_ylim(0, 1)
    title(ax, "Проверка на 2025 году: две простые переменные лучше сложных моделей",
          "AUC внутри месяца; признаки отобраны на 2023–2024 гг., 2025 год при отборе не использовался")
    fig.savefig(FIG / "03_evaluation_2025.png")
    plt.close(fig)


def fig_ranking(R: pd.DataFrame) -> None:
    r = R.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(r.bank, r.risk_score, color=[BLUE if i >= len(r) - 5 else "#9dc8f7" for i in range(len(r))], height=0.6)
    for i, (s, npl) in enumerate(zip(r.risk_score, r.npl_ratio)):
        ax.text(s + 0.01, i, f"{s:.2f}".replace(".", ",") + f"   NPL {npl:.1f}%".replace(".", ","), va="center", fontsize=9)
    ax.set_xlim(0, 1.15)
    ax.grid(axis="y", visible=False)
    month = pd.Timestamp(R.date.iloc[0])
    title(ax, f"Риск роста NPL в ближайшие 12 месяцев, {month:%m.%Y}",
          "Оценка 0–1: средний перцентиль доли розницы и роста NPL за 3 месяца среди банков")
    fig.savefig(FIG / "04_risk_ranking.png")
    plt.close(fig)


# ----------------------------------------------------------------- dashboard
def code(name: str) -> dict:
    return {"label": name, "value": (SRC / name).read_text(encoding="utf-8"), "type": "code", "lang": "python"}


def clean(v):
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def write_json(name: str, df: pd.DataFrame, meta: list[dict]) -> None:
    rows = [{k: clean(v) for k, v in r.items()} for r in df.to_dict(orient="records")]
    (DASH / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"dashboard/{name}.json: {len(rows)} rows")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    DASH.mkdir(parents=True, exist_ok=True)
    panel = pd.read_csv(ROOT / "data/processed/panel.csv", parse_dates=["date"])
    X = pd.read_csv(ROOT / "data/processed/features.csv", parse_dates=["date"])
    MB = pd.read_csv(RES / "b_metrics.csv")
    MA = pd.read_csv(RES / "a_metrics.csv")
    R = pd.read_csv(RES / "risk_ranking.csv")
    S = stability(X)
    S.round(3).to_csv(RES / "signal_stability.csv", index=False)

    fig_sector(panel, X)
    fig_stability(S)
    fig_eval(MB)
    fig_ranking(R)

    src_note = {"label": "Источник", "value": "cbu.uz, «Банковская статистика»: ежемесячные отчёты о проблемных кредитах, "
                                              "основных показателях, кредитах и депозитах коммерческих банков"}
    bm = panel[["bank_id", "bank", "date", "state_owned", "assets", "loans", "capital", "deposits",
                "loans_npl_base", "npl", "npl_ratio", "loans_individuals"]].copy()
    bm["date"] = bm.date.dt.strftime("%Y-%m-%d")
    write_json("banks_monthly", bm, [code("build_panel.py"), code("parse_reports.py"), src_note])
    rk = R.copy()
    write_json("risk_ranking", rk, [code("model.py"), {"label": "Оценка", "value": "risk_score: средний перцентиль внутри месяца "
                                                       "по доле кредитов физлицам и изменению доли NPL за 3 месяца; risk_logit: "
                                                       "логистическая регрессия на признаках банка, обучение с 2022 года"}])
    ev = pd.concat([MB.assign(protocol="B", scope="2025"), MA.rename(columns={}).assign(protocol="A")], ignore_index=True)
    ev = ev[["protocol", "scope", "model", "n", "events", "base_rate", "within_month_auc", "roc_auc", "avg_precision",
             "precision_top5", "recall_top5"]]
    write_json("evaluation", ev, [code("model.py"), {"label": "Протоколы", "value": "A: вся история и все признаки, проверка 2023–2025; "
                                                     "B: обучение с 2022 года, только признаки банка, отбор на 2023–2024, проверка 2025"}])
    st = S.melt(id_vars=["feature", "feature_name"], var_name="period", value_name="auc")
    write_json("signal_stability", st, [code("report.py"), code("model.py")])


if __name__ == "__main__":
    main()
