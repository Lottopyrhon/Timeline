#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R430 - analisi dell'universo completo e verifica retrospettiva dei candidati.
Input:
  R421_CLASSIFICHE_26112026.csv (860 terne per ruota, DIM6 e DIM7)
  R427_CANDIDATI_RIBALTAMENTO_31122026.csv (candidati pubblicati del 31/12)
Produce:
  R430_RAPPORTO_UNIVERSO_COMPLETO_26112026.txt
  R430_RANK_RETROSPETTIVO_CANDIDATI.csv

ATTENZIONE:
- R421 è del 26/11/2026, R427 del 31/12/2026: il confronto è retrospettivo
  tra date diverse e NON dimostra la preferenza del 31/12.
- L'ordine R421 è ordine_stimato, non V.S. originale.
- I candidati R427 sono un sottoinsieme selezionato, non un campione casuale.
"""
import argparse, csv
from collections import Counter, defaultdict
from pathlib import Path

WHEELS = ("MI", "BA", "TO", "FI")

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def pairs(terna):
    n = [int(x) for x in terna.split("-")]
    return (f"{n[0]:02d}-{n[1]:02d}", f"{n[0]:02d}-{n[2]:02d}", f"{n[1]:02d}-{n[2]:02d}")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--classifiche", default="R421_CLASSIFICHE_26112026.csv")
    ap.add_argument("--candidati", default="R427_CANDIDATI_RIBALTAMENTO_31122026.csv")
    ap.add_argument("--output", default="R430_RAPPORTO_UNIVERSO_COMPLETO_26112026.txt")
    ap.add_argument("--csv", default="R430_RANK_RETROSPETTIVO_CANDIDATI.csv")
    a = ap.parse_args()
    base = Path(__file__).resolve().parent
    full = read_csv(base / a.classifiche)
    candidates = read_csv(base / a.candidati)

    grouped = defaultdict(list)
    for r in full:
        if r["ruota"] in WHEELS:
            grouped[(r["ruota"], r["dimensione"])].append(r)

    report = [
        "R430 - UNIVERSO COMPLETO / CONTROLLO RETROSPETTIVO",
        "Classifiche complete: 26/11/2026 | Candidati: 31/12/2026",
        "=" * 68,
    ]
    retro = []
    for wheel in WHEELS:
        report.append(f"\nRUOTA {wheel}")
        for dim in ("6", "7"):
            rows = sorted(grouped.get((wheel, dim), []), key=lambda x: int(x["posizione"]))
            if len(rows) != 860:
                report.append(f" DIM{dim}: ERRORE, righe={len(rows)} (attese 860)")
                continue
            report.append(f" DIM{dim}: {len(rows)} terne complete")
            for depth in (20, 50, 100):
                subset = rows[:depth]
                nums, prs = Counter(), Counter()
                for r in subset:
                    ns = [int(x) for x in r["terna"].split("-")]
                    nums.update(ns)
                    prs.update(pairs(r["terna"]))
                topn = ", ".join(f"{k:02d}({v})" for k,v in nums.most_common(8))
                topp = ", ".join(f"{k}({v})" for k,v in prs.most_common(8))
                report.append(f"  TOP {depth}: numeri ricorrenti: {topn}")
                report.append(f"  TOP {depth}: ambi ricorrenti: {topp}")
        # Candidate ranks in earlier complete rankings
        for c in candidates:
            if c["ruota"] != wheel:
                continue
            rec = {"data_candidato": c["data"], "ruota": wheel, "terna": c["terna"],
                   "vs_tutte_31_12": c.get("vs_tutte",""), "preferenza_31_12": c.get("preferenza","")}
            for dim in ("6", "7"):
                hit = next((r for r in grouped.get((wheel, dim), []) if r["terna"] == c["terna"]), None)
                rec[f"posizione_R421_DIM{dim}"] = hit["posizione"] if hit else "ASSENTE"
            retro.append(rec)

    report += [
        "\nINTERPRETAZIONE E LIMITI",
        "- L'analisi dei TOP 20/50/100 usa l'intera classifica R421, non le sole 19 candidate.",
        "- I numeri/ambi ricorrenti descrivono la concentrazione dell'ordinamento sperimentale.",
        "- Il controllo delle candidate R427 nelle classifiche R421 misura solo la loro posizione",
        "  retrospettiva al 26/11; non è una validazione del ranking/preferenza del 31/12.",
        "- Per verificare la preferenza del 31/12 servono le classifiche complete R422 del 31/12",
        "  per MI, BA, TO e FI, con ruota/data conservate nei metadati.",
        "- Nessun risultato qui ricostruisce il V.S. originale o prova una regola causale.",
    ]
    (base / a.output).write_text("\n".join(report) + "\n", encoding="utf-8")
    fields = ["data_candidato","ruota","terna","vs_tutte_31_12","preferenza_31_12",
              "posizione_R421_DIM6","posizione_R421_DIM7"]
    with (base / a.csv).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        w.writeheader()
        w.writerows(retro)
    print("\n".join(report))
    print(f"\nCreati: {a.output} e {a.csv} ({len(retro)} righe retrospettive)")

if __name__ == "__main__":
    main()
