"""Merge LLM annotations of press releases with the decisions table and test them.

Inputs: data/llm/llm_tone.csv (doc, guidance, risk_balance, evidence), data/llm/masked_mapping.json (doc -> press id)
Usage:  python src/merge_llm.py   -> data/processed/decisions_scored.csv, results/tone_tests.csv
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
LLM = ROOT / "data" / "llm"
PROC, RES = ROOT / "data" / "processed", ROOT / "results"


def main() -> None:
    mapping = json.loads((LLM / "masked_mapping.json").read_text())
    llm = pd.read_csv(LLM / "llm_tone.csv")
    llm["id"] = llm.doc.map(mapping).astype(int)
    dec = pd.read_csv(PROC / "decisions.csv").merge(llm[["id", "doc", "guidance", "risk_balance", "evidence"]], on="id", how="left")
    dec = dec.sort_values("meeting_date").reset_index(drop=True)
    dec["next_change"] = dec.change.shift(-1)
    dec.to_csv(PROC / "decisions_scored.csv", index=False)

    rows = []
    nxt = dec.dropna(subset=["next_change"])
    for name, col in [("LLM: сигнал о будущей ставке", "guidance"), ("Словарь: тон", "tone"), ("LLM: баланс рисков", "risk_balance")]:
        rho, p = stats.spearmanr(nxt[col], nxt.next_change)
        rows.append({
            "measure": name,
            "mean_same_meeting_hike": dec[dec.change > 0][col].mean(),
            "mean_same_meeting_hold": dec[dec.change == 0][col].mean(),
            "mean_same_meeting_cut": dec[dec.change < 0][col].mean(),
            "mean_before_next_hike": nxt[nxt.next_change > 0][col].mean(),
            "mean_before_next_hold": nxt[nxt.next_change == 0][col].mean(),
            "mean_before_next_cut": nxt[nxt.next_change < 0][col].mean(),
            "spearman_with_next_change": rho, "p_value": p, "n": len(nxt),
        })
    tests = pd.DataFrame(rows)
    tests.to_csv(RES / "tone_tests.csv", index=False)
    agree = stats.spearmanr(dec.guidance, dec.tone)
    print(tests.round(3).to_string(index=False))
    print(f"\nLLM guidance vs lexicon tone: Spearman {agree.statistic:.2f} (p={agree.pvalue:.3f})")
    print("guidance counts:", dec.guidance.value_counts().sort_index().to_dict())
    print(dec[dec.next_change != 0][["meeting_date", "decision", "guidance", "tone", "next_change"]].dropna().to_string(index=False))


if __name__ == "__main__":
    main()
