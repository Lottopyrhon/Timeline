"""Studio descrittivo delle classifiche Timeline R3.4; nessuna modifica al motore."""
import argparse,csv,math,re,statistics
from pathlib import Path

def score(r): return float(r['VS_EMULATO'].replace(',','.'))
def write(path,rows):
 if not rows:return
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';');w.writeheader();w.writerows(rows)
def fmt(x):return f'{x:.2f}'
def analyze(folder,top=10):
 if top<1:raise ValueError('Top deve essere almeno 1')
 groups={}; files={}; skipped=[]
 for p in sorted(folder.glob('*_classifica.csv')):
  m=re.fullmatch(r'([A-Z]{2})_(\d{8})_DIM(06|07)_classifica.csv',p.name)
  if not m:continue
  with p.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f,delimiter=';'))
  if not rows:raise ValueError(f'Classifica vuota: {p.name}')
  key=(m[2],m[3]); wheel=m[1]
  if wheel in groups.setdefault(key,{}):raise ValueError('Classifica duplicata')
  if len({r['terna'] for r in rows})!=len(rows):raise ValueError(f'Terne duplicate: {p.name}')
  for r in rows:score(r);int(r['POS_EMU'])
  groups[key][wheel]=rows;files[(key,wheel)]=p
 if not groups:raise ValueError('Nessuna classifica DIM06/DIM07 trovata')
 overview=[]; tops=[]; stable=[]; comparisons=[]; wheelstats=[]; globalbest=[]
 for (date,dim),wheels in sorted(groups.items()):
  bests=[]
  for wheel,rows in sorted(wheels.items()):
   ordered=sorted(rows,key=lambda r:(int(r['POS_EMU']),r['terna']))
   b=ordered[0]; bests.append((wheel,b))
   wheelstats.append(dict(DATA=date,RUOTA=wheel,DIM=dim,TERNE=len(rows),MIGLIORE_TERNA=b['terna'],VS_EMULATO=b['VS_EMULATO'],MEDIA_VS=fmt(statistics.mean(map(score,rows))),MIN_VS=fmt(min(map(score,rows))),MAX_VS=fmt(max(map(score,rows)))))
   for r in ordered[:top]:
    tops.append(dict(DATA=date,RUOTA=wheel,DIM=dim,POS=r['POS_EMU'],TERNA=r['terna'],VS_EMULATO=r['VS_EMULATO'],SPAZIALE=r['EMU_SPAZIALE'],TEMPORALE=r['EMU_TEMPORALE'],PESO=r['EMU_PESO'],RANGHI=r['EMU_RANGHI'],EVENTI=r['EMU_EVENTI']))
  # Include ties at the best score, not only the first position.
  high=max(score(r) for _,r in bests)
  for wheel,rows in sorted(wheels.items()):
   for r in rows:
    if score(r)==high:globalbest.append(dict(DATA=date,DIM=dim,RUOTA=wheel,TERNA=r['terna'],VS_EMULATO=r['VS_EMULATO']))
  overview.append(f'{date} DIM{dim}: {len(wheels)} ruote; massimo VS emulato {high:g} ({", ".join(w+" "+r["terna"] for w,r in bests if score(r)==high)}).')
 dates=sorted({d for d,w in groups})
 for date in dates:
  a=groups.get((date,'06'),{});b=groups.get((date,'07'),{})
  if not a or not b:skipped.append(f'{date}: manca una dimensione; confronto non disponibile.');continue
  common=sorted(set(a)&set(b));
  for wheel in sorted(set(a)^set(b)):skipped.append(f'{date} {wheel}: manca una dimensione; esclusa dal confronto.')
  for wheel in common:
   x={r['terna']:r for r in a[wheel]};y={r['terna']:r for r in b[wheel]}
   if set(x)!=set(y):raise ValueError(f'{wheel}: popolazioni DIM06 e DIM07 diverse')
   n=len(x);k=min(top,n);rx={t:int(r['POS_EMU']) for t,r in x.items()};ry={t:int(r['POS_EMU']) for t,r in y.items()}
   sx={t:score(r) for t,r in x.items()};sy={t:score(r) for t,r in y.items()}
   def avg_ranks(values):
    ordered=sorted(values,key=values.get);out={};i=0
    while i<len(ordered):
     j=i+1
     while j<len(ordered) and values[ordered[j]]==values[ordered[i]]:j+=1
     for t in ordered[i:j]:out[t]=(i+1+j)/2
     i=j
    return out
   ax=avg_ranks(sx);ay=avg_ranks(sy);mx=statistics.mean(ax.values());my=statistics.mean(ay.values())
   den=math.sqrt(sum((ax[t]-mx)**2 for t in x)*sum((ay[t]-my)**2 for t in x))
   rho=sum((ax[t]-mx)*(ay[t]-my) for t in x)/den if den else None
   overlap={t for t in x if rx[t]<=k and ry[t]<=k}
   bx=min(x,key=lambda t:(rx[t],t));by=min(y,key=lambda t:(ry[t],t))
   comparisons.append(dict(DATA=date,RUOTA=wheel,TERNE=n,TOP_K=k,MIGLIORE_DIM06=bx,VS06=x[bx]['VS_EMULATO'],MIGLIORE_DIM07=by,VS07=y[by]['VS_EMULATO'],STESSA_MIGLIORE='SI' if bx==by else 'NO',INTERSEZIONE_TOP=len(overlap),PERCENTUALE_TOP=fmt(100*len(overlap)/k),CORRELAZIONE_RANGHI=fmt(rho) if rho is not None else ''))
   for t in sorted(x,key=lambda t:(max(rx[t],ry[t]),rx[t]+ry[t],t))[:k]:
    stable.append(dict(DATA=date,RUOTA=wheel,TERNA=t,RANGO_DIM06=rx[t],RANGO_DIM07=ry[t],PEGGIORE_RANGO=max(rx[t],ry[t]),MEDIA_RANGHI=fmt((rx[t]+ry[t])/2),VS_DIM06=x[t]['VS_EMULATO'],VS_DIM07=y[t]['VS_EMULATO'],IN_TOP_ENTRAMBE='SI' if t in overlap else 'NO'))
 return dict(riepilogo_ruote=wheelstats,top_ruote=tops,massimi_globali=globalbest,confronto_dim=comparisons,terne_concordanti=stable),overview,skipped

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('cartella',type=Path);p.add_argument('--top',type=int,default=10);p.add_argument('--output',type=Path);a=p.parse_args()
 if not a.cartella.is_dir():p.error('Cartella non trovata')
 try:data,overview,skipped=analyze(a.cartella,a.top)
 except (ValueError,KeyError,OSError) as e:p.error(str(e))
 out=a.output or a.cartella/'studio';out.mkdir(parents=True,exist_ok=True)
 for name,rows in data.items():write(out/(name+'.csv'),rows)
 with (out/'LEGGIMI_STUDIO.txt').open('w',encoding='utf-8') as f:
  f.write('TIMELINE R3.4 - STUDIO DESCRITTIVO\n\n'+'\n'.join(overview+skipped)+'\n\n')
  f.write(f'Top richiesto: {a.top}. Le classifiche devono appartenere alla stessa data, archivio, popolazione e modalità inclusa/esclusa: non mescolare esecuzioni. Il nome file non certifica queste condizioni.\n')
  f.write('Massimi globali: confronto dei punteggi prodotti nelle singole classifiche, non un V.S. nazionale né una previsione. Parità al massimo incluse.\n')
  f.write('Concordanti: stesse terne ordinate per peggior posizione tra le due dimensioni, poi somma dei ranghi; le posizioni provengono da POS_EMU. Top: posizione non superiore a K, parità trattate secondo POS_EMU. Correlazione di Spearman calcolata sui punteggi con ranghi medi per parità; non indica capacità predittiva.\n')
  f.write('V.S. EMULATO sperimentale, non formula originale ASU. Nessuna probabilità di vincita deducibile.\n')
 for line in overview+skipped:print(line)
 print('Studio salvato in:',out)
if __name__=='__main__':main()
