"""Ricostruzione sperimentale V.S. con validazione temporale. Solo stdlib."""
import csv,json,math,statistics
from pathlib import Path
from datetime import datetime
import audit_cache_r361 as cache
import audit_mattia_acquafresca as legacy

FEATURES=['S1','S2','S3','S4','S5','S6','T1','T2','T3','T4','T5','T6','PESO','R_S1','R_S2','R_S3','R_S4','R_S5','R_S6','R_T1','R_T2','R_T3','R_T4','R_T5','R_T6','R_P','E18_ANY_1','E18_ANY_2','E18_ANY_3','E18_SELF_1','E18_SELF_2','E18_SELF_3','E7_ANY_1','E7_ANY_2','E7_ANY_3','E7_SELF_1','E7_SELF_2','E7_SELF_3']
ALIASES={'PESO':'PESO'}
def num(x):
 try:
  v=float(str(x).strip().replace(',','.')); return v if math.isfinite(v) else None
 except (ValueError,TypeError): return None

def features(row):
 keys={str(k).upper():v for k,v in row.items()}
 x=[num(keys.get(k)) for k in FEATURES]
 return x if all(v is not None for v in x) else None

def metrics(p,y):
 e=[a-b for a,b in zip(p,y)]; n=len(y)
 return dict(n=n,MAE=sum(abs(a) for a in e)/n,RMSE=math.sqrt(sum(a*a for a in e)/n),MAX=max(map(abs,e)),BIAS=sum(e)/n)

def solve(a,b):
 n=len(b); a=[list(r)+[v] for r,v in zip(a,b)]
 for i in range(n):
  p=max(range(i,n),key=lambda j:abs(a[j][i])); a[i],a[p]=a[p],a[i]
  if abs(a[i][i])<1e-12: raise ValueError('Sistema singolare')
  z=a[i][i]; a[i]=[v/z for v in a[i]]
  for j in range(n):
   if j!=i:
    z=a[j][i]; a[j]=[v-z*w for v,w in zip(a[j],a[i])]
 return [r[-1] for r in a]

def fit(X,y,alpha=10):
 m=len(X); n=len(X[0]); mu=[statistics.fmean(r[j] for r in X) for j in range(n)]; sd=[max(statistics.pstdev(r[j] for r in X),1e-9) for j in range(n)]; ym=statistics.fmean(y)
 Z=[[(v-u)/s for v,u,s in zip(r,mu,sd)] for r in X]; yy=[v-ym for v in y]
 # Forma duale, efficiente anche con pochi riferimenti.
 A=[[sum(a*b for a,b in zip(Z[i],Z[j]))+(alpha if i==j else 0) for j in range(m)] for i in range(m)]
 dual=solve(A,yy); coef=[sum(dual[i]*Z[i][j] for i in range(m)) for j in range(n)]
 return dict(media=mu,scala=sd,intercetta=ym,coefficienti=coef,alpha=alpha)

def predict(model,x): return model['intercetta']+sum(c*(v-u)/s for c,v,u,s in zip(model['coefficienti'],x,model['media'],model['scala']))
def write(path,rows):
 if not rows:return
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';'); w.writeheader(); w.writerows(rows)

def study(folder,dest,arch,stop,progress,refs,selected_date,selected_dims):
 dest=Path(dest); dest.mkdir(parents=True,exist_ok=True); refs=Path(refs); result=[]; excluded=[]
 if not refs.is_file(): return ['APPRENDIMENTO NON ESEGUIBILE: file riferimenti assente.']
 for ref in legacy.read(refs):
  try:
   wheel=ref['RUOTA'].upper(); date=ref['DATA']; dim=int(ref['DIM']); target=num(ref.get('VS_ORIGINALE')); t=legacy.terna(ref['TERNA']); day=datetime.strptime(date,'%d/%m/%Y').date()
   if day>datetime.strptime(selected_date,'%d/%m/%Y').date() or dim not in selected_dims: continue
   if target is None or t is None: raise ValueError('riferimento originale o terna mancante')
   if stop.is_set(): return ['APPRENDIMENTO INTERROTTO: nessun modello pubblicato.']
   path,_=cache.ensure(folder,arch,date,wheel,dim,False)
   row=next((r for r in legacy.read(path) if legacy.terna(legacy.pick(r,'TERNA'))==t),None)
   if row is None: raise ValueError('terna non trovata')
   x=features(row); base=num(legacy.pick(row,'VS'))
   if x is None or base is None: raise ValueError('feature mancanti')
   result.append(dict(ruota=wheel,data=date,day=day,dim=dim,terna=ref['TERNA'],y=target,x=x,base=base))
  except Exception as e: excluded.append(dict(riferimento=str(ref),motivo=str(e)))
 write(dest/'RIFERIMENTI_ESCLUSI.csv',excluded)
 logs=['APPRENDIMENTO VS R3.6.3 | inclusione data dei riferimenti: INCLUSA','Feature: intervalli, peso, ranghi, eventi ANY/SELF; modello Ridge sperimentale.','Le date future rispetto alla data selezionata non sono usate per apprendere.']
 # Caller filters references at selected date before calling; temporal holdout by date.
 details=[]; models={}
 for dim in selected_dims:
  cases=[r for r in result if r['dim']==dim]; days=sorted({r['day'] for r in cases}); logs.append(f'DIM{dim:02d}: {len(cases)} riferimenti validi, {len(days)} date indipendenti.')
  if len(days)<3:
   logs.append(f'DIM{dim:02d}: APPRENDIMENTO NON ESEGUIBILE — servono almeno 3 date distinte; nessuna promozione.'); continue
  cut=max(2,int(len(days)*.75)); train=[r for r in cases if r['day'] in days[:cut]]; test=[r for r in cases if r['day'] in days[cut:]]
  if not test: logs.append(f'DIM{dim:02d}: nessuna data di validazione.'); continue
  model=fit([r['x'] for r in train],[r['y'] for r in train]); p=[predict(model,r['x']) for r in test]; b=[r['base'] for r in test]; y=[r['y'] for r in test]; mb=metrics(b,y); mc=metrics(p,y)
  accepted=mc['MAE']<mb['MAE']; logs.append(f'DIM{dim:02d}: train {len(train)}, test {len(test)} | MAE base {mb["MAE"]:.2f} -> candidato {mc["MAE"]:.2f} | MAX {mb["MAX"]:.2f} -> {mc["MAX"]:.2f} | '+('MIGLIORATO IN VALIDAZIONE' if accepted else 'NON MIGLIORATO — modello base mantenuto'))
  models[str(dim)]=dict(model=model,metriche_base=mb,metriche_candidato=mc,accettato_in_validazione=accepted,train_dates=[str(d) for d in days[:cut]],test_dates=[str(d) for d in days[cut:]])
  for r,v in zip(test,p): details.append(dict(RUOTA=r['ruota'],DATA=r['data'],DIM=dim,TERNA=r['terna'],VS_ORIGINALE=r['y'],VS_BASE=r['base'],VS_CANDIDATO=round(v,3),ERRORE_BASE=round(r['base']-r['y'],3),ERRORE_CANDIDATO=round(v-r['y'],3)))
 write(dest/'VALIDAZIONE_VS.csv',details)
 (dest/'MODELLI_VS.json').write_text(json.dumps(dict(version='R3.6.3',features=FEATURES,modelli=models),indent=2,ensure_ascii=False),encoding='utf-8')
 (dest/'APPRENDIMENTO_VS.txt').write_text('\n'.join(logs),encoding='utf-8')
 return logs

def diagnostics(folder,date,ruote,dims):
 folder=Path(folder); key=datetime.strptime(date,'%d/%m/%Y').strftime('%Y%m%d'); logs=[]
 for w in ruote:
  rankings={}
  for d in dims:
   p=folder/f'{w}_{key}_DIM{d:02d}_classifica.csv'
   if not p.exists():continue
   rows=legacy.read(p); pairs=[(legacy.terna(legacy.pick(r,'TERNA')),num(legacy.pick(r,'VS'))) for r in rows]; pairs=sorted([(t,v) for t,v in pairs if t and v is not None],key=lambda z:(-z[1],z[0])); rankings[d]=[t for t,v in pairs]
   if not pairs:continue
   vals=[v for t,v in pairs]; am={}
   for t,v in pairs[:10]:
    for i in range(3):
     for j in range(i+1,3): am[(t[i],t[j])]=am.get((t[i],t[j]),0)+1
   pair,count=max(am.items(),key=lambda z:(z[1],z[0])); logs.append(f'{w} DIM{d:02d}: media {statistics.fmean(vals):.2f}; dispersione {statistics.pstdev(vals):.2f}; ampiezza {max(vals)-min(vals):.2f}; ambo dominante {pair[0]:02d}-{pair[1]:02d} {count}/10. Media centrata a 2500: {"SI" if abs(statistics.fmean(vals)-2500)<.1 else "NO"}.')
  if 6 in rankings and 7 in rankings: logs.append(f'{w}: intersezione TOP10 DIM06/DIM07 {len(set(rankings[6][:10]) & set(rankings[7][:10]))}/10.')
 return logs
