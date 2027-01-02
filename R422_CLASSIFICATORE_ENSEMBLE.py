#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R422 - classificatore ensemble Timeline, deploy sperimentale.
Calcola le feature R409.11 in modo identico, addestra due Ridge congelati
sui 40 riferimenti benchmark_mattia_40.csv e media le predizioni 50/50.
NON calcola il V.S. originale. Il punteggio è un ordinamento sperimentale.
Uso:
 py R422_CLASSIFICATORE_ENSEMBLE.py "Estrazionales lotto.txt" --ruota BA --data 02/01/2027 --dim 7
"""
import argparse, csv, json, math
from pathlib import Path
from collections import defaultdict
import timeline_r
from eventi import misura_eventi_ruota

FEATURES = ["PESO_RUOTA","T_base_6","T_blocchi7_2","S_base_6","T_blocchi7_3","E18_SELF_2"]
M1 = [x for x in FEATURES if x != "S_base_6"]
M2 = [x for x in FEATURES if x != "T_blocchi7_2"]
ALPHA1, ALPHA2 = 1.0, 10.0

def read_csv(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        sample=f.read(8192)
    delim=";" if sample.count(";")>=sample.count(",") else ","
    with open(path,encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=delim))

def dim07_blocchi7(rows, terna, finestre, fase=0):
    rev=[set(nums) for _,nums in reversed(rows)]
    gruppo=set(terna); hits=[len(nums & gruppo) for nums in rev]
    s=[]; t=[]
    for blocchi in finestre:
        fine=min(len(rev),fase+blocchi*7); coperti=0
        for pos in range(fase,fine,7):
            if any(hits[pos:min(pos+7,fine)]): coperti+=1
        s.append(coperti); t.append(sum(hits[fase:fine]))
    return s,t

def feature_rows(dati, wheel, date, ternas):
    rows=[r for r in dati[wheel] if r[0]<=date]
    if not rows or rows[-1][0]!=date:
        raise ValueError(f"Data assente/inattiva: {wheel} {date}")
    rev,prof=timeline_r.profili(rows,7); fin=timeline_r.FINESTRE[7]
    out=[]
    for terna in ternas:
        sb,tb,p=timeline_r.misura(terna,rev,prof,fin,7)
        s7,t7=dim07_blocchi7(rows,terna,fin)
        ev=misura_eventi_ruota(rows,terna)
        out.append({
            "PESO_RUOTA":sum(p) if all(x is not None for x in p) else None,
            "T_base_6":tb[5], "T_blocchi7_2":t7[1],
            "S_base_6":sb[5], "T_blocchi7_3":t7[2],
            "E18_SELF_2":ev["E18_SELF_2"],
        })
    return out

def num(row,key):
    try:return float(str(row.get(key,"")).strip().replace(",","."))
    except (TypeError,ValueError):return None

def ranks(values):
    order=sorted(range(len(values)),key=lambda i:values[i])
    out=[0.0]*len(values); i=0
    while i<len(order):
        j=i+1
        while j<len(order) and values[order[j]]==values[order[i]]:j+=1
        r=((i+1)+j)/2.0
        for k in range(i,j):out[order[k]]=r
        i=j
    return out

def solve(A,b):
    n=len(b); m=[list(A[i])+[b[i]] for i in range(n)]
    for c in range(n):
        p=max(range(c,n),key=lambda r:abs(m[r][c]))
        if abs(m[p][c])<1e-12:raise ValueError("Matrice Ridge singolare")
        m[c],m[p]=m[p],m[c]; q=m[c][c]
        for j in range(c,n+1):m[c][j]/=q
        for r in range(n):
            if r==c:continue
            q=m[r][c]
            for j in range(c,n+1):m[r][j]-=q*m[c][j]
    return [m[i][n] for i in range(n)]

def fit_predict(train_x,train_y,test_x,feats,alpha):
    raw=[[num(r,f) for f in feats] for r in train_x]
    test=[[num(r,f) for f in feats] for r in test_x]
    if any(v is None for row in raw+test for v in row):raise ValueError("Feature mancante")
    means=[];scales=[]
    for col in zip(*raw):
        mu=sum(col)/len(col); sd=math.sqrt(sum((v-mu)**2 for v in col)/len(col))
        means.append(mu);scales.append(sd if sd>1e-12 else 1.0)
    X=[[(v-means[j])/scales[j] for j,v in enumerate(row)] for row in raw]
    ym=sum(train_y)/len(train_y); ys=math.sqrt(sum((v-ym)**2 for v in train_y)/len(train_y)) or 1.0
    y=[(v-ym)/ys for v in train_y]
    p=len(feats)+1; A=[[0.0]*p for _ in range(p)]; b=[0.0]*p
    for x,t in zip(X,y):
        z=[1.0]+x
        for a in range(p):
            b[a]+=z[a]*t
            for c in range(p):A[a][c]+=z[a]*z[c]
    for j in range(1,p):A[j][j]+=alpha
    beta=solve(A,b); pred=[]
    for row in test:
        z=[1.0]+[(v-means[j])/scales[j] for j,v in enumerate(row)]
        pred.append(sum(a*v for a,v in zip(beta,z)))
    return pred

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivio")
    ap.add_argument("--benchmark",default="benchmark_mattia_40.csv")
    ap.add_argument("--ruota",required=True)
    ap.add_argument("--data",required=True)
    ap.add_argument("--dim",type=int,choices=(6,7),default=7)
    ap.add_argument("--popolazione",choices=("860","completa"),default="860")
    ap.add_argument("--output",default="R422_CLASSIFICA_ENSEMBLE.csv")
    a=ap.parse_args()
    base=Path(__file__).resolve().parent
    bench=Path(a.benchmark); bench=bench if bench.is_absolute() else base/bench
    if not bench.is_file():raise FileNotFoundError("Benchmark non trovato: "+str(bench))
    dati,sha=timeline_r.carica(a.archivio)
    refs=read_csv(bench)
    if len(refs)!=40:raise ValueError(f"Attesi 40 riferimenti Mattia, trovati {len(refs)}")
    grouped=defaultdict(list)
    for r in refs:grouped[(timeline_r.ruota(r["ruota"]),timeline_r.data_iso(r["data"]))].append(r)
    train_x=[];train_y=[]
    for (w,d),group in sorted(grouped.items()):
        ts=[timeline_r.terna(r["terna"]) for r in group]
        fx=feature_rows(dati,w,d,ts)
        for f,r in zip(fx,group):
            f["VS_MATTIA"]=r["vs_mattia"]
            train_x.append(f);train_y.append(float(r["vs_mattia"]))
    # Target rank normalizzato entro ciascun gruppo, come R410.
    target=[None]*len(train_x); offset=0
    for (w,d),group in sorted(grouped.items()):
        vals=[float(r["vs_mattia"]) for r in group]; rr=ranks(vals); den=max(1,len(vals)-1)
        for j,v in enumerate(rr):target[offset+j]=(v-1.0)/den
        offset+=len(group)
    wheel=timeline_r.ruota(a.ruota); date=timeline_r.data_iso(a.data)
    rows=[r for r in dati[wheel] if r[0]<=date]
    if not rows or rows[-1][0]!=date:raise ValueError(f"Data assente/inattiva: {wheel} {date}")
    pop=timeline_r.candidati(rows[-1][1]) if a.popolazione=="860" else __import__("itertools").combinations(range(1,91),3)
    ternas=list(pop)
    if a.popolazione=="860" and len(ternas)!=860:raise ValueError("Popolazione non uguale a 860")
    fx=feature_rows(dati,wheel,date,ternas)
    p1=fit_predict(train_x,target,fx,M1,ALPHA1)
    p2=fit_predict(train_x,target,fx,M2,ALPHA2)
    ens=[(x+y)/2.0 for x,y in zip(p1,p2)]
    order=sorted(range(len(ternas)),key=lambda i:(ens[i],ternas[i]))
    rank=[0]*len(ternas)
    for pos,i in enumerate(order,1):rank[i]=pos
    out=[]
    for i,t in enumerate(ternas):
        out.append({"terna":"-".join(f"{n:02d}" for n in t),**fx[i],
            "PRED_SENZA_S_BASE6":p1[i],"PRED_SENZA_T_BLOCCHI7_2":p2[i],
            "PRED_ENSEMBLE_50_50":ens[i],"ORDINE_ENSEMBLE":rank[i]})
    out.sort(key=lambda r:r["ORDINE_ENSEMBLE"])
    output=Path(a.output); output=output if output.is_absolute() else base/output
    fields=list(out[0])
    with output.open("w",encoding="utf-8-sig",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=fields,delimiter=";");wr.writeheader();wr.writerows(out)
    report={"motore":"R422_CLASSIFICATORE_ENSEMBLE","versione":"1.0",
      "archivio_sha256":sha,"benchmark":str(bench),"casi_training":len(train_x),
      "gruppi_training":[w+" "+str(d) for w,d in sorted(grouped)],
      "ruota":wheel,"data":str(date),"dimensione_popolazione":a.popolazione,
      "terne_classificate":len(out),"feature_modello_1":M1,"alpha_modello_1":ALPHA1,
      "feature_modello_2":M2,"alpha_modello_2":ALPHA2,
      "aggregazione":"media aritmetica 50/50 delle due predizioni Ridge",
      "output":str(output),"R408_modificato":False,
      "avvertenze":["Riaddestramento sui 40 riferimenti Mattia: coefficienti diversi dal test R410 addestrato su 30 casi.",
      "L'80% osservato in R414 sul gruppo NA 19/12/2026 NON è una prestazione garantita del modello deploy.",
      "ORDINE_ENSEMBLE è una stima sperimentale di ordinamento, non V.S. originale.",
      "Feature calcolate con le stesse routine R409.11: base DIM7, blocchi7 e E18_SELF_2."] }
    rp=output.with_suffix(".json");rp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("\nTOP 20")
    for r in out[:20]:print(r["ORDINE_ENSEMBLE"],r["terna"],round(r["PRED_ENSEMBLE_50_50"],6))
if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("ERRORE R422: "+str(e))
