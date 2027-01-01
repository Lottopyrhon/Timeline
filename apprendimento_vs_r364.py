"""Audit strutturale e apprendimento globale V.S. R3.6.4; stdlib."""
import csv,json,math,statistics,shutil,tempfile
from datetime import datetime
from pathlib import Path
import apprendimento_vs_r363 as old
import audit_cache_r361 as cache
import audit_mattia_acquafresca as legacy

GROUPS={'M1_SP_TP':['S1','T1'],'M2_SPAZ_TEMP':old.FEATURES[:12],'M3_PESO':old.FEATURES[:13],'M4_RANGHI':old.FEATURES[:26],'M5_EVENTI':old.FEATURES[:26]+old.FEATURES[26:]}

def day(s):
 for fmt in ('%d/%m/%Y','%Y-%m-%d'):
  try:return datetime.strptime(str(s),fmt).date()
  except ValueError:pass
 raise ValueError('data non valida')

def diagnostics(folder,date,ruote,dims):
 logs=old.diagnostics(folder,date,ruote,dims)
 for w in ruote:
  rankings={}
  for d in dims:
   p=Path(folder)/f'{w}_{day(date):%Y%m%d}_DIM{d:02d}_classifica.csv'
   if not p.exists():continue
   rows=legacy.read(p); pairs=[(legacy.terna(legacy.pick(r,'TERNA')),old.num(legacy.pick(r,'VS'))) for r in rows]; pairs=sorted([(t,v) for t,v in pairs if t and v is not None],key=lambda z:(-z[1],z[0])); rankings[d]=[t for t,v in pairs]
   if not pairs:continue
   vals=[v for t,v in pairs]; am={}
   for t,v in pairs[:10]:
    for i in range(3):
     for j in range(i+1,3): am[(t[i],t[j])]=am.get((t[i],t[j]),0)+1
   pair,count=max(am.items(),key=lambda z:(z[1],z[0])); logs.append(f'{w} DIM{d:02d}: media {statistics.fmean(vals):.2f}; dispersione {statistics.pstdev(vals):.2f}; ampiezza {max(vals)-min(vals):.2f}; ambo dominante {pair[0]:02d}-{pair[1]:02d} {count}/10. Media centrata a 2500: {"SI" if abs(statistics.fmean(vals)-2500)<.1 else "NO"}.')
  if 6 in rankings and 7 in rankings: logs.append(f'{w}: intersezione TOP10 DIM06/DIM07 {len(set(rankings[6][:10]) & set(rankings[7][:10]))}/10.')
 return logs

def study(folder,dest,arch,stop,progress,refs,selected_date,selected_dims):
 dest=Path(dest); dest.mkdir(parents=True,exist_ok=True)
 knowledge=Path(__file__).resolve().parent/'conoscenza_vs'; knowledge.mkdir(exist_ok=True)
 canonical=knowledge/'riferimenti_originali.csv'; exclusions=[]; records=[]; seen={}; cutoff=day(selected_date)
 # I riferimenti legacy non hanno provenienza certificata: non addestrano.
 if Path(refs).is_file():
  for r in legacy.read(Path(refs)): exclusions.append(dict(ID='LEGACY',MOTIVO='DA_VERIFICARE: riferimento senza stato e fonte certificata',RUOTA=r.get('RUOTA',''),DATA=r.get('DATA',''),DIM=r.get('DIM',''),TERNA=r.get('TERNA','')))
 if canonical.exists():
  for r in legacy.read(canonical):
   try:
    if r['STATO'].strip().upper()!='CONFERMATO': raise ValueError('stato non CONFERMATO')
    if not r['FONTE'].strip(): raise ValueError('fonte mancante')
    dt=day(r['DATA']); dim=int(r['DIM']); wheel=r['RUOTA'].strip().upper(); t=legacy.terna(r['TERNA']); y=old.num(r['VS_ORIGINALE'])
    if dt>cutoff: raise ValueError('data successiva al limite')
    if dim not in (6,7) or not t or y is None or not wheel: raise ValueError('ruota, DIM, terna o V.S. non validi')
    if r.get('ESTRAZIONE','').strip().upper()!='INCLUSA': raise ValueError('convenzione estrazione non INCLUSA')
    key=(wheel,dt,dim,t)
    if key in seen: raise ValueError('duplicato: verificare conflitti nel registro')
    seen[key]=y; records.append((r,dt,dim,wheel,t,y))
   except Exception as e: exclusions.append(dict(ID=r.get('ID',''),MOTIVO=str(e),RUOTA=r.get('RUOTA',''),DATA=r.get('DATA',''),DIM=r.get('DIM',''),TERNA=r.get('TERNA','')))
 data=[]; logs=['APPRENDIMENTO GLOBALE R3.6.4 | ruote operative separate dalle ruote storiche','Solo riferimenti CONFERMATI, con fonte e estrazione INCLUSA; legacy non certificato escluso.','Nessuna promozione automatica; modello operativo invariato.']; details=[]; models={}
 # Duplicati discordanti invalidano tutte le copie, non solo la seconda.
 from collections import Counter
 counts=Counter((w,dt,d,t) for r,dt,d,w,t,y in records)
 for r,dt,d,w,t,y in records:
  if counts[(w,dt,d,t)]>1:
   exclusions.append(dict(ID=r.get('ID',''),MOTIVO='duplicato/conflitto: tutte le copie escluse',RUOTA=w,DATA=r['DATA'],DIM=d,TERNA=r['TERNA'])); continue
  if stop.is_set(): logs.append('INTERROTTO: nessun modello pubblicato'); break
  try:
   path,_=cache.ensure(folder,arch,dt.strftime('%d/%m/%Y'),w,d,False)
   row=next((v for v in legacy.read(path) if legacy.terna(legacy.pick(v,'TERNA'))==t),None)
   if row is None: raise ValueError('terna non trovata')
   x={k:old.num({str(a).upper():b for a,b in row.items()}.get(k)) for k in old.FEATURES}; base=old.num(legacy.pick(row,'VS'))
   if base is None: raise ValueError('V.S. emulato mancante')
   data.append(dict(w=w,dt=dt,d=d,t=t,y=y,x=x,base=base))
  except Exception as e: exclusions.append(dict(ID=r.get('ID',''),MOTIVO=str(e),RUOTA=w,DATA=r['DATA'],DIM=d,TERNA=r['TERNA']))
 for d in (6,7):
  cases=[r for r in data if r['d']==d]; dates=sorted({r['dt'] for r in cases}); logs.append(f'DIM{d:02d}: {len(cases)} riferimenti validi, {len(dates)} date indipendenti.')
  if len(dates)<3:
   logs.append(f'DIM{d:02d}: APPRENDIMENTO NON ESEGUIBILE — servono almeno 3 date distinte; nessuna promozione.'); continue
  cut=max(2,int(len(dates)*.75)); train=[r for r in cases if r['dt'] in dates[:cut]]; test=[r for r in cases if r['dt'] in dates[cut:]]
  if len(train)<3 or not test:
   logs.append(f'DIM{d:02d}: campione train/test insufficiente; nessuna promozione.'); continue
  y=[r['y'] for r in test]; mb=old.metrics([r['base'] for r in test],y); candidates=[]
  for name,fs in GROUPS.items():
   if len(train)<=len(fs): logs.append(f'{name}: non eseguibile ({len(train)} casi per {len(fs)} feature)'); continue
   if any(r['x'][f] is None for r in train+test for f in fs): logs.append(f'{name}: feature mancanti'); continue
   try:
    model=old.fit([[r['x'][f] for f in fs] for r in train],[r['y'] for r in train]); pred=[old.predict(model,[r['x'][f] for f in fs]) for r in test]; mc=old.metrics(pred,y); candidates.append((mc['MAE'],len(fs),name,fs,model,pred,mc))
   except (ValueError,ArithmeticError) as e: logs.append(f'{name}: {e}')
  if not candidates: logs.append(f'DIM{d:02d}: nessun candidato eseguibile; base mantenuta.'); continue
  candidates.sort(key=lambda z:(z[0],z[1])); best=candidates[0]; logs.append(f'DIM{d:02d}: MAE base {mb["MAE"]:.2f}; miglior candidato {best[2]} {best[0]:.2f}; {"MIGLIORATO IN VALIDAZIONE" if best[0]<mb["MAE"] else "NON MIGLIORATO"}; base invariata.')
  models[str(d)]={'features':best[3],'model':best[4],'metriche_base':mb,'metriche_candidato':best[6],'train_dates':[str(x) for x in dates[:cut]],'test_dates':[str(x) for x in dates[cut:]],'promosso':False}
  for r,p in zip(test,best[5]): details.append(dict(RUOTA=r['w'],DATA=str(r['dt']),DIM=d,TERNA=str(r['t']),VS_ORIGINALE=r['y'],VS_BASE=r['base'],VS_CANDIDATO=p))
 
 for filename, rows, fields in [('RIFERIMENTI_ESCLUSI.csv',exclusions,['ID','MOTIVO','RUOTA','DATA','DIM','TERNA']),('VALIDAZIONE_VS.csv',details,['RUOTA','DATA','DIM','TERNA','VS_ORIGINALE','VS_BASE','VS_CANDIDATO'])]:
  with (dest/filename).open('w',encoding='utf-8-sig',newline='') as f:
   wr=csv.DictWriter(f,fieldnames=fields,delimiter=';'); wr.writeheader(); wr.writerows(rows)
 (dest/'MODELLI_VS.json').write_text(json.dumps({'version':'R3.6.4','modelli':models},indent=2,ensure_ascii=False),encoding='utf-8')
 (dest/'APPRENDIMENTO_VS.txt').write_text('\n'.join(logs),encoding='utf-8')
 history=knowledge/'storico_calibrazioni'/datetime.now().strftime('%Y%m%d_%H%M%S_%f'); history.mkdir(parents=True)
 for n in ('RIFERIMENTI_ESCLUSI.csv','VALIDAZIONE_VS.csv','MODELLI_VS.json','APPRENDIMENTO_VS.txt'):
  p=dest/n
  if p.exists():shutil.copy2(p,history/n)
 return logs
