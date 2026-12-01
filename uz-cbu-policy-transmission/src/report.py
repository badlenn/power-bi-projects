"""Figures for the README and JSON sources for the dashboard.

Usage:  python src/report.py   -> results/figures/*.png, results/dashboard/*.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, RES, SRC = ROOT / "data" / "processed", ROOT / "results", ROOT / "src"
FIG, DASH = RES / "figures", RES / "dashboard"
BLUE, ORANGE, AQUA, INK, INK2, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e7e7e7"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10.5, "text.color": INK, "axes.edgecolor": "#c2c2c2",
    "axes.labelcolor": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "xtick.color": INK2, "ytick.color": INK2, "lines.linewidth": 2, "legend.frameon": False,
    "savefig.dpi": 200, "savefig.bbox": "tight", "figure.facecolor": "white",
})


def title(ax, main: str, sub: str) -> None:
    ax.set_title(main, loc="left", fontsize=13, fontweight="bold", pad=24)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9.5, color=INK2, va="bottom")


def fig_uzonia(uz: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    ax.step(uz.date, uz.policy_rate, where="post", color=INK, lw=1.8, label="Основная ставка ЦБ")
    ax.plot(uz.date, uz.uzonia, color=BLUE, lw=1.3, label="UZONIA")
    lo, hi = min(uz.uzonia.min(), uz.policy_rate.min()), max(uz.uzonia.max(), uz.policy_rate.max())
    ax.set_ylim(np.floor(lo) - 0.5, np.ceil(hi) + 0.5)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(loc="upper right", ncols=2)
    title(ax, "UZONIA следует за ставкой ЦБ", "Ставка межбанковского овернайт-рынка и основная ставка, ежедневно, %")
    fig.savefig(FIG / "01_uzonia_policy.png")
    plt.close(fig)


def fig_lp(lp: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    for col, color, name in [("loan_rate", BLUE, "Ставки по кредитам"), ("deposit_rate", ORANGE, "Ставки по депозитам")]:
        d = lp[lp.series == col]
        ax.fill_between(d.h, d.lo90, d.hi90, color=color, alpha=0.12, lw=0)
        ax.plot(d.h, d.beta, color=color, label=name, marker="o", ms=3.5)
    ax.axhline(1, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.text(0.1, 1.04, "полная передача", va="bottom", fontsize=9, color=INK2)
    ax.axhline(0, color="#c2c2c2", lw=1)
    ax.set_xticks(range(0, 13))
    ax.set_xlabel("Месяцев после изменения ставки")
    ax.legend(loc="upper right")
    title(ax, "Ставки по кредитам реагируют частично и временно",
          "Накопленное изменение рыночной ставки на 1 п.п. изменения основной ставки; 90% интервал; 2019–2026")
    fig.savefig(FIG / "02_lp_passthrough.png")
    plt.close(fig)


def code(name: str) -> dict:
    return {"label": name, "value": (SRC / name).read_text(encoding="utf-8"), "type": "code", "lang": "python"}


def clean(v):
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    return v


def write_json(name: str, df: pd.DataFrame, meta: list[dict]) -> None:
    rows = [{k: clean(v) for k, v in r.items()} for r in df.to_dict(orient="records")]
    (DASH / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"dashboard/{name}.json: {len(rows)} rows")


def fig_tone(dec: pd.DataFrame) -> None:
    d = dec.assign(meeting_date=pd.to_datetime(dec.meeting_date))
    if "guidance" not in d or d.guidance.isna().all():
        return
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    colors = [ORANGE if g > 0 else BLUE if g < 0 else "#bdbdbd" for g in d.guidance]
    ax.bar(d.meeting_date, d.guidance.where(d.guidance != 0, 0.06), width=22, color=colors)
    for _, r in d[d.change != 0].iterrows():
        ax.text(r.meeting_date, 2.45, "▲" if r.change > 0 else "▼", ha="center", fontsize=10, color=ORANGE if r.change > 0 else BLUE)
    ax.set_ylim(-2.3, 2.8)
    ax.set_yticks([-2, -1, 0, 1, 2], ["−2", "−1", "0", "+1", "+2"])
    ax.axhline(0, color="#c2c2c2", lw=1)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.text(0.995, 0.02, "оранжевый — к ужесточению, синий — к смягчению", transform=ax.transAxes, ha="right", fontsize=9, color=INK2)
    title(ax, "Сигнал ЦБ о будущей ставке на каждом заседании",
          "Оценка LLM по тексту пресс-релиза, −2…+2; ▲/▼ — повышение или снижение ставки на этом заседании")
    fig.savefig(FIG / "03_tone.png")
    plt.close(fig)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    DASH.mkdir(parents=True, exist_ok=True)
    uz = pd.read_csv(PROC / "uzonia_daily.csv", parse_dates=["date"])
    lp = pd.read_csv(RES / "lp_passthrough.csv")
    dec = pd.read_csv(PROC / "decisions_scored.csv") if (PROC / "decisions_scored.csv").exists() else pd.read_csv(PROC / "decisions.csv")
    fig_uzonia(uz)
    fig_lp(lp)
    fig_tone(dec)

    src = {"label": "Источник", "value": "cbu.uz: UZONIA (выгрузка списка), ставки по кредитам и депозитам в национальной валюте, основная ставка, пресс-релизы о ставке"}
    write_json("uzonia_daily", uz.assign(date=uz.date.dt.strftime("%Y-%m-%d"))[["date", "uzonia", "policy_rate"]],
               [code("fetch_data.py"), code("build_data.py"), src])
    m = pd.read_csv(PROC / "monthly.csv")
    write_json("monthly_rates", m, [code("build_data.py"), src])
    write_json("passthrough", lp, [code("analysis.py"), {"label": "Метод", "value": "Локальные проекции: y(t+h) − y(t−1) на изменение основной ставки в месяце t, с лагами; HAC-ошибки"}])
    ev = pd.read_csv(RES / "uzonia_events.csv")
    write_json("uzonia_events", ev, [code("analysis.py")])
    cols = [c for c in ["meeting_date", "decision", "rate_before", "rate_after", "change", "tone", "hawkish", "dovish", "guidance",
                        "risk_balance", "evidence", "url"] if c in dec]
    write_json("decisions", dec[cols], [code("build_data.py"), code("analysis.py"),
               {"label": "Разметка LLM", "value": "Сигнал о будущей ставке (−2…+2) и баланс рисков оценены LLM (Claude) по единой инструкции; "
                                                  "даты и годы в текстах скрыты, порядок перемешан"}])


if __name__ == "__main__":
    main()
