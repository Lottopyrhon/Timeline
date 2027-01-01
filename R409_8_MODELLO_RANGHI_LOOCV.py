#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.8 - verifica multivariata prudente su ranghi, con LOOCV separata per benchmark.

Uso:
 py R409_8_MODELLO_RANGHI_LOOCV.py R409_4_BENCHMARK_ASU.csv R409_6_BENCHMARK_20251202.csv

Il modello usa sei variabili fissate prima del test. Confronta ranghi all'interno
ciascun benchmark, così non confonde scale VS diverse. La LOOCV è interna ai due
campioni e NON costituisce validazione esterna indipendente.
"""
import argparse, csv, json, math
from statistics import mean

FEATURES = ["PESO_RUOTA","T_base_6","T_blocchi7_2","S_base_6","T_blocchi7_3","E18_SELF_2"]
ALPHAS = [0.1, 1.0, 10.0, 100.0]

def ranks(v):
    order=sorted(range(len(v)),key=lambda i:v[i]); out=[0.0]*len(v); i=0
    while i<len(order):
        j=i+1
        while j<len(order) and v[order[j]]==v[order[i]]: j+=1
        r=((i+1)+j)/2
        for k in order[i:j]: out[k]=r
        i=j
    n=len(v)
    return [(x-1)/(n-1) if n>1 else 0.5 for x in out]

def solve(A,b):
    n=len(b); M=[list(map(float,A[i]))+[float(b[i])] for i in range(n)]
    for c in range(n):
        p=max(range(c,n),key=lambda r:abs(M[r][c]))
        if abs(M[p][c])<1e-12: return [0.0]*n
        M[c],M[p]=M[p],M[c]; q=M[c][c]
        for j in range(c,n+1): M[c][j]/=q
        for r in range(n):
            if r==c: continue
            q=M[r][c]
            for j in range(c,n+1): M[r][j]-=q*M[c][j]
    return [M[i][n] for i in range(n)]

def ridge_predict(X,y,x,alpha):
    p=len(X[0]); A=[[0.0]*p for _ in range(p)]; b=[0.0]*p
    for row,t in zip(X,y):
        for i in range(p):
            b[i]+=row[i]*t
            for j in range(p): A[i][j]+=row[i]*row[j]
    for i in range(p): A[i][i]+=alpha
    beta=solve(A,b)
    return sum(a*z for a,z in zip(beta,x))

def corr(x,y):
    mx,my=mean(x),mean(y)
    dx=[z-mx for z in x]; dy=[z-my for z in y]
    den=math.sqrt(sum(z*z for z in dx)*sum(z*z for z in dy))
    return sum(a*b for a,b in zip(dx,dy))/den if den else None

def load(path,label):
    out=[]
    with open(path,encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter=";"):
            if not r.get("terna") or not r.get("VS_AUTORE"): continue
            try:
                z={"group":label,"terna":r["terna"],"ruota":r.get("ruota",""),
                   "vs":float(r["VS_AUTORE"])}
                for k in FEATURES: z[k]=float(r[k])
                out.append(z)
            except (ValueError,KeyError): raise ValueError(f"Campo mancante/non numerico {path}: {r.get('terna')}")
    return out

def evaluate(rows,alpha):
    n=len(rows); ys=ranks([r["vs"] for r in rows])
    cols={k:ranks([r[k] for r in rows]) for k in FEATURES}
    X=[[cols[k][i] for k in FEATURES] for i in range(n)]
    pred=[]
    for hold in range(n):
        train=[i for i in range(n) if i!=hold]
        pred.append(ridge_predict([X[i] for i in train],[ys[i] for i in train],X[hold],alpha))
    rho=corr(pred,ys)
    mae=mean(abs(a-b) for a,b in zip(pred,ys))
    # Top/bottom quartile classification, based on predicted and actual within-group ranks.
    q=max(1,n//4)
    actual_low=set(sorted(range(n),key=lambda i:ys[i])[:q])
    actual_high=set(sorted(range(n),key=lambda i:ys[i],reverse=True)[:q])
    pred_low=set(sorted(range(n),key=lambda i:pred[i])[:q])
    pred_high=set(sorted(range(n),key=lambda i:pred[i],reverse=True)[:q])
    return {"n":n,"rho_spearman_approssimata":round(rho,4) if rho is not None else None,
            "MAE_rango_0_1":round(mae,4),
            "precision_quartile_basso":round(len(actual_low&pred_low)/q,4),
            "precision_quartile_alto":round(len(actual_high&pred_high)/q,4)}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("roma_csv"); ap.add_argument("dicembre_csv")
    a=ap.parse_args()
    groups=[("ROMA_2026",load(a.roma_csv,"ROMA_2026")),
            ("DICEMBRE_2025",load(a.dicembre_csv,"DICEMBRE_2025"))]
    results=[]
    for name,rows in groups:
        for alpha in ALPHAS:
            results.append({"gruppo":name,"alpha":alpha,**evaluate(rows,alpha)})
    best={}
    for name,_ in groups:
        candidates=[r for r in results if r["gruppo"]==name]
        best[name]=max(candidates,key=lambda r:(r["rho_spearman_approssimata"] or -2,-r["MAE_rango_0_1"]))
    report={"motore":"R409_8_MODELLO_RANGHI_LOOCV","casi_totali":sum(len(r) for _,r in groups),
      "variabili_usate":FEATURES,"risultati_LOOCV":results,"miglior_alpha_per_gruppo":best,
      "avvertenze":["I ranghi sono calcolati separatamente all'interno di ciascun benchmark.",
      "LOOCV interna: ogni caso viene previsto senza usarlo nel fit, ma le variabili sono state selezionate osservando questi benchmark.",
      "Campioni piccoli e selezionati; risultati esplorativi, non prova della formula originale né garanzia di generalizzazione.",
      "MAE espresso sulla scala dei ranghi 0-1, non sui punti V.S."],"R408_modificato":False}
    with open("R409_8_RAPPORTO.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    with open("R409_8_LOOCV.csv","w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]),delimiter=";");w.writeheader();w.writerows(results)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R409_8_RAPPORTO.json e R409_8_LOOCV.csv")

if __name__=="__main__": main()
