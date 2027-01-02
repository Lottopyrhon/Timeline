#!/usr/bin/env python3
# R426 - audit incrociato V.S. ruota, V.S. tutte e preferenza.
# Non stima valori mancanti e non modifica il classificatore R422.

import csv
import json
import sys
from itertools import combinations
from pathlib import Path

INPUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("R425_DATI_RIBALTAMENTO_31122026.csv")
OUTPUT = Path("R426_RAPPORTO_INCROCIO.json")

def num(value):
    value = (value or "").strip().replace(",", ".")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None

def pair_audit(rows, metric):
    usable = [r for r in rows if r["preferenza"] is not None and r[metric] is not None]
    concordant = discordant = ties = 0
    details = []
    for a, b in combinations(usable, 2):
        if a["preferenza"] == b["preferenza"] or a[metric] == b[metric]:
            ties += 1
            continue
        # Un numero di preferenza più basso è migliore; un V.S. più basso è migliore.
        pref_winner = a if a["preferenza"] < b["preferenza"] else b
        score_winner = a if a[metric] < b[metric] else b
        if pref_winner["ruota"] == score_winner["ruota"]:
            concordant += 1
        else:
            discordant += 1
            details.append({
                "preferita": pref_winner["ruota"],
                "preferenza": pref_winner["preferenza"],
                "ruota_con_vs_minore": score_winner["ruota"],
                "vs_minore": score_winner[metric],
                "vs_altra": pref_winner[metric]
            })
    decided = concordant + discordant
    return {
        "ruote_utilizzabili": len(usable),
        "coppie_decisive": decided,
        "concordanti": concordant,
        "discordanti": discordant,
        "pari_o_ex_aequo": ties,
        "accordo": concordant / decided if decided else None,
        "discordanze": details
    }

def main():
    if not INPUT.exists():
        raise SystemExit(f"File non trovato: {INPUT}")
    with INPUT.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=";\t,")
        raw = list(csv.DictReader(f, dialect=dialect))

    rows = []
    for x in raw:
        rows.append({
            "data": (x.get("data") or "").strip(),
            "ruota": (x.get("ruota") or "").strip().upper(),
            "terna": (x.get("terna") or "").strip(),
            "vs_ruota": num(x.get("vs_ruota")),
            "vs_tutte": num(x.get("vs_tutte")),
            "preferenza": num(x.get("preferenza")),
            "fonte": (x.get("fonte") or "").strip()
        })

    seen = {}
    duplicates = []
    for r in rows:
        if r["ruota"] in seen:
            duplicates.append(r["ruota"])
        seen[r["ruota"]] = True

    missing_vs_ruota = [r["ruota"] for r in rows if r["vs_ruota"] is None]
    missing_vs_tutte = [r["ruota"] for r in rows if r["vs_tutte"] is None]
    missing_preference = [r["ruota"] for r in rows if r["preferenza"] is None]

    report = {
        "motore": "R426_AUDIT_INCROCIO",
        "file_input": str(INPUT),
        "righe": len(rows),
        "ruote_duplicate": sorted(set(duplicates)),
        "campi_mancanti": {
            "vs_ruota": missing_vs_ruota,
            "vs_tutte": missing_vs_tutte,
            "preferenza": missing_preference
        },
        "confronti": {
            "vs_ruota_preferenza": pair_audit(rows, "vs_ruota"),
            "vs_tutte_preferenza": pair_audit(rows, "vs_tutte")
        },
        "valutazione": (
            "Dati sufficienti per un confronto descrittivo; non costituiscono prova di una formula generale."
            if len([r for r in rows if r["vs_ruota"] is not None and r["preferenza"] is not None]) >= 3
            else "V.S. di ruota mancanti: impossibile verificare se spiegano il ribaltamento. Inserire i valori originali nella colonna vs_ruota e rilanciare."
        ),
        "limiti": [
            "I valori mancanti non vengono stimati o sostituiti.",
            "Il V.S. più basso è considerato migliore solo per confrontare l'ordine osservato.",
            "Con pochi casi l'accordo è descrittivo e non dimostra una regola generale.",
            "Nessuna modifica viene apportata a R408 o R422."
        ]
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nRapporto completo: {OUTPUT}")

if __name__ == "__main__":
    main()
