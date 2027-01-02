#!/usr/bin/env python3
# R409.13 - Validazione LOOCV intra-gruppo su benchmark Mattia.
# Ogni gruppo viene valutato separatamente; standardizzazione e fit avvengono
# solo sui 9 casi di training di ciascun fold. Non modifica R408.
import argparse, csv, json, math
from collections import defaultdict

FEATURES = [
    "PESO_RUOTA", "T_base_6", "T_blocchi7_2",
    "S_base_6", "T_blocchi7_3", "E18_SELF_2"
]
MODELS = {
    "PESO_SOLO": ["PESO_RUOTA"],
    "TRIADE_TEMPO_SPAZIO": ["T_base_6", "T_blocchi7_3", "S_base_6"],
    "SEI_FEATURE": FEATURES,
}
ALPHAS = [1.0, 10.0, 100.0]

def rank(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    out = [0.0]*len(v); i=0
    while i < len(order):
        j=i+1
        while j<len(order) and v[order[j]]==v[order[i]]: j+=1
        r=((i+1)+j)/2.0
        for k in order[i:j]: out[order[k]]=r
        i=j
    return out

def spearman(a,b):
    if len(a)<3: return None
    x,y=rank(a),rank(b)
    mx,my=sum(x)/len(x),sum(y)/len(y)
    xx=sum((z-mx)**2 for z in x); yy=sum((z-my)**2 for z in y)
    if xx<=0 or yy<=0: return None
    return sum((u-mx)*(v-my) for u,v in zip(x,y))/math.sqrt(xx*yy)

def solve(a,b):
    n=len(b); m=[list(a[i])+[b[i]] for i in range(n)]
    for c in range(n):
        p=max(range(c,n),key=lambda r:abs(m[r][c]))
        if abs(m[p][c])<1e-12: raise ValueError("matrice singolare")
        m[c],m[p]=m[p],m[c]
        q=m[c][c]
        for j in range(c,n+1): m[c][j]/=q
        for r in range(n):
            if r==c: continue
            q=m[r][c]
            for j in range(c,n+1): m[r][j]-=q*m[c][j]
    return [m[i][n] for i in range(n)]

def num(row,key):
    try: return float(str(row.get(key,"")).strip().replace(",","."))
    except (TypeError,ValueError): return None

def ridge_loocv(rows, feats, alpha):
    n=len(rows); actual=[num(r,"VS_MATTIA") for r in rows]
    raw=[[num(r,f) for f in feats] for r in rows]
    if any(y is None for y in actual) or any(any(v is None for v in x) for x in raw):
        return None
    predictions=[None]*n
    for test in range(n):
        train=[i for i in range(n) if i!=test]
        means=[]; scales=[]
        for j in range(len(feats)):
            vals=[raw[i][j] for i in train]
            mu=sum(vals)/len(vals)
            sd=math.sqrt(sum((v-mu)**2 for v in vals)/len(vals))
            means.append(mu); scales.append(sd if sd>1e-12 else 1.0)
        X=[[ (raw[i][j]-means[j])/scales[j] for j in range(len(feats))] for i in train]
        # Obiettivo: rango VS, non valore assoluto dipendente dalla scala.
        yr=rank([actual[i] for i in train])
        ym=sum(yr)/len(yr); ys=math.sqrt(sum((v-ym)**2 for v in yr)/len(yr)) or 1.0
        y=[(v-ym)/ys for v in yr]
        p=len(feats)+1
        A=[[0.0]*p for _ in range(p)]; B=[0.0]*p
        for x,t in zip(X,y):
            z=[1.0]+x
            for a in range(p):
                B[a]+=z[a]*t
                for b in range(p): A[a][b]+=z[a]*z[b]
        for j in range(1,p): A[j][j]+=alpha
        beta=solve(A,B)
        xt=[1.0]+[(raw[test][j]-means[j])/scales[j] for j in range(len(feats))]
        predictions[test]=sum(a*b for a,b in zip(beta,xt))
    ar=rank(actual); pr=rank(predictions)
    mae=sum(abs(a-b) for a,b in zip(ar,pr))/n
    pairs=correct=0
    for i in range(n):
        for j in range(i+1,n):
            da=actual[i]-actual[j]; dp=predictions[i]-predictions[j]
            if da==0 or dp==0: continue
            pairs+=1
            if da*dp>0: correct+=1
    return {"rho":spearman(predictions,actual),"mae_rank":mae,
            "pair_accuracy":correct/pairs if pairs else None,
            "pairs":pairs,"pred":predictions}

def main():
    ap=argparse.ArgumentParser(description="R409.13 LOOCV intra-gruppo Mattia")
    ap.add_argument("csv",help="R409_11_FEATURE_MATTIA.csv")
    ap.add_argument("-o","--output",default="R409_13_LOOCV_MATTIA.csv")
    args=ap.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        sample=f.read(4096)
    delim=";" if sample.count(";")>sample.count(",") else ","
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f,delimiter=delim))
    required=["ruota","data","VS_MATTIA"]+FEATURES
    if not rows: raise SystemExit("CSV vuoto")
    missing=[k for k in required if k not in rows[0]]
    if missing: raise SystemExit("Colonne mancanti: "+", ".join(missing))
    groups=defaultdict(list)
    for r in rows: groups[(r["ruota"].strip(),r["data"].strip())].append(r)
    results=[]
    for (wheel,date),rs in sorted(groups.items()):
        for model,feats in MODELS.items():
            for alpha in ALPHAS:
                out=ridge_loocv(rs,feats,alpha)
                if out is None: continue
                results.append({"gruppo":wheel+" "+date,"modello":model,
                    "feature":"+".join(feats),"alpha":alpha,"n":len(rs),
                    "rho":out["rho"],"mae_rank":out["mae_rank"],
                    "pair_accuracy":out["pair_accuracy"],"coppie":out["pairs"]})
    fields=["gruppo","modello","feature","alpha","n","rho","mae_rank","pair_accuracy","coppie"]
    with open(args.output,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=";"); w.writeheader()
        for r in results: w.writerow(r)
    print(json.dumps({"motore":"R409_13_LOOCV_MATTIA","casi":len(rows),
        "gruppi":len(groups),"modelli":list(MODELS),"alpha":ALPHAS,
        "output":args.output,
        "nota":"LOOCV: ogni previsione è prodotta senza usare il caso test; standardizzazione e fit solo sul training. rho e accuratezza coppie misurano ordinamento, non ricostruzione del V.S. originale."},ensure_ascii=False,indent=2))
    print("\nRISULTATI ORDINATI PER GRUPPO E MODELLO")
    for r in results:
        print(f'{r["gruppo"]:18s} {r["modello"]:22s} a={r["alpha"]:5.1f} '
              f'rho={r["rho"] if r["rho"] is not None else float("nan"):+.3f} '
              f'MAE-rank={r["mae_rank"]:.3f} coppie={r["pair_accuracy"]:.3f} ({r["coppie"]})')

if __name__=="__main__": main()
