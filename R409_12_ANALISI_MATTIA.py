#!/usr/bin/env python3
# R409.12 - Analisi omogenea delle sei feature sul benchmark Mattia.
# Non modifica R408 e non mescola VS_MATTIA con VS_ASU.
import argparse, csv, json, math, sys
from collections import defaultdict

FEATURES = [
    "PESO_RUOTA", "T_base_6", "T_blocchi7_2",
    "S_base_6", "T_blocchi7_3", "E18_SELF_2"
]

def rank(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        r = (i + 1 + j) / 2.0
        for k in order[i:j]:
            out[k] = r
        i = j
    return out

def corr(x, y):
    if len(x) < 3:
        return None
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx)/len(rx), sum(ry)/len(ry)
    a = sum((v-mx)**2 for v in rx)
    b = sum((v-my)**2 for v in ry)
    if a == 0 or b == 0:
        return None
    return sum((u-mx)*(v-my) for u,v in zip(rx,ry)) / math.sqrt(a*b)

def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";")) if ";" in f.readline() else read_comma(path)

def read_comma(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def num(row, key):
    try:
        v = row.get(key, "")
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None

def main():
    ap = argparse.ArgumentParser(description="Correlazioni Spearman R409.11 per gruppo Mattia")
    ap.add_argument("csv", help="R409_11_FEATURE_MATTIA.csv")
    ap.add_argument("-o", "--output", default="R409_12_ANALISI_MATTIA.csv")
    args = ap.parse_args()
    with open(args.csv, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(args.csv, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=delim))
    if not rows:
        raise SystemExit("CSV vuoto")
    label = "VS_MATTIA"
    required = ["ruota", "data", "terna", label] + FEATURES
    missing = [k for k in required if k not in rows[0]]
    if missing:
        raise SystemExit("Colonne mancanti: " + ", ".join(missing))
    groups = defaultdict(list)
    for r in rows:
        groups[(r["ruota"].strip(), r["data"].strip())].append(r)
    results = []
    for (wheel, date), rs in sorted(groups.items()):
        for feat in FEATURES:
            pairs = [(num(r, feat), num(r, label)) for r in rs]
            pairs = [(x,y) for x,y in pairs if x is not None and y is not None]
            results.append({
                "ambito": "GRUPPO", "gruppo": wheel + " " + date,
                "feature": feat, "n": len(pairs),
                "spearman": corr([p[0] for p in pairs], [p[1] for p in pairs])
            })
    for feat in FEATURES:
        pairs = [(num(r, feat), num(r, label)) for r in rows]
        pairs = [(x,y) for x,y in pairs if x is not None and y is not None]
        results.append({"ambito":"TOTALE_GREZZO","gruppo":"TUTTI",
                        "feature":feat,"n":len(pairs),
                        "spearman":corr([p[0] for p in pairs],[p[1] for p in pairs])})
        # Correlazione dopo centratura per gruppo: rimuove le differenze medie
        # tra ruote/date e misura l'associazione dentro i quattro gruppi.
        gx, gy = [], []
        for rs in groups.values():
            pp = [(num(r,feat),num(r,label)) for r in rs]
            pp = [(x,y) for x,y in pp if x is not None and y is not None]
            if not pp: continue
            ax = sum(x for x,y in pp)/len(pp)
            ay = sum(y for x,y in pp)/len(pp)
            gx.extend(x-ax for x,y in pp)
            gy.extend(y-ay for x,y in pp)
        results.append({"ambito":"CENTRATO_PER_GRUPPO","gruppo":"TUTTI",
                        "feature":feat,"n":len(gx),"spearman":corr(gx,gy)})
    with open(args.output,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["ambito","gruppo","feature","n","spearman"],delimiter=";")
        w.writeheader()
        for r in results:
            out_row = dict(r)
            if out_row["spearman"] is not None:
                out_row["spearman"] = f'{float(out_row["spearman"]):.6f}'
            else:
                out_row["spearman"] = ""
            w.writerow(out_row)
    print(json.dumps({
        "motore":"R409_12_ANALISI_MATTIA",
        "casi":len(rows),"gruppi":len(groups),
        "feature_analizzate":FEATURES,"output":args.output,
        "nota":"Spearman per ciascun gruppo, totale grezzo e totale centrato per gruppo. Analisi esplorativa, non formula V.S."
    },ensure_ascii=False,indent=2))
    print("\nRISULTATI (Spearman):")
    for r in results:
        if r["spearman"] is not None:
            print(f'{r["ambito"]:22s} {r["gruppo"]:18s} {r["feature"]:16s} n={r["n"]:2d} rho={r["spearman"]:+.4f}')

if __name__ == "__main__":
    main()
