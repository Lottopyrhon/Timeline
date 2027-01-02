#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R409.17 - audit di robustezza dei risultati R409.16.
Legge il CSV dettagliato prodotto da R409.16 e confronta i modelli su:
- media macro delle accuratezze dei gruppi;
- peggior gruppo;
- deviazione standard tra gruppi;
- ampiezza max-min;
- differenza appaiata rispetto a SEI_FEATURE alpha=1.
Non riaddestra modelli e non modifica R408. Le 4 date/ruote non sono un campione
sufficiente per una conclusione generale; le coppie all'interno di un gruppo
non sono osservazioni indipendenti.
Uso: py R409_17_ROBUSTEZZA_MATTIA.py R409_16_ABLATION_STABILITY.csv
"""
import argparse, csv, json, math
from collections import defaultdict

def fnum(x):
    try:
        return float(str(x).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None

def main():
    ap = argparse.ArgumentParser(description="R409.17 robustezza per gruppo")
    ap.add_argument("csv")
    ap.add_argument("-o", "--output", default="R409_17_ROBUSTEZZA_MATTIA.csv")
    args = ap.parse_args()
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=delim))
    details = [r for r in rows if r.get("tipo", "").strip() == "DETTAGLIO"]
    if not details:
        raise SystemExit("Nessuna riga DETTAGLIO: serve il CSV completo di R409.16.")
    by = defaultdict(dict)
    for r in details:
        acc = fnum(r.get("accuratezza_pairwise"))
        if acc is None:
            continue
        key = (r["modello"].strip(), fnum(r["alpha"]))
        by[key][r["gruppo"].strip()] = acc
    baseline_key = ("SEI_FEATURE", 1.0)
    baseline = by.get(baseline_key)
    out = []
    for (model, alpha), vals in sorted(by.items()):
        xs = list(vals.values())
        mean = sum(xs) / len(xs)
        sd = math.sqrt(sum((x-mean)**2 for x in xs) / len(xs))
        worst = min(xs)
        best = max(xs)
        paired = []
        if baseline:
            for group, value in vals.items():
                if group in baseline and (model, alpha) != baseline_key:
                    paired.append(value - baseline[group])
        out.append({
            "modello": model, "alpha": alpha, "n_gruppi": len(xs),
            "media_macro": mean, "peggior_gruppo": worst,
            "miglior_gruppo": best, "dev_std_gruppi": sd,
            "range_gruppi": best-worst,
            "delta_medio_vs_SEI_FEATURE_a1": sum(paired)/len(paired) if paired else "",
            "gruppi_migliorati_vs_baseline": sum(x > 0 for x in paired),
            "gruppi_peggiorati_vs_baseline": sum(x < 0 for x in paired),
            "gruppi_pari_vs_baseline": sum(x == 0 for x in paired),
            "accuratezze_per_gruppo": json.dumps(vals, ensure_ascii=False, sort_keys=True)
        })
    # Priorita' alla media, poi al peggior gruppo e infine alla stabilita'.
    out.sort(key=lambda r: (r["media_macro"], r["peggior_gruppo"], -r["dev_std_gruppi"]), reverse=True)
    fields = list(out[0].keys())
    with open(args.output, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        w.writeheader()
        w.writerows(out)
    print(json.dumps({
        "motore": "R409_17_ROBUSTEZZA_MATTIA",
        "righe_dettaglio": len(details),
        "configurazioni": len(out),
        "gruppi": sorted({g for v in by.values() for g in v}),
        "baseline_delta": "SEI_FEATURE alpha=1",
        "output": args.output,
        "nota": "Statistiche descrittive su quattro gruppi; non prova generalizzazione né formula V.S."
    }, ensure_ascii=False, indent=2))
    print("\nCLASSIFICA ROBUSTEZZA (media macro, peggior gruppo, variabilita')")
    for r in out:
        print(f'{r["modello"]:25s} a={r["alpha"]:5.1f} '
              f'media={r["media_macro"]:.3f} min={r["peggior_gruppo"]:.3f} '
              f'max={r["miglior_gruppo"]:.3f} sd={r["dev_std_gruppi"]:.3f} '
              f'delta_vs_full_a1={r["delta_medio_vs_SEI_FEATURE_a1"] if r["delta_medio_vs_SEI_FEATURE_a1"] != "" else "n/a"}')
if __name__ == "__main__":
    main()
