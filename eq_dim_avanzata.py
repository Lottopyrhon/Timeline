"""E.Q DIM R3.9.2: verifiche strutturali riproducibili, non probabilità predittive."""
import csv, json, math, statistics as st, itertools, random, hashlib, html
from pathlib import Path
import eq_dim as core

FEATURES=['PESO','P1','P2','P3']+[f'{p}{i}' for p in 'ST' for i in range(1,7)]+[f'R_{p}{i}' for p in 'ST' for i in range(1,7)]+[f'E{w}_{p}_{i}' for w in (7,18) for p in ('ANY','SELF') for i in range(1,4)]

def number(v):
 try:
  x=float(str(v).replace(',','.')); return x if math.isfinite(x) else None
 except (ValueError,TypeError): return None

def pct(values):
 keys=list(values); order=sorted(keys,key=lambda k:(values[k],k)); out={}; n=len(keys); i=0
 while i<n:
  j=i+1
  while j<n and values[order[j]]==values[order[i]]: j+=1
  for k in order[i:j]: out[k]=(i+j-1)/(2*(n-1)) if n>1 else .5
  i=j
 return out

def enrich(rows,a,b):
 keys=sorted(a); n=len(keys); maps=[]; available=[]
 for name in FEATURES:
  for dim,d in [(6,a),(7,b)]:
   vals={t:number(d[t][1].get(name)) for t in keys}
   if all(v is not None for v in vals.values()): maps.append((name,dim,pct(vals))); available.append(f'{name}_D{dim}')
 r6={core.terna(r['TERNA']):r['RANGO_DIM06'] for r in rows}; r7={core.terna(r['TERNA']):r['RANGO_DIM07'] for r in rows}
 for r in rows:
  t=core.terna(r['TERNA']); diffs=[abs(m[t]-next((z[t] for nm,di,z in maps if nm==name and di==7),m[t])) for name,dim,m in maps if dim==6 and any(nm==name and di==7 for nm,di,z in maps)]
  r['EQ_INTERMEDI_DELTA']=st.mean(diffs) if diffs else None
  r['EQ_INTERMEDI_COPERTURA']=len(diffs)
  r['EQ_Q']=len(available)/(2*len(FEATURES))
  # robustezza: scenari prefissati, punteggio originale invariato
  scenarios=[r['EQ_SCORE'],r['EQ_C'],r['EQ_S'],r['EQ_R'],.5*r['EQ_C']+.5*r['EQ_S']]
  r['EQ_ROB_MEDIANA']=st.median(scenarios); r['EQ_ROB_SD']=st.pstdev(scenarios)
  r['EQ_CONTRADDIZIONE_RANGO']=abs(r6[t]-r7[t])/(n-1)*100
  r['EQ_EVIDENCE']='NON VALUTATA'; r['EQ_SCORE_TIPO']='STRUTTURALE_NON_PROBABILISTICO'
  r['EQ_MOTIVAZIONE']='Convergenza e rango; intermedi disponibili' if diffs else 'Solo ranghi; intermedi mancanti'
 return available

def entities(a,b,k,levels=core.LEVELS):
 keys=list(a); n=len(keys); _,r6=core.ranks(a); _,r7=core.ranks(b)
 index={}
 for t in keys:
  for x in itertools.combinations(t,k): index.setdefault(x,[]).append(t)
 out=[]
 for item,ts in index.items():
  q6=[(n-r6[t])/(n-1) for t in ts]; q7=[(n-r7[t])/(n-1) for t in ts]; c=(st.mean(q6)+st.mean(q7))/2; s=1-abs(st.mean(q6)-st.mean(q7)); rr=1-st.mean(abs(r6[t]-r7[t])/(n-1) for t in ts)
  rec={'ELEMENTO':core.fmt(item),'TERNE':len(ts),'EQ_C':100*c,'EQ_S':100*s,'EQ_R':100*rr,'EQ_SCORE':core.score(c,s,rr),'EQ_K':100*(1-s)}
  for l in levels:
   for dim,ranks in [(6,r6),(7,r7)]:
    rec[f'DIM{dim:02d}_TOP{l}']=sum(ranks[t]<=l for t in ts)
  out.append(rec)
 return sorted(out,key=lambda r:(-r['EQ_SCORE'],r['ELEMENTO']))

def kendall(x,y):
 c=d=tx=ty=0
 for i in range(len(x)):
  for j in range(i):
   dx=(x[i]>x[j])-(x[i]<x[j]); dy=(y[i]>y[j])-(y[i]<y[j]); p=dx*dy
   if p>0:c+=1
   elif p<0:d+=1
   elif dx:ty+=1
   elif dy:tx+=1
 den=math.sqrt((c+d+tx)*(c+d+ty)); return (c-d)/den if den else None

def permutation(x,y,reps=499,seed=3801):
 obs=core.corr(x,y)
 if obs is None:return None
 rng=random.Random(seed); z=list(y); hits=0
 for _ in range(reps):
  rng.shuffle(z); v=core.corr(x,z); hits+=abs(v)>=abs(obs)
 return (hits+1)/(reps+1)

def hashfile(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()

def run(p6,p7,out,expected=860,strict=True,context=None):
 a,b=core.load(p6),core.load(p7); rows,_,_,stats=core.analyze(a,b,expected,strict); available=enrich(rows,a,b)
 pairs,singles=entities(a,b,2),entities(a,b,1)
 keys=sorted(a); _,r6=core.ranks(a); _,r7=core.ranks(b); x=[r6[t] for t in keys]; y=[r7[t] for t in keys]
 stats.update(kendall_tau_b=kendall(x,y),permutation_p_spearman=permutation(x,y),permutation_seed=3801,permutation_reps=499,feature_columns=available,context=context or {},source_sha256=[hashfile(p6),hashfile(p7)],warning='Score strutturale; nessuna probabilità predittiva o evidenza storica. Test permutazione condizionato all’universo osservato.')
 try:
  from scipy.stats import ks_2samp
  stats['KS_VS_p']=float(ks_2samp([a[t][0] for t in keys],[b[t][0] for t in keys]).pvalue)
 except ImportError: stats['KS_VS_p']=None
 out=Path(out); out.mkdir(parents=True,exist_ok=True)
 for name,data in [('TERNE',rows),('AMBI',pairs),('ESTRATTI',singles)]:core.save_csv(out/f'EQ_DIM_{name}.csv',data)
 (out/'EQ_DIM_STATISTICHE.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
 lines=['E.Q DIM R3.9.2 — VERDETTO STRUTTURALE',str(context or {}),f'Terne: {len(rows)}',f'V.G. TERNA: {rows[0]["TERNA"]} | {rows[0]["EQ_SCORE"]:.2f}',f'V.G.A. AMBO: {pairs[0]["ELEMENTO"]} | {pairs[0]["EQ_SCORE"]:.2f}',f'V.G.E. ESTRATTO: {singles[0]["ELEMENTO"]} | {singles[0]["EQ_SCORE"]:.2f}',f'Spearman: {stats["spearman"]}; Kendall: {stats["kendall_tau_b"]}; p permutazione: {stats["permutation_p_spearman"]}',f'Intermedi disponibili: {len(available)}/{2*len(FEATURES)}','Storico: NON VALUTATO. Score non è probabilità; VS originale non dimostrato.']
 text='\n'.join(lines); (out/'EQ_DIM_VERDETTO.txt').write_text(text,encoding='utf-8'); (out/'EQ_DIM_DOSSIER.html').write_text('<!doctype html><meta charset="utf-8"><title>E.Q DIM</title><h1>E.Q DIM R3.9.2</h1><pre>'+html.escape(text)+'</pre><h2>Prime 30 terne</h2><table><tr><th>Terna</th><th>Score</th><th>Giudizio</th></tr>'+''.join('<tr><td>'+html.escape(r['TERNA'])+'</td><td>'+str(round(r['EQ_SCORE'],2))+'</td><td>'+html.escape(r['EQ_GIUDIZIO'])+'</td></tr>' for r in rows[:30])+'</table>',encoding='utf-8'); return text
