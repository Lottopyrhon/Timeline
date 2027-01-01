"""TIMELINE LAB R3 MULTIRUOTA — ricerca descrittiva, non software ASU.
Python 3.10+. Usa timeline_lab_r1.py e i motori originali, senza modificarli.
"""
import argparse, csv, hashlib, itertools, json, math, sys
from collections import defaultdict, Counter
from pathlib import Path
import timeline_lab_r1 as L
import timeline_r as TR

RUOTE = ('BA','CA','FI','GE','MI','NA','PA','RO','TO','VE','NZ')

def fmt(t): return '-'.join(f'{n:02d}' for n in t)
def parse(s):
    t=tuple(sorted(map(int,s.split('-'))))
    if len(t)!=3 or len(set(t))!=3 or not all(1<=n<=90 for n in t): raise ValueError(f'Terna non valida: {s}')
    return t

def write(path, fields, rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=';',extrasaction='ignore'); w.writeheader(); w.writerows(rows)

def consensus(tops):
    ts=Counter(); pairs=Counter(); nums=Counter()
    for top in tops.values():
        for row in top:
            t=parse(row['TERNA']); ts[t]+=1; pairs.update(itertools.combinations(t,2)); nums.update(t)
    out=[]
    for t,c in ts.items():
        a=sum(pairs[p] for p in itertools.combinations(t,2)); n=sum(nums[x] for x in t)
        out.append((-(6*c+2*a+n),t))
    return [t for _,t in sorted(out)[:10]]

def generate(rows, mode):
    tops={}
    for name,(_,cfg) in L.PROFILI.items():
        ris,_=TR.calcola(rows,cfg,modo=mode) if name in ('DIM06','DIM07') else L._calcola_sperimentale(rows,cfg,mode)
        vs=L._emula_vs(ris); top,_=L._top_rows(ris,vs); tops[name]=top
    return {'PREDOMINANZA':[parse(r['TERNA']) for r in tops['DIM07']], 'CONSENSO':consensus(tops)},tops

def evaluate(signals, draws, dates, wheels, horizon, nlist):
    records=[]; pairs=defaultdict(list); streak={}; previous=None
    for d in dates:
        current=set()
        for origin in wheels:
            for cls,ts in signals[d][origin].items():
                for rank,t in enumerate(ts,1):
                    for kind,combos in [('TERNA',[t]),('AMBO',list(itertools.combinations(t,2)))]:
                        for c in combos:
                            key=(origin,cls,kind,c); pairs[(d,origin,cls,kind,c)].append((rank,t)); current.add(key)
        for key in current: streak[key]=streak.get(key,0)+1
        streak={k:v for k,v in streak.items() if k in current}
        for (day,origin,cls,kind,c),sources in list(pairs.items()):
            if day!=d: continue
            for dest in wheels:
                future=[r for r in draws[dest] if r[0]>d][:horizon]
                for i in range(1,horizon+1):
                    available=len(future)>=i; hit=available and set(c)<=set(future[i-1][1]); key=(origin,cls,kind,c)
                    records.append(dict(DATA_ORIGINE=d,RUOTA_ORIGINE=origin,CLASSIFICA=cls,TIPO=kind,COMBINAZIONE=fmt(c),RUOTA_ESITO=dest,COLPO=i,DATA_ESITO=future[i-1][0] if available else '',DISPONIBILE=int(available),ESITO=int(hit) if available else '',PERSISTENZA=streak[key],TERNE_SORGENTI='|'.join(fmt(t) for _,t in sources),RANGHI='|'.join(str(r) for r,_ in sources)))
    return records,pairs

def report(signals,draws,dates,wheels,horizon,out):
    out.mkdir(parents=True,exist_ok=True)
    records,pairs=evaluate(signals,draws,dates,wheels,horizon,None)
    fields=list(records[0]) if records else ['DATA_ORIGINE','RUOTA_ORIGINE','CLASSIFICA','TIPO','COMBINAZIONE','RUOTA_ESITO','COLPO','DATA_ESITO','DISPONIBILE','ESITO','PERSISTENZA','TERNE_SORGENTI','RANGHI']
    write(out/'07_08_ESITI_TERNE_AMBI.csv',fields,records)
    originrows=[]; overlap=[]; persistent=[]; cross=[]
    prev={}
    for d in dates:
        for w in wheels:
            for cls,ts in signals[d][w].items():
                for i,t in enumerate(ts,1): originrows.append(dict(DATA=d,RUOTA=w,CLASSIFICA=cls,RANGO=i,TERNA=fmt(t)))
        for kind in ('TERNA','AMBO'):
            by=defaultdict(list)
            for (day,w,cls,k,c),src in pairs.items():
                if day==d and k==kind: by[c].append((w,cls,src))
            for c,srcs in sorted(by.items()):
                ws=sorted({w for w,_,_ in srcs}); cs=sorted({cl for _,cl,_ in srcs})
                cross.append(dict(DATA=d,TIPO=kind,COMBINAZIONE=fmt(c),N_RUOTE=len(ws),RUOTE='|'.join(ws),N_CLASSIFICHE=len(cs),CLASSIFICHE='|'.join(cs),N_ORIGINI=len(srcs)))
                if len(ws)>1: overlap.append(cross[-1])
                for w,cl,_ in srcs:
                    key=(w,cl,kind,c); s=prev.get(key,0)+1
                    persistent.append(dict(DATA=d,RUOTA=w,CLASSIFICA=cl,TIPO=kind,COMBINAZIONE=fmt(c),PERSISTENZA=s,N_RUOTE=len(ws)))
        prev={(r['RUOTA'],r['CLASSIFICA'],r['TIPO'],tuple(map(int,r['COMBINAZIONE'].split('-')))):r['PERSISTENZA'] for r in persistent if r['DATA']==d}
    write(out/'01_CLASSIFICHE_TUTTE_RUOTE.csv',['DATA','RUOTA','CLASSIFICA','RANGO','TERNA'],originrows)
    write(out/'04_05_COMBINAZIONI_COMUNI.csv',['DATA','TIPO','COMBINAZIONE','N_RUOTE','RUOTE','N_CLASSIFICHE','CLASSIFICHE','N_ORIGINI'],overlap)
    write(out/'02_03_CONFRONTO_TERNE_AMBI.csv',['DATA','TIPO','COMBINAZIONE','N_RUOTE','RUOTE','N_CLASSIFICHE','CLASSIFICHE','N_ORIGINI'],cross)
    write(out/'06_PERSISTENZA.csv',['DATA','RUOTA','CLASSIFICA','TIPO','COMBINAZIONE','PERSISTENZA','N_RUOTE'],persistent)
    agg=defaultdict(lambda:[0,0]); matrix=defaultdict(lambda:[0,0])
    for r in records:
        if not r['DISPONIBILE']: continue
        for key,store in [((r['TIPO'],r['CLASSIFICA'],r['COLPO']),agg),((r['TIPO'],r['RUOTA_ORIGINE'],r['RUOTA_ESITO'],r['COLPO']),matrix)]:
            store[key][0]+=1; store[key][1]+=r['ESITO']
    stat=[]; mat=[]
    for (kind,cls,i),(n,h) in sorted(agg.items()):
        p=math.comb(5,2)/math.comb(90,2) if kind=='AMBO' else math.comb(5,3)/math.comb(90,3)
        stat.append(dict(TIPO=kind,CLASSIFICA=cls,COLPO=i,PROVE=n,ESITI=h,PCT=round(100*h/n,4),BASE_PCT=round(100*p,6),ATTESI=round(n*p,4),RAPPORTO=round(h/(n*p),4)))
    for (kind,ori,dest,i),(n,h) in sorted(matrix.items()):
        mat.append(dict(TIPO=kind,RUOTA_ORIGINE=ori,RUOTA_ESITO=dest,COLPO=i,PROVE=n,ESITI=h,PCT=round(100*h/n,4)))
    write(out/'09_MATRICE_ORIGINE_DESTINAZIONE.csv',['TIPO','RUOTA_ORIGINE','RUOTA_ESITO','COLPO','PROVE','ESITI','PCT'],mat)
    write(out/'10_11_STATISTICHE_BASE_CASUALE.csv',['TIPO','CLASSIFICA','COLPO','PROVE','ESITI','PCT','BASE_PCT','ATTESI','RAPPORTO'],stat)
    return len(records)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archivio',required=True); p.add_argument('--data',required=True,help='Data finale elaborazione gg/mm/aaaa')
    p.add_argument('--date',nargs='+',help='Date esplicite gg/mm/aaaa'); p.add_argument('--ultime',type=int,default=1)
    p.add_argument('--ruote',nargs='+',default=list(RUOTE)); p.add_argument('--colpi',type=int,default=3); p.add_argument('--popolazione',choices=['860','completa'],default='860'); p.add_argument('--output',default='RISULTATI_LAB_R3'); p.add_argument('--escludi-data',action='store_true'); a=p.parse_args()
    if a.ultime<1 or a.colpi<1: p.error('ultime e colpi devono essere positivi')
    wheels=tuple(TR.ruota(w) for w in a.ruote)
    if len(set(wheels))!=len(wheels): p.error('Ruote duplicate')
    data,sha=TR.carica(a.archivio); end=TR.data_iso(a.data)
    if a.date:
        dates=sorted({TR.data_iso(x) for x in a.date})
        if len(dates)!=len(a.date) or dates[-1]>end: p.error('Date duplicate o successive alla data finale')
    else:
        common=set.intersection(*(set(r[0] for r in data[w]) for w in wheels)); dates=sorted(d for d in common if d<=end)[-a.ultime:]
        if len(dates)!=a.ultime or dates[-1]!=end: p.error('Data finale assente o numero date comuni insufficiente')
    signals={}; audit={}
    for d in dates:
        signals[d]={}; audit[str(d)]={}
        for w in wheels:
            if not any(r[0]==d for r in data[w]): raise ValueError(f'{w}: data {d} non attiva')
            rows=[r for r in data[w] if r[0]<d or (not a.escludi_data and r[0]==d)]
            if not rows: raise ValueError(f'{w}: storico vuoto')
            print(f'{d} {w}: calcolo 6 profili',flush=True)
            signals[d][w],_=generate(rows,a.popolazione)
    out=Path(a.output); n=report(signals,data,dates,wheels,a.colpi,out)
    manifest={'laboratorio':'TIMELINE LAB R3 MULTIRUOTA','versione':'1.0','archivio_sha256':sha,'date':[str(d) for d in dates],'ruote':wheels,'colpi':a.colpi,'popolazione':a.popolazione,'includi_data':not a.escludi_data,'righe_esito':n,'vs':'EMULATO, non ASU','audit_eventi':'Non eseguito in R3; motori R1 riutilizzati','persistenza':'consecutiva tra date selezionate, non necessariamente calendario completo','baseline':'ipergeometrica per singola estrazione; non test di significativita','note':'Esiti mancanti non contati; deduplicazione per data/origine/classifica/combinazione/destinazione/colpo; nessuna modifica R408.'}
    (out/'LAB_R3_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(manifest,ensure_ascii=False,indent=2)); print('OUTPUT:',out.resolve())
if __name__=='__main__':
    try: main()
    except (ValueError,OSError,RuntimeError,AssertionError) as e: raise SystemExit(f'ERRORE LAB R3: {e}')
