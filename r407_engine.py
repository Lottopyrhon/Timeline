"""R407: integrazione sperimentale del V.S. EMULATO come terzo motore indipendente.
Non ricostruisce né dichiara di calcolare il V.S. originale ASU.
La base R406 resta invariata: 80% punteggio strutturale R406 + 20% rango V.S. emulato.
"""
from pathlib import Path
import hashlib, json, tempfile, contextlib, io, csv
from itertools import combinations
import esito_finale as E
import timeline_r
import vs_emulatore_v12

BASE=Path(__file__).resolve().parent
CACHE=BASE/'cache_r407_vs'
PESO_BASE=.80
PESO_VS=.20

def classifica_vs(righe, dim, chiave):
    CACHE.mkdir(exist_ok=True)
    path=CACHE/(chiave+f'_D{dim}.json')
    if path.is_file():
        try: return json.loads(path.read_text(encoding='utf-8'))
        except Exception: pass
    ris,_=timeline_r.calcola(righe,dim)
    with tempfile.TemporaryDirectory() as t:
        src=Path(t)/'features.csv'; dst=Path(t)/'vs.csv'
        timeline_r.scrivi_csv(src,ris)
        with contextlib.redirect_stdout(io.StringIO()): vs_emulatore_v12.calcola(src,dst)
        with dst.open(encoding='utf-8-sig',newline='') as f:
            out={r['terna']:int(r['VS_EMULATO']) for r in csv.DictReader(f,delimiter=';')}
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(out),encoding='utf-8'); tmp.replace(path)
    return out

def _percentili(vs):
    return E.percentili(vs)

def _chiave(righe,dim,ruota):
    raw=ruota+'|'+str(dim)+'|'+repr([(str(d),n) for d,n in righe])
    return hashlib.sha256(raw.encode()).hexdigest()[:24]

def _dettaglio(s, v6, v7):
    p6=_percentili(v6); p7=_percentili(v7)
    righe=s.get('classifica',[])
    # Confronto sui candidati strutturali R406, non su una terna scelta a posteriori.
    candidates=[]
    for r in righe:
        t=r[4]
        if t in p6 and t in p7:
            vs=(p6[t]+p7[t])/2
            score=PESO_BASE*float(r[0])+PESO_VS*vs
            candidates.append((score,vs,r))
    if not candidates:
        raise ValueError('Nessuna terna comune tra R406 e V.S. emulato DIM06/DIM07.')
    candidates.sort(key=lambda x:(-x[0],x[2][4]))
    total,vs_score,best=candidates[0]
    t=best[4]; nums=tuple(map(int,t.split('-')))
    ac={x['n']:x['score'] for x in s.get('ac_righe',[])}
    ambo=max(combinations(nums,2),key=lambda q:(sum(ac.get(n,0) for n in q),tuple(-n for n in q)))
    ambata=max(nums,key=lambda n:(ac.get(n,0),-n))
    s=dict(s)
    s.update(terna=t,ambo='-'.join(f'{n:02}' for n in ambo),estratto=f'{ambata:02}',
             punti_base=float(best[0]),vs_emulato_terna=v6.get(t),vs_emulato_dim07=v7.get(t),
             vs_rango=vs_score,punti=total,metodo_r407=f'{PESO_BASE:.0%} R406 + {PESO_VS:.0%} V.S. emulato',
             classifica_r407=[(round(sc,8),round(vs,8),r[4],v6[r[4]],v7[r[4]],float(r[0]),*r[1:4],*r[5:]) for sc,vs,r in candidates])
    return s

def finale(dati,ruote,data,escludi,stop,progresso):
    base=E.finale(dati,ruote,data,escludi,'STRUTTURALE',stop,progresso,'entrambe')
    if base is None: return None
    out={}
    for i,w in enumerate(ruote,1):
        if stop.is_set(): return None
        righe=E.righe_fino(dati,w,data,escludi)
        key=_chiave(righe,6,w)
        v6=classifica_vs(righe,6,key); v7=classifica_vs(righe,7,key)
        out[w]=_dettaglio(base[w],v6,v7)
        progresso(len(ruote)+i,len(ruote)*2)
    return out

def esporta(out,data,ris,regola,escludi):
    import csv
    from pathlib import Path
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    w=E.migliore_ruota(ris); s=ris[w]
    def write(name,header,rows):
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.writer(f,delimiter=';'); wr.writerow(header); wr.writerows(rows)
    write('R408_ESITO_PREDOMINANTE.csv',['DATA','RUOTA','TERNA','AMBO','AMBATA','SCORE_R407','SCORE_R406','VS_EMULATO_DIM06','VS_EMULATO_DIM07','RANGO_VS','METODO'],[[data,w,s['terna'],s['ambo'],s['estratto'],s['punti'],s['punti_base'],s['vs_emulato_terna'],s['vs_emulato_dim07'],s['vs_rango'],s['metodo_r407']]])
    write('R408_CONFRONTO_RUOTE.csv',['RUOTA','TERNA','AMBO','AMBATA','SCORE_R407','SCORE_R406','RANGO_VS'],[[k,v['terna'],v['ambo'],v['estratto'],v['punti'],v['punti_base'],v['vs_rango']] for k,v in sorted(ris.items(),key=lambda x:-x[1]['punti'])])
    write('R408_CLASSIFICA_'+w+'.csv',['POS','SCORE_R407','RANGO_VS','TERNA','VS_EMULATO_DIM06','VS_EMULATO_DIM07','SCORE_R406','AC','CONVERGENZA','ACCORDO','SUPPORTO_AMBI','CONSENSO'],[[i,*r] for i,r in enumerate(s['classifica_r407'],1)])
    return out
