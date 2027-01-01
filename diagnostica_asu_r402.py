"""Diagnostica multiruota; nessuna formula originale certificata."""
import csv,json
from pathlib import Path
import timeline_r as motore
import vs_lab_r400 as lab
FIELDS=['ruota','data','dim','modalita','terna','tipo','indice','locale','riferimento','delta']

def esegui(path,day,ruote,dims,benchmark=True):
 data,sha=motore.carica(path); date=motore.data_iso(day); details=[]; lines=['DIAGNOSTICA GENERALE ASU R402',f'SHA256 {sha}',f'Data richiesta {day}; ruote {", ".join(ruote)}; DIM {dims}']
 if benchmark:
  lines+=['','BENCHMARK STORICI (separati dalla data richiesta)', 'Napoli: riferimento completo non incluso in questa patch; nessun confronto automatico.']
  for w,d,t,s in [('BA','22/12/2026',(21,44,61),(2,7,13,21,27,42)),('FI','05/09/2026',(9,78,89),(4,7,11,18,27,43)),('RO','18/06/2026',(11,63,64),(4,11,18,26,33,141))]:
   if w not in ruote: continue
   dim=7 if w=='RO' else 6
   if dim not in dims: continue
   expected={'S':s}
   if w=='RO': expected.update(T=(8,19,29,40,50,235),P=(720,))
   date0=motore.data_iso(d)
   for inc in (True,False):
    mode='INCLUSA' if inc else 'ESCLUSA'; rows=[r for r in data[w] if r[0]<date0 or (inc and r[0]==date0)]
    try:
     a,b,p=lab.spatial_from_archive(rows,dim,t); actual={'S':a,'T':b,'P':(sum(p),) if all(x is not None for x in p) else (None,)}
     for kind,vals in actual.items():
      ref=expected.get(kind,()); ok=tuple(vals)==tuple(ref) if ref else None
      lines.append(f'{w} DIM{dim} {mode} {kind}: {"COINCIDE" if ok else "DIFFERISCE" if ok is False else "NON CERTIFICATO"}')
      for i,v in enumerate(vals):
       e=ref[i] if i<len(ref) else None
       details.append([w,d,dim,mode,'-'.join(map(str,t)),kind,i+1,v,e,v-e if v is not None and e is not None else None])
    except Exception as exc: lines.append(f'{w} DIM{dim} {mode}: ERRORE {exc}')
 lines+=['','DATA RICHIESTA: calcolo separato, non confronto ASU']
 for w in ruote:
  for dim in dims:
   for inc in (True,False):
    mode='INCLUSA' if inc else 'ESCLUSA'; rows=[r for r in data[w] if r[0]<date or (inc and r[0]==date)]
    try:
     result,popolazione=motore.calcola(rows,dim)
     if len(result)!=popolazione: raise ValueError(f'Risultati incompleti: {len(result)}/{popolazione}')
     lines.append(f'{w} DIM{dim} {mode}: {len(result)}/{popolazione} terne calcolate')
     for r in result:
      for kind,vals in [('S',r['spaziali']),('T',r['temporali']),('P',(r['peso'],))]:
       for i,v in enumerate(vals): details.append([w,day,dim,mode,r['terna'],kind,i+1,v,None,None])
    except Exception as exc: lines.append(f'{w} DIM{dim} {mode}: ERRORE {exc}')
 lines.append('V.S. originale: NON CERTIFICATO. Riferimenti applicati solo dove disponibili; non extrapolati tra ruote.')
 return '\n'.join(lines),details

def salva(path,rows):
 with open(path,'w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f); w.writerow(FIELDS); w.writerows(rows)
