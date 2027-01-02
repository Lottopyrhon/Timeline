#!/usr/bin/env python3
# R409.14 - Validazione pairwise leave-two-out su benchmark Mattia.
# Ogni confronto tra due terne usa un unico modello, addestrato sulle altre 8.
# Standardizzazione, target-rank e fit escludono entrambe le terne confrontate.
import argparse,csv,json,math
from collections import defaultdict

FEATURES=["PESO_RUOTA","T_base_6","T_blocchi7_2","S_base_6","T_blocchi7_3","E18_SELF_2"]
MODELS={
 "PESO_SOLO":["PESO_RUOTA"],
 "TRIADE_TEMPO_SPAZIO":["T_base_6","T_blocchi7_3","S_base_6"],
 "SEI_FEATURE":FEATURES,
}
ALPHAS=[1.0,10.0,100.0]

def rank(v):
 o=sorted(range(len(v)),key=lambda i:v[i]); z=[0.0]*len(v); i=0
 while i<len(o):
  j=i+1
  while j<len(o) and v[o[j]]==v[o[i]]: j+=1
  r=((i+1)+j)/2
  for k in range(i,j): z[o[k]]=r
  i=j
 return z

def corr(a,b):
 if len(a)<3:return None
 x,y=rank(a),rank(b); mx=sum(x)/len(x); my=sum(y)/len(y)
 xx=sum((v-mx)**2 for v in x); yy=sum((v-my)**2 for v in y)
 if xx==0 or yy==0:return None
 return sum((u-mx)*(v-my) for u,v in zip(x,y))/math.sqrt(xx*yy)

def solve(A,b):
 n=len(b); m=[list(A[i])+[b[i]] for i in range(n)]
 for c in range(n):
  p=max(range(c,n),key=lambda r:abs(m[r][c]))
  if abs(m[p][c])<1e-12: raise ValueError("matrice singolare")
  m[c],m[p]=m[p],m[c]; q=m[c][c]
  for j in range(c,n+1):m[c][j]/=q
  for r in range(n):
   if r==c:continue
   q=m[r][c]
   for j in range(c,n+1):m[r][j]-=q*m[c][j]
 return [m[i][n] for i in range(n)]

def num(r,k):
 try:return float(str(r.get(k,"")).strip().replace(",","."))
 except:return None

def fit_predict_pair(rows,feats,alpha,i,j):
 train=[k for k in range(len(rows)) if k not in (i,j)]
 X0=[[num(rows[k],f) for f in feats] for k in train]
 y0=[num(rows[k],"VS_MATTIA") for k in train]
 if any(v is None for x in X0 for v in x) or any(v is None for v in y0):return None
 means=[]; scales=[]
 for col in zip(*X0):
  mu=sum(col)/len(col); sd=math.sqrt(sum((v-mu)**2 for v in col)/len(col))
  means.append(mu);scales.append(sd if sd>1e-12 else 1.0)
 X=[[(v-means[q])/scales[q] for q,v in enumerate(row)] for row in X0]
 yr=rank(y0); ym=sum(yr)/len(yr); ys=math.sqrt(sum((v-ym)**2 for v in yr)/len(yr)) or 1.0
 y=[(v-ym)/ys for v in yr]
 p=len(feats)+1; A=[[0.0]*p for _ in range(p)]; b=[0.0]*p
 for x,t in zip(X,y):
  z=[1.0]+x
  for a in range(p):
   b[a]+=z[a]*t
   for c in range(p):A[a][c]+=z[a]*z[c]
 for q in range(1,p):A[q][q]+=alpha
 beta=solve(A,b)
 pred=[]
 for k in (i,j):
  raw=[num(rows[k],f) for f in feats]
  if any(v is None for v in raw):return None
  z=[1.0]+[(v-means[q])/scales[q] for q,v in enumerate(raw)]
  pred.append(sum(u*v for u,v in zip(beta,z)))
 return pred

def main():
 ap=argparse.ArgumentParser(description="R409.14 pairwise leave-two-out Mattia")
 ap.add_argument("csv");ap.add_argument("-o","--output",default="R409_14_PAIRWISE_MATTIA.csv")
 a=ap.parse_args()
 with open(a.csv,encoding="utf-8-sig",newline="") as f:
  s=f.read(4096)
 d=";" if s.count(";")>s.count(",") else ","
 with open(a.csv,encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f,delimiter=d))
 if not rows:raise SystemExit("CSV vuoto")
 needed=["ruota","data","VS_MATTIA"]+FEATURES
 miss=[k for k in needed if k not in rows[0]]
 if miss:raise SystemExit("Colonne mancanti: "+", ".join(miss))
 groups=defaultdict(list)
 for r in rows:groups[(r["ruota"].strip(),r["data"].strip())].append(r)
 out=[]
 for (wheel,date),rs in sorted(groups.items()):
  actual=[num(r,"VS_MATTIA") for r in rs]
  if any(v is None for v in actual):continue
  for name,feats in MODELS.items():
   for alpha in ALPHAS:
    wins=[0.0]*len(rs); tested=correct=ties=0
    for i in range(len(rs)):
     for j in range(i+1,len(rs)):
      pp=fit_predict_pair(rs,feats,alpha,i,j)
      if pp is None:continue
      tested+=1
      da=actual[i]-actual[j]; dp=pp[0]-pp[1]
      if da==0 or abs(dp)<1e-12:
       ties+=1;continue
      if da*dp>0:correct+=1
      if dp>0:wins[i]+=1
      else:wins[j]+=1
    ar=rank(actual); br=rank(wins)
    out.append({"gruppo":wheel+" "+date,"modello":name,"feature":"+".join(feats),
      "alpha":alpha,"n":len(rs),"coppie_testate":tested,"coppie_decise":tested-ties,
      "accuratezza_pairwise":correct/(tested-ties) if tested>ties else None,
      "rho_borda_vs_VS":corr(wins,actual),
      "mae_rank_borda":sum(abs(x-y) for x,y in zip(ar,br))/len(rs)})
 fields=["gruppo","modello","feature","alpha","n","coppie_testate","coppie_decise","accuratezza_pairwise","rho_borda_vs_VS","mae_rank_borda"]
 with open(a.output,"w",encoding="utf-8-sig",newline="") as f:
  w=csv.DictWriter(f,fieldnames=fields,delimiter=";");w.writeheader();w.writerows(out)
 print(json.dumps({"motore":"R409_14_PAIRWISE_MATTIA","casi":len(rows),"gruppi":len(groups),
  "modelli":list(MODELS),"alpha":ALPHAS,"output":a.output,
  "nota":"Ogni coppia è confrontata con un solo modello addestrato sugli altri casi; le due terne confrontate sono escluse dal training. Accuratezza pairwise e Borda misurano ordinamento, non ricostruzione del V.S. originale."},ensure_ascii=False,indent=2))
 print("\nRISULTATI")
 for r in out:
  apv=r["accuratezza_pairwise"]; rho=r["rho_borda_vs_VS"]
  print(f'{r["gruppo"]:18s} {r["modello"]:22s} a={r["alpha"]:5.1f} '
   f'pair={apv:.3f} rhoB={rho if rho is not None else float("nan"):+.3f} '
   f'MAE-rank={r["mae_rank_borda"]:.3f} coppie={r["coppie_decise"]}/{r["coppie_testate"]}')
if __name__=="__main__":main()
