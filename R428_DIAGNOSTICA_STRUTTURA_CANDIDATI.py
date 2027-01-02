#!/usr/bin/env python3
# R428 - Diagnostica strutturale dei candidati pubblicati.
# Non addestra un predittore: la preferenza è disponibile solo a livello di ruota.
import csv, json, sys
from pathlib import Path
from collections import Counter
from itertools import combinations
from statistics import median

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("R427_CANDIDATI_RIBALTAMENTO_31122026.csv")
out = Path("R428_RAPPORTO_STRUTTURA_CANDIDATI.json")
with src.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f, delimiter=";"))

required = {"ruota", "terna", "vs_tutte", "preferenza"}
missing = required - set(rows[0] if rows else [])
if missing:
    raise SystemExit("Colonne mancanti: " + ", ".join(sorted(missing)))

data = []
for r in rows:
    nums = tuple(sorted(int(x) for x in r["terna"].replace(".", "-").split("-")))
    if len(nums) != 3 or len(set(nums)) != 3 or any(n < 1 or n > 90 for n in nums):
        raise SystemExit("Terna non valida: " + r["terna"])
    data.append({
        "ruota": r["ruota"], "terna": "-".join(f"{n:02d}" for n in nums),
        "vs_tutte": int(r["vs_tutte"]), "preferenza": int(r["preferenza"]),
        "numeri": nums, "somma": sum(nums),
        "pari": sum(n % 2 == 0 for n in nums),
        "consecutivi": sum(1 for a,b in zip(nums, nums[1:]) if b == a+1),
        "ampiezza": nums[-1] - nums[0]
    })

by = {}
for r in data:
    by.setdefault(r["ruota"], []).append(r)

wheel_summary = []
for wheel, items in by.items():
    items.sort(key=lambda x: x["vs_tutte"])
    vals = [x["vs_tutte"] for x in items]
    best = items[0]
    wheel_summary.append({
        "ruota": wheel, "preferenza": items[0]["preferenza"],
        "candidati": len(items), "terna_minima": best["terna"],
        "vs_minimo": best["vs_tutte"], "vs_secondo": vals[1] if len(vals)>1 else None,
        "scarto_primo_secondo": vals[1]-vals[0] if len(vals)>1 else None,
        "mediana_vs": median(vals), "intervallo_vs": max(vals)-min(vals),
        "somma_terna_minima": best["somma"], "pari_terna_minima": best["pari"],
        "consecutivi_terna_minima": best["consecutivi"],
        "ampiezza_terna_minima": best["ampiezza"]
    })
wheel_summary.sort(key=lambda x: x["preferenza"])

num_count = Counter(n for r in data for n in r["numeri"])
pair_count = Counter(p for r in data for p in combinations(r["numeri"], 2))
number_rows = [{"numero": n, "presenze": c} for n,c in sorted(num_count.items(), key=lambda x:(-x[1],x[0]))]
pair_rows = [{"ambo": f"{a:02d}-{b:02d}", "presenze": c} for (a,b),c in sorted(pair_count.items(), key=lambda x:(-x[1],x[0])) if c > 1]

within = {}
for wheel, items in by.items():
    s = sorted(items, key=lambda x:x["vs_tutte"])
    within[wheel] = [{
        "posizione_vs_nella_ruota": i+1, "terna": x["terna"],
        "vs_tutte": x["vs_tutte"], "somma": x["somma"],
        "pari": x["pari"], "consecutivi": x["consecutivi"],
        "ampiezza": x["ampiezza"]
    } for i,x in enumerate(s)]

report = {
    "motore": "R428_DIAGNOSTICA_STRUTTURA_CANDIDATI",
    "file_input": str(src), "righe": len(data), "ruote": len(by),
    "sintesi_per_ruota_in_ordine_preferenza": wheel_summary,
    "classifica_candidati_per_ruota": within,
    "numeri_piu_ricorrenti": number_rows,
    "ambi_ricorrenti_in_piu_terne": pair_rows,
    "limiti": [
        "La preferenza è nota soltanto a livello di ruota, non per ogni terna.",
        "I candidati sono un sottoinsieme selezionato e non tutte le 860 terne.",
        "Le caratteristiche numeriche sono descrittive: non dimostrano la regola di ribaltamento.",
        "Quattro ruote non bastano per stimare una relazione generalizzabile."
    ]
}
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print("\\nRapporto scritto in:", out)
