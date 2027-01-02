#!/usr/bin/env python3
# R427 - Diagnostica dei candidati e del ribaltamento (dati trascritti da Assiomi 8).
import csv, json, sys
from pathlib import Path
from itertools import combinations

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("R427_CANDIDATI_RIBALTAMENTO_31122026.csv")
out = Path("R427_RAPPORTO_CANDIDATI.json")
with src.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f, delimiter=";"))
for r in rows:
    r["vs_tutte_n"] = int(r["vs_tutte"])
    r["preferenza_n"] = int(r["preferenza"])

by_wheel = {}
for r in rows:
    by_wheel.setdefault(r["ruota"], []).append(r)
best = []
for wheel, items in by_wheel.items():
    chosen = min(items, key=lambda x: x["vs_tutte_n"])
    best.append({
        "ruota": wheel, "preferenza": chosen["preferenza_n"],
        "terna_min_vs_tutte": chosen["terna"], "vs_tutte_min": chosen["vs_tutte_n"],
        "candidati_presenti": len(items)
    })
best.sort(key=lambda x: x["vs_tutte_min"])
pairs = []
agree = disagree = 0
for a, b in combinations(best, 2):
    if a["preferenza"] == b["preferenza"]:
        continue
    score_winner = a if a["vs_tutte_min"] < b["vs_tutte_min"] else b
    pref_winner = a if a["preferenza"] < b["preferenza"] else b
    ok = score_winner["ruota"] == pref_winner["ruota"]
    agree += int(ok); disagree += int(not ok)
    if not ok:
        pairs.append({
            "preferita": pref_winner["ruota"], "vs_tutte_preferita": pref_winner["vs_tutte_min"],
            "ruota_con_vs_minore": score_winner["ruota"], "vs_tutte_minore": score_winner["vs_tutte_min"],
            "differenza": pref_winner["vs_tutte_min"] - score_winner["vs_tutte_min"]
        })
report = {
    "motore": "R427_DIAGNOSTICA_CANDIDATI",
    "file_input": str(src),
    "righe_candidato": len(rows),
    "ruote": len(best),
    "selezione": "per ogni ruota viene preso il candidato con V.S. tutte minimo",
    "classifica_minimi_vs_tutte": best,
    "coppie_decisive": agree + disagree,
    "concordanti": agree,
    "discordanti": disagree,
    "accordo": agree / (agree + disagree) if agree + disagree else None,
    "discordanze": pairs,
    "limiti": [
        "Trascrizione dei valori visibili in Assiomi 8; verificare i valori sul documento originale.",
        "La preferenza è riportata a livello di ruota, non è un'etichetta indipendente per ogni terna.",
        "Campione di quattro ruote soltanto; risultato descrittivo, non prova una regola generale.",
        "V.S. di ruota non disponibile e non stimato."
    ]
}
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print(f"\nRapporto: {out}")
