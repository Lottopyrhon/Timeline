"""Audit VS R3.6.2: selezione dinamica, risultati e riferimenti opzionali."""
import csv, json
from datetime import datetime
from pathlib import Path
import audit_cache_r361 as cache
import audit_mattia_acquafresca as legacy

def csv_out(path, rows):
    fields = ['RUOTA','DATA','DIM','INCLUDE_DATA','STATO','TERNE','VS_MIN','VS_MAX',
              'TERNA_MAX','TERNA_MIN','TERNA_RIF','VS_RIF_EMU','VS_NOTO','SCARTO',
              'POS_DESC_RIF','POS_ASC_RIF','CACHE','ERRORE']
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=';',extrasaction='ignore')
        w.writeheader(); w.writerows(rows)

def esegui(folder,dest,arch,data,ruote,dims,escludi,stop,progress,refs=None):
    folder,dest=Path(folder),Path(dest)
    folder.mkdir(parents=True,exist_ok=True); dest.mkdir(parents=True,exist_ok=True)
    date=datetime.strptime(data,'%d/%m/%Y').strftime('%d/%m/%Y')
    reference={}
    if refs and Path(refs).is_file():
        for r in legacy.read(Path(refs)):
            reference.setdefault((r['RUOTA'].upper(),r['DATA'],int(r['DIM'])),[]).append(r)
    results=[]; errors=[]; total=0
    for wheel in ruote:
        for dim in dims:
            if stop.is_set(): break
            total+=1
            base=dict(RUOTA=wheel,DATA=date,DIM=dim,INCLUDE_DATA=not escludi)
            try:
                path,status=cache.ensure(folder,arch,date,wheel,dim,escludi)
                rows=legacy.read(path)
                vals=[(legacy.terna(legacy.pick(r,'TERNA')),legacy.value(r,'VS')) for r in rows]
                if len(vals)!=860 or any(t is None or v is None for t,v in vals) or len({t for t,v in vals})!=860:
                    raise ValueError('Classifica non valida: attese 860 terne uniche con V.S.')
                desc=sorted(vals,key=lambda x:(-x[1],x[0])); asc=sorted(vals,key=lambda x:(x[1],x[0]))
                refs_here=reference.get((wheel,date,dim),[]) or [None]
                for ref in refs_here:
                    row=dict(base,STATO='OK',TERNE=len(vals),VS_MIN=asc[0][1],VS_MAX=desc[0][1],
                             TERNA_MIN='-'.join(map(str,asc[0][0])),TERNA_MAX='-'.join(map(str,desc[0][0])),CACHE=status)
                    if ref:
                        t=legacy.terna(ref['TERNA']); known=legacy.number(ref.get('VS_ORIGINALE',''))
                        found=next(((i,v) for i,(tt,v) in enumerate(desc,1) if tt==t),None)
                        row.update(TERNA_RIF=ref['TERNA'],VS_NOTO='' if known is None else known)
                        if found:
                            i,v=found; row.update(VS_RIF_EMU=v,POS_DESC_RIF=i,
                                POS_ASC_RIF=next(j for j,(tt,_) in enumerate(asc,1) if tt==t),
                                SCARTO='' if known is None else abs(v-known))
                        else: row['STATO']='RIFERIMENTO_NON_TROVATO'
                    results.append(row)
                progress(total,wheel,dim,status)
            except Exception as e:
                msg=f'{wheel} DIM{dim:02d}: {e}'
                errors.append(msg); results.append(dict(base,STATO='ERRORE',ERRORE=str(e)))
                progress(total,wheel,dim,'ERRORE')
    path=dest/'AUDIT_VS_R362.csv'
    csv_out(path,results)
    (dest/'AUDIT_VS_R362.json').write_text(json.dumps({'risultati':results,'errori':errors,'interrotto':stop.is_set(),'nota':'V.S. emulato, non originale ASU'},indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    return [r for r in results if r['STATO']!='ERRORE'],errors,path
