#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.7 - analisi comparativa dei benchmark ASU R409.4 + R409.6.

Non modifica R408 e non dichiara ricostruita la formula originale.
Confronta le variabili una per volta, verifica la stabilita' del segno
fra i due benchmark e prova la calibrazione lineare fuori gruppo.

Uso:
  py R409_7_ANALISI_MULTI_BENCHMARK.py R409_4_BENCHMARK_ASU.csv R409_6_BENCHMARK_20251202.csv
"""
from __future__ import annotations
import argparse, csv, json, math
from pathlib import Path
from statistics import mean, pstdev

EXCLUDE = {"VS_AUTORE", "data", "ruota", "terna"}
def num(x):
    if x is None: return None
    s = str(x).strip()
    if not s or s.lower() in {"true","false","none","nan"}: return None
    try: return float(s.replace(",", "."))
    except ValueError: return None

def load(path, group):
    rows=[]
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if not r.get("terna") or not r.get("VS_AUTORE"): continue
            r["_group"]=group
            r["_vs"]=float(r["VS_AUTORE"])
            rows.append(r)
    if not rows: raise ValueError(f"Nessun caso valido in {path}")
    return rows

def average_ranks(vals):
    order=sorted(range(len(vals)), key=lambda i: vals[i])
    out=[0.0]*len(vals); i=0
    while i<len(order):
        j=i+1
        while j<len(order) and vals[order[j]]==vals[order[i]]: j+=1
        rank=((i+1)+j)/2.0
        for k in order[i:j]: out[k]=rank
        i=j
    return out

def corr(x,y):
    if len(x)<3 or len(set(x))<2 or len(set(y))<2: return None
    mx,my=mean(x),mean(y)
    den=math.sqrt(sum((a-mx)**2 for a in x)*sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a,b in zip(x,y))/den if den else None

def spearman(x,y):
    return corr(average_ranks(x), average_ranks(y))

def fit_predict(train_x, train_y, test_x):
    if len(train_x)<3 or len(set(train_x))<2: return [None]*len(test_x)
    mx,my=mean(train_x),mean(train_y)
    den=sum((v-mx)**2 for v in train_x)
    if not den: return [None]*len(test_x)
    slope=sum((a-mx)*(b-my) for a,b in zip(train_x,train_y))/den
    intercept=my-slope*mx
    return [intercept+slope*v for v in test_x]

def metrics(pred, actual):
    pairs=[(p,a) for p,a in zip(pred,actual) if p is not None]
    if not pairs: return {"n":0,"MAE":None,"RMSE":None,"rho":None}
    p=[x for x,_ in pairs]; a=[y for _,y in pairs]
    return {"n":len(pairs),"MAE":round(mean(abs(x-y) for x,y in pairs),2),
            "RMSE":round(math.sqrt(mean((x-y)**2 for x,y in pairs)),2),
            "rho":round(spearman(p,a),4) if spearman(p,a) is not None else None}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("roma_csv")
    ap.add_argument("dicembre_csv")
    ap.add_argument("--prefix",default="R409_7")
    a=ap.parse_args()
    g1=load(a.roma_csv,"ROMA_2026")
    g2=load(a.dicembre_csv,"DICEMBRE_2025")
    rows=g1+g2
    # Keep only numeric fields present and populated in both groups.
    candidates=set(rows[0])-EXCLUDE-{"_group","_vs"}
    features=[]
    for k in sorted(candidates):
        if all(num(r.get(k)) is not None for r in rows):
            vals=[num(r[k]) for r in rows]
            if len(set(vals))>1: features.append(k)
    report=[]
    for f in features:
        vals={g:[num(r[f]) for r in rows if r["_group"]==g] for g in ("ROMA_2026","DICEMBRE_2025")}
        ys={g:[r["_vs"] for r in rows if r["_group"]==g] for g in vals}
        r1=spearman(vals["ROMA_2026"],ys["ROMA_2026"])
        r2=spearman(vals["DICEMBRE_2025"],ys["DICEMBRE_2025"])
        all_r=spearman([num(r[f]) for r in rows],[r["_vs"] for r in rows])
        # Cross-group linear calibration: train on one date, test on the other.
        p12=fit_predict(vals["ROMA_2026"],ys["ROMA_2026"],vals["DICEMBRE_2025"])
        p21=fit_predict(vals["DICEMBRE_2025"],ys["DICEMBRE_2025"],vals["ROMA_2026"])
        m12=metrics(p12,ys["DICEMBRE_2025"]); m21=metrics(p21,ys["ROMA_2026"])
        stable=(r1 is not None and r2 is not None and r1*r2>0)
        report.append({"variabile":f,"rho_roma":r1,"rho_dicembre":r2,"rho_34":all_r,
                       "segno_stabile":stable,"MAE_test_dicembre":m12["MAE"],
                       "rho_test_dicembre":m12["rho"],"MAE_test_roma":m21["MAE"],
                       "rho_test_roma":m21["rho"]})
    report.sort(key=lambda z: (not z["segno_stabile"],
                               -min(abs(z["rho_roma"] or 0),abs(z["rho_dicembre"] or 0)),
                               -abs(z["rho_34"] or 0)))
    # Summary is deliberately descriptive: no feature selection is used to claim accuracy.
    outcsv=a.prefix+"_VARIABILI.csv"
    fields=["variabile","rho_roma","rho_dicembre","rho_34","segno_stabile",
            "MAE_test_dicembre","rho_test_dicembre","MAE_test_roma","rho_test_roma"]
    with open(outcsv,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=";");w.writeheader()
        for r in report: w.writerow(r)
    # Dataset-level baselines and overlap check.
    keys={}
    for r in rows:
        key=(r["_group"],r.get("ruota",""),r.get("data",""),r["terna"])
        keys[key]=r["_vs"]
    stable=[r for r in report if r["segno_stabile"]]
    summary={
      "motore":"R409_7_ANALISI_MULTI_BENCHMARK",
      "casi_roma_2026":len(g1),"casi_dicembre_2025":len(g2),"casi_totali":len(rows),
      "variabili_numeriche_analizzate":len(report),
      "variabili_con_segno_stabile":len(stable),
      "migliori_variabili_stabili":report[:12],
      "nota":"rho e correlazioni esplorative. MAE fuori gruppo calibra una singola variabile con regressione lineare addestrata sull'altro benchmark; non e' una formula V.S. e non va interpretato come accuratezza generalizzabile.",
      "output_variabili":outcsv,
      "R408_modificato":False
    }
    outjson=a.prefix+"_RAPPORTO.json"
    Path(outjson).write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    print("Creati:",outcsv,"e",outjson)

if __name__=="__main__":
    main()
