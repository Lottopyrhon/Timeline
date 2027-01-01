"""R405: audit indipendente Roma DIM07. Python 3.10+; nessuna dipendenza."""
import argparse,csv,hashlib,inspect
from pathlib import Path
from datetime import datetime
CASE_DATE=datetime(2026,6,18).date()
TERNA=(11,63,64)
WINDOWS={6:(5,12,24,36,48,72),7:(12,24,36,48,60,232)}
REF={'S':(4,11,18,26,33,141),'T':(8,19,29,40,50,235),'P':720}
NAMES=dict(zip(('BARI','CAGLIARI','FIRENZE','GENOVA','MILANO','NAPOLI','PALERMO','ROMA','TORINO','VENEZIA','NAZIONALE'),('BA','CA','FI','GE','MI','NA','PA','RO','TO','VE','NZ')))
def load(path):
    raw=Path(path).read_bytes(); rows=[]; seen=set()
    for i,line in enumerate(raw.decode('utf-8-sig').splitlines(),1):
        if not line.strip(): continue
        a=line.split()
        if len(a)!=7: raise ValueError(f'Riga {i}: attesi 7 campi')
        d=None
        for fmt in ('%d/%m/%Y','%d-%m-%Y','%Y-%m-%d'):
            try: d=datetime.strptime(a[0],fmt).date(); break
            except ValueError: pass
        if d is None: raise ValueError(f'Data riga {i}: {a[0]}')
        w=NAMES.get(a[1].upper(),a[1].upper()); key=(d,w)
        if key in seen: raise ValueError(f'Duplicato {key}')
        seen.add(key); nums=tuple(map(int,a[2:]))
        if not any(nums): continue
        if len(set(nums))!=5 or not all(1<=n<=90 for n in nums): raise ValueError(f'Numeri riga {i}')
        if w=='RO': rows.append((d,nums))
    return sorted(rows),hashlib.sha256(raw).hexdigest()
def independent(rows,dim):
    draws=[set(x) for _,x in reversed(rows)]; s=[]; t=[]
    for f in WINDOWS[dim]:
        width=dim
        if len(draws)<f*width: raise ValueError(f'Storico insufficiente: servono {f*width} estrazioni')
        blocks=[draws[i:i+width] for i in range(0,f*width,width)]
        s.append(sum(any(set(TERNA)&draw for draw in block) for block in blocks))
        t.append(sum(sum(n in draw for n in TERNA) for draw in draws[:f*width]))
    weights=[next((i for i in range(1,len(draws)+1) if sum(n in x for x in draws[:i])==10),None) for n in TERNA]
    return s,t,weights
def run(path,out,mode):
    rows,sha=load(path)
    if not any(d==CASE_DATE for d,_ in rows): raise ValueError('Roma 18/06/2026 assente')
    if mode=='inclusa': rows=[r for r in rows if r[0]<=CASE_DATE]
    else: rows=[r for r in rows if r[0]<CASE_DATE]
    if not rows: raise ValueError('Storico vuoto')
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    records=[]; summary=['R405 | ROMA 18/06/2026 | 11-63-64',f'SHA256: {sha}',f'Taglio: {mode}; ultima estrazione usata: {rows[-1][0]}','Riferimento ASU riportato, non verificato direttamente. V.S. 2136 e 199 discordanti: non usati.','Metodo indipendente: blocchi non sovrapposti di dimensione d; non certificato ASU.']
    for dim in (6,7):
        s,t,p=independent(rows,dim)
        summary.append(f'DIM{dim:02d}: S={s}; T={t}; P={p}; somma={sum(p) if None not in p else None}')
        for kind,vals in [('S',s),('T',t),('P_individuale',p)]:
            for j,v in enumerate(vals):
                ref=REF[kind][j] if dim==7 and kind in ('S','T') else None
                records.append(dict(dimensione=dim,componente=kind,indice=j+1,locale=v,riferimento=ref,differenza=v-ref if v is not None and ref is not None else None,stato=('COINCIDE' if v==ref else 'DIFF') if ref is not None else 'NON_CONFRONTATO'))
        total=sum(p) if None not in p else None; ref=REF['P'] if dim==7 else None
        records.append(dict(dimensione=dim,componente='P_totale',indice=1,locale=total,riferimento=ref,differenza=total-ref if total is not None and ref is not None else None,stato=('COINCIDE' if total==ref else 'DIFF') if ref is not None else 'NON_CONFRONTATO'))
    for kind in ('S','T','P_totale'):
        subset=[r for r in records if r['dimensione']==7 and r['componente']==kind]
        summary.append(f'DIM07 {kind}: {sum(r["stato"]=="COINCIDE" for r in subset)}/{len(subset)}')
    summary+=['Peso tutte 82: non calcolato. F03/F04: non calcolate.','DIM06 qui e baseline indipendente, non il motore Mattia verificato.']
    with (out/'roma_r405.csv').open('w',newline='',encoding='utf-8-sig') as f:
        wr=csv.DictWriter(f,fieldnames=list(records[0]),delimiter=';');wr.writeheader();wr.writerows(records)
    (out/'roma_r405.txt').write_text('\n'.join(summary)+'\n',encoding='utf-8')
    return '\n'.join(summary)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('archivio');a.add_argument('--taglio',choices=['inclusa','esclusa'],default='inclusa');a.add_argument('--output',default='risultati_R405')
    x=a.parse_args();print(run(x.archivio,x.output,x.taglio))
