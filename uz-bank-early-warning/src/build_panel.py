"""Build the bank x month panel from parsed CBU reports.

Bank names change over time (spelling, Uzbek versions, rebrands). Renames are
matched by continuity of assets, loans and capital across the month of the
change, e.g. Ravnaq bank (loans 260, capital 222 in 09.2023) continues as
Octobank (258, 244 in 10.2023), not as AVO bank.

Usage:  python src/build_panel.py   -> data/processed/panel.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

# canonical id -> (display name, raw names as they appear in CBU reports)
BANKS = {
    "nbu": ("Узнацбанк", ["Узнацбанк", "Ўзмиллийбанк"]),
    "agrobank": ("Агробанк", ["Агробанк"]),
    "sqb": ("Узпромстройбанк", ["Узпромстройбанк", "Ўзсаноатқурилишбанк"]),
    "asaka": ("Асака банк", ["Асака банк"]),
    "ipoteka": ("Ипотека банк", ["Ипотека банк"]),
    "kapital": ("Капитал банк", ["Капитал банк"]),
    "xalq": ("Народный банк", ["Народный банк", "Халқ банки"]),
    "hamkor": ("Хамкор банк", ["Хамкор банк", "Ҳамкор банк"]),
    "brb": ("Банк развития бизнеса", ["Кишлок курилиш банк", "Қишлоқ қурилиш банк", "Банк развития бизнеса"]),
    "mkb": ("Микрокредитбанк", ["Микрокредит банк", "Микрокредитбанк"]),
    "aloqa": ("Алока банк", ["Алока банк", "Алоқа банк"]),
    "ipak_yuli": ("Ипак йули банк", ["Ипак йули банк", "Ипак йўли банк"]),
    "turon": ("Турон банк", ["Турон банк"]),
    "orient_finans": ("Ориент Финанс банк", ["Ориент Финанс банк"]),
    "anor": ("Анор банк", ["Анор банк"]),
    "invest_finans": ("Инвест Финанс банк", ["Инвест Финанс банк"]),
    "davr": ("Давр банк", ["Давр банк"]),
    "trast": ("Траст банк", ["Траст банк", "Трастбанк"]),
    "tbc": ("Тибиси банк", ["Тибиси банк"]),
    "asia_alliance": ("Азия Альянс банк", ["Азия Альянс банк", "Азия Алянс банк", "Азия альянс банк"]),
    "hayot": ("Хаёт банк", ["Хаёт банк"]),
    "uzkdb": ("УзКДБ банк", ["УзКДБ банк", "ЎзКДБ банк"]),
    "apex": ("Апекс банк", ["Апекс банк"]),
    "tenge": ("Тенге банк", ["Тенге банк"]),
    "universal": ("Универсал банк", ["Универсал банк"]),
    "ziraat": ("Зираат банк", ["Зираат банк"]),
    "garant": ("Гарант банк", ["Савдогар банк", "Гарант банк"]),
    "avo": ("АВО банк", ["Узагроэкспортбанк", "Ўзагроэкспортбанк", "АВО банк"]),
    "octo": ("Октобанк", ["Равнак банк", "Равнақ банк", "Октобанк", "нообанк"]),
    "madad": ("Мадад инвест банк", ["Мадад инвест банк"]),
    "poytaxt": ("Пойтахт банк", ["Пойтахт банк"]),
    "uzum": ("Узум банк", ["Апельсин банк", "Банк Апельсин", "Узум банк"]),
    "saderat": ("Садерат банк", ["ДБ Банка Садерат Ирана", "ДБ банка Садерат Иран", "Садерат банк Иран",
                                 "Садерат банк", "Эрон Содерот банк"]),
    "turkiston": ("Туркистон банк", ["Туркистон банк"]),
    "hitech": ("Хай-Тек банк", ["Хай-Тек банк"]),
    "smart": ("Смарт банк", ["Смарт банк"]),
    "eurasian": ("Евразийский банк", ["Евразийский банк"]),
    "open": ("Опен банк", ["Опен банк"]),
    "yangi": ("Янги банк", ["Янги банк"]),
    "tayanch": ("Таянч микрофин банк", ["Таянч микрофин банк"]),
}
ALIAS = {raw: bid for bid, (_, raws) in BANKS.items() for raw in raws}
NAMES = {bid: name for bid, (name, _) in BANKS.items()}


def load(kind: str) -> pd.DataFrame:
    df = pd.read_csv(PROC / f"{kind}_raw.csv", parse_dates=["date"])
    df = df[df.bank_raw != "ВСЕГО"].copy()
    unknown = sorted(set(df.bank_raw) - set(ALIAS))
    if unknown:
        raise SystemExit(f"{kind}: unmapped bank names {unknown}")
    df["bank_id"] = df.bank_raw.map(ALIAS)
    return df.drop_duplicates(["bank_id", "date"], keep="last")


def build() -> pd.DataFrame:
    main = load("main")[["bank_id", "date", "assets", "loans", "capital", "deposits", "state_owned"]]
    npl = load("npl")[["bank_id", "date", "loans", "npl", "state_owned"]].rename(
        columns={"loans": "loans_npl_base", "state_owned": "state_owned_npl"})
    ld = load("ld")[["bank_id", "date", "loans_individuals", "loans_legal", "deposits_individuals", "deposits_legal"]]
    panel = main.merge(npl, on=["bank_id", "date"], how="outer").merge(ld, on=["bank_id", "date"], how="left")
    panel["state_owned"] = panel["state_owned"].fillna(panel.pop("state_owned_npl")).astype("boolean")
    panel["bank"] = panel.bank_id.map(NAMES)
    panel["npl_ratio"] = np.where(panel.loans_npl_base > 0, panel.npl / panel.loans_npl_base * 100, np.nan)
    panel = panel.sort_values(["bank_id", "date"]).reset_index(drop=True)
    first = ["bank_id", "bank", "date", "state_owned"]
    return panel[first + [c for c in panel.columns if c not in first]]


if __name__ == "__main__":
    p = build()
    p.to_csv(PROC / "panel.csv", index=False)
    print(f"panel: {len(p)} rows, {p.bank_id.nunique()} banks, {p.date.min():%Y-%m} .. {p.date.max():%Y-%m}")
    print(f"rows with NPL: {p.npl.notna().sum()}, with assets: {p.assets.notna().sum()}, "
          f"with retail split: {p.loans_individuals.notna().sum()}")
