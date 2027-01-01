#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.9 - trasferimento del modello di ranghi fra due benchmark.

Uso:
 py R409_9_TRASFERIMENTO_BENCHMARK.py R409_4_BENCHMARK_ASU.csv R409_6_BENCHMARK_20251202.csv

Allena su un benchmark e predice l'ordinamento dell'altro, poi inverte i gruppi.
I ranghi delle caratteristiche sono calcolati separatamente nel gruppo sorgente
e in quello bersaglio. I ranghi VS del bersaglio sono usati solo per valutare.
Le sei variabili erano già state selezionate sui benchmark: test esplorativo,
non validazione indipendente della formula originale.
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

def ridge_fit_predict(X,y,Z,alpha):
    p=len(X[0]); A=[[0.0]*p for _ in range(p)]; b=[0.0]*p
    for row,t in zip(X,y):
        for i in range(p):
            b[i]+=row[i]*t
            for j in range(p): A[i][j]+=row[i]*row[j]
    for i in range(p): A[i][i]+=alpha
    beta=solve(A,b)
    return [sum(a*z for a,z in zip(beta,row)) for row in Z]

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
            z={"group":label,"terna":r["terna"],"vs":float(r["VS_AUTORE"])}
            for k in FEATURES: z[k]=float(r[k])
            out.append(z)
    if len(out)<5: raise ValueError(f"Campione insufficiente: {path} ({len(out)} righe)")
    return out

def evaluate(source,target,alpha,source_name,target_name):
    sy=ranks([r["vs"] for r in source])
    sx={k:ranks([r[k] for r in source]) for k in FEATURES}
    tx={k:ranks([r[k] for r in target]) for k in FEATURES}
    X=[[sx[k][i] for k in FEATURES] for i in range(len(source))]
    Z=[[tx[k][i] for k in FEATURES] for i in range(len(target))]
    pred=ridge_fit_predict(X,sy,Z,alpha)
    actual=ranks([r["vs"] for r in target])
    rho=corr(pred,actual)
    mae=mean(abs(a-b) for a,b in zip(pred,actual))
    q=max(1,len(target)//4)
    low_actual=set(sorted(range(len(target)),key=lambda i:actual[i])[:q])
    high_actual=set(sorted(range(len(target)),key=lambda i:actual[i],reverse=True)[:q])
    low_pred=set(sorted(range(len(target)),key=lambda i:pred[i])[:q])
    high_pred=set(sorted(range(len(target)),key=lambda i:pred[i],reverse=True)[:q])
    return {"allenato_su":source_name,"test_su":target_name,"alpha":alpha,
      "n_train":len(source),"n_test":len(target),
      "rho_ordinamento":round(rho,4) if rho is not None else None,
      "MAE_rango_0_1":round(mae,4),
      "precision_quartile_basso":round(len(low_actual&low_pred)/q,4),
      "precision_quartile_alto":round(len(high_actual&high_pred)/q,4)}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("roma_csv"); ap.add_argument("dicembre_csv")
    a=ap.parse_args()
    roma=load(a.roma_csv,"ROMA_2026")
    dic=load(a.dicembre_csv,"DICEMBRE_2025")
    results=[]
    for alpha in ALPHAS:
        results.append(evaluate(roma,dic,alpha,"ROMA_2026","DICEMBRE_2025"))
        results.append(evaluate(dic,roma,alpha,"DICEMBRE_2025","ROMA_2026"))
    report={"motore":"R409_9_TRASFERIMENTO_BENCHMARK","casi_train_roma":len(roma),
      "casi_test_dicembre":len(dic),"variabili":FEATURES,"risultati_trasferimento":results,
      "avvertenze":["I ranghi delle caratteristiche sono normalizzati separatamente nel benchmark sorgente e in quello bersaglio.",
      "I VS del gruppo bersaglio non entrano nell'addestramento: servono soltanto per misurare il risultato.",
      "Le variabili sono state selezionate osservando entrambi i benchmark; quindi il test non è indipendente.",
      "Campioni piccoli e selezionati. Un buon ordinamento non dimostra la formula V.S. originale.",
      "MAE espresso sui ranghi 0-1, non sui punti V.S."],"R408_modificato":False}
    with open("R409_9_RAPPORTO.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    with open("R409_9_TRASFERIMENTO.csv","w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]),delimiter=";");w.writeheader();w.writerows(results)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R409_9_RAPPORTO.json e R409_9_TRASFERIMENTO.csv")

if __name__=="__main__": main()
