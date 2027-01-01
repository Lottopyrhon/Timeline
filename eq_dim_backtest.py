"""Backtest cronologico E.Q: selezione congelata, verifica concorso successivo."""
import argparse,csv,datetime as dt,json,statistics as st,time,bisect
from pathlib import Path
import timeline_r, audit_cache_r361, eq_dim, eq_dim_avanzata

def run(arch,ruote,start,end,out,escludi=False,progress=None,stop=None):
 emit=progress or (lambda msg:None)
 t0=time.perf_counter(); emit("Caricamento archivio...")
 data,archive_sha=timeline_r.carica(Path(arch)); out=Path(out); out.mkdir(parents=True,exist_ok=True)
 start=dt.datetime.strptime(start,'%d/%m/%Y').date(); end=dt.datetime.strptime(end,'%d/%m/%Y').date()
 dates=sorted({d for w in ruote for d,_ in data[w]}); dates=[d for d in dates if start<=d<=end]
 if start>end: raise ValueError('Data iniziale successiva alla finale')
 if not dates: raise ValueError('Nessuna data nel periodo')
 total=sum(sum(d in dict(data[w]) for d in dates) for w in ruote); done=0; cancelled=False
 rows=[]; errors=[]
 for w in ruote:
  lookup=dict(data[w]); wd=sorted(lookup)
  for d in dates:
   if d not in lookup: continue
   if stop is not None and stop.is_set(): cancelled=True; break
   i=bisect.bisect_right(wd,d); nxt=wd[i] if i<len(wd) else None
   if nxt is None:
    errors.append([w,str(d),'NESSUN_CONCORSO_SUCCESSIVO']); done+=1; emit(f'{done}/{total} | {w} {d} | IN ATTESA DEL CONCORSO SUCCESSIVO'); continue
   try:
    paths=[audit_cache_r361.ensure(out/'cache',arch,d.strftime('%d/%m/%Y'),w,dim,escludi,archive_sha=archive_sha)[0] for dim in (6,7)]
    a,b=map(eq_dim.load,paths); rr,_,_,_=eq_dim.analyze(a,b); pairs=eq_dim_avanzata.entities(a,b,2); singles=eq_dim_avanzata.entities(a,b,1)
    t=eq_dim.terna(rr[0]['TERNA']); am=tuple(map(int,pairs[0]['ELEMENTO'].split('-'))); ex=int(singles[0]['ELEMENTO']); draw=set(lookup[nxt]);
    rows.append(dict(RUOTA=w,DATA=str(d),DATA_ESITO=str(nxt),TERNA=eq_dim.fmt(t),AMBO=eq_dim.fmt(am),ESTRATTO=ex,ESITO_TERNA=len(set(t)&draw),ESITO_AMBO=len(set(am)&draw),ESITO_ESTRATTO=int(ex in draw)))
   except Exception as e: errors.append([w,str(d),str(e)])
   done+=1; elapsed=time.perf_counter()-t0; eta=elapsed*(total-done)/done
   emit(f'{done}/{total} | {100*done/max(total,1):.1f}% | {w} {d} | tempo {elapsed:.0f}s | restante stimato {eta:.0f}s | verificati {len(rows)} | errori {len(errors)}')
  if cancelled: break
 with (out/'EQ_BACKTEST.csv').open('w',encoding='utf-8-sig',newline='') as f:
  fields=['RUOTA','DATA','DATA_ESITO','TERNA','AMBO','ESTRATTO','ESITO_TERNA','ESITO_AMBO','ESITO_ESTRATTO']
  wr=csv.DictWriter(f,fieldnames=fields,delimiter=';'); wr.writeheader(); wr.writerows(rows)
 with (out/'EQ_BACKTEST_ERRORI.csv').open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.writer(f,delimiter=';'); wr.writerow(['RUOTA','DATA','ERRORE']); wr.writerows(errors)
 summary={'n':len(rows),'errori':len(errors),'completato':not cancelled and done==total,'totale':total,'elaborati':done,'orizzonte':1,'estrazione_esclusa':escludi,'calibrazione':'NESSUNA','avviso':'Descrittivo, non prova predittiva. Nessun dato successivo alla data di selezione usato.'}
 for k in ('TERNA','AMBO','ESTRATTO'):
  summary[k]=st.mean(r['ESITO_'+k] for r in rows) if rows else None
 for w in ruote:
  subset=[r for r in rows if r['RUOTA']==w]
  emit(w+' | verificati '+str(len(subset))+' | '+ ' | '.join(k+': '+(f"{sum(r['ESITO_'+k] for r in subset)}/{len(subset)}" if subset else 'N/D') for k in ('ESTRATTO','AMBO','TERNA')))
 emit(f'Esito finale: {len(rows)} verificati, {len(errors)} errori, {total-done} non elaborati. I valori sono medie di numeri indovinati, non tassi di vincita.')
 (out/'EQ_BACKTEST.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8'); return summary
if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--archivio',required=True);p.add_argument('--ruote',nargs='+',required=True);p.add_argument('--inizio',required=True);p.add_argument('--fine',required=True);p.add_argument('--output',default='risultati_EQ_DIM/backtest');p.add_argument('--escludi-data',action='store_true'); a=p.parse_args();print(run(a.archivio,a.ruote,a.inizio,a.fine,a.output,a.escludi_data))
