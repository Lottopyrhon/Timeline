"""Audit prospettico; classifiche E.Q certificate e regole AC sperimentali."""
import csv, json, math, bisect, time
from pathlib import Path
import timeline_r, audit_cache_r361, eq_dim
from algoritmica_engine import famiglie,audit_simmetrici
from ac_r14 import analyze as ac_analyze, signals as ac_signals, sorted_rows as ac_sorted
from timeline_convergenza import gruppi,scegli,budget_comune
from itertools import combinations

def stato_esito(origin, indice, lunghezza):
    if origin < 0: return "N/D - storico origine insufficiente"
    if indice+1 >= lunghezza: return "N/D - in attesa esito successivo"
    return None

def confronti(cases,k):
    def aggregate(items, groups, qfn):
        out={g:dict(casi=0,terne=0,riscontri=0,ambate=0,ambi=0,terne_esatte=0) for g in groups}
        for c in items:
            q=qfn(c)
            if q<1: continue
            for g in groups:
                for t in c['GROUPS'][g][:q]:
                    hit=len(set(t)&c['ACTUAL']); v=out[g]; v['terne']+=1; v['riscontri']+=int(hit>0)
                    v['ambate']+=int(hit==1); v['ambi']+=int(hit==2); v['terne_esatte']+=int(hit==3)
                out[g]['casi']+=1
        return out
    eligible=[c for c in cases if c['Q']>0]
    globalq=min((c['Q'] for c in eligible),default=0)
    fixed=aggregate([c for c in cases if c['Q']==k], 'ABCD', lambda c:k)
    adaptive=aggregate(eligible,'ABCD',lambda c:c['Q'])
    common=aggregate(eligible,'ABCD',lambda c:globalq)
    pairs={}
    for a,b in combinations('ABCD',2):
        sub=[c for c in cases if min(k,len(c['GROUPS'][a]),len(c['GROUPS'][b]))>0]
        pairs[a+b]=aggregate(sub,a+b,lambda c:min(k,len(c['GROUPS'][a]),len(c['GROUPS'][b])))
    return dict(budget_fisso=fixed,budget_adattivo=adaptive,budget_comune_periodo=common,budget_comune=globalq,esclusi_zero=len(cases)-len(eligible),distribuzione={str(q):sum(c['Q']==q for c in cases) for q in sorted({c['Q'] for c in cases})},coppie=pairs)

def mostra_confronti(cases, comparison, k, emit):
    emit('══════════ CONFRONTO A PARI BUDGET — PRE-ESITO ══════════')
    emit(f'Casi verificati: {len(cases)} | senza 4 gruppi disponibili: {comparison["esclusi_zero"]}')
    emit('Distribuzione budget comune per caso: '+str(comparison['distribuzione']))
    for label,key in ((f'FISSO {k} (4 gruppi)', 'budget_fisso'),('ADATTIVO uguale per caso (esplorativo)','budget_adattivo'),(f'COMUNE periodo = {comparison["budget_comune"]} (casi eleggibili)','budget_comune_periodo')):
        emit(label)
        for g,v in comparison[key].items():
            pct=100*v['riscontri']/v['terne'] if v['terne'] else 0
            emit(f' {g}: {v["riscontri"]}/{v["terne"]} ({pct:.2f}%) | casi {v["casi"]} | ambate {v["ambate"]} ambi {v["ambi"]} terne {v["terne_esatte"]}' if v['terne'] else f' {g}: N/D (nessun caso con budget richiesto)')
    emit('COPPIE A PARI BUDGET (stessi casi per ciascuna coppia; campioni diversi tra coppie)')
    for pair,vals in comparison['coppie'].items():
        emit(pair+': '+' | '.join(f'{g} {v["riscontri"]}/{v["terne"]}' if v['terne'] else f'{g} N/D' for g,v in vals.items()))
    emit('ESITI PIÙ INTERESSANTI — riscontri esatti, ambi, poi copertura (selezione fissata prima)')
    events=[]
    for c in cases:
        for g,ts in c['GROUPS'].items():
            for rank,t in enumerate(ts[:k],1):
                hits=sorted(set(t)&c['ACTUAL'])
                if hits: events.append((len(hits),c,g,rank,t,hits))
    events.sort(key=lambda x:(-x[0],x[1]['DATA'],x[1]['RUOTA'],x[2],x[3]))
    for h,c,g,rank,t,hits in events[:30]:
        emit(f'{c["RUOTA"]} {c["DATA"]} → {c["ESITO"]} | {g} #{rank} | {eq_dim.fmt(t)} | usciti {','.join(f'{n:02d}' for n in sorted(c['ACTUAL']))} → {",".join(f"{n:02d}" for n in hits)} ({"AMBATA" if h==1 else "AMBO" if h==2 else "TERNA"})')
    if not events: emit('Nessun riscontro disponibile nei gruppi selezionati.')
    return events

def run(arch,ruote,start,end,out,escludi=False,progress=None,stop=None,k=10):
    emit=progress or (lambda x:None); data,sha=timeline_r.carica(arch); out=Path(out);out.mkdir(parents=True,exist_ok=True)
    start,end=timeline_r.data_iso(start),timeline_r.data_iso(end)
    if start>end or not 1<=k<=100: raise ValueError('Date o budget non validi')
    calendar=sorted({d for w in data for d,_ in data[w]}); calidx={d:i for i,d in enumerate(calendar)}
    dicts={w:dict(data[w]) for w in data}; archive=[(d,{w:dicts[w][d] for w in data if d in dicts[w]}) for d in calendar]
    records=[]; errors=[]; nd=[]; sim=[]; ac_records=[]; rank_records=[]; comparable_dates=0; cases=[]; total=sum(start<=d<=end for w in ruote for d,_ in data[w]); done=0; cancelled=False
    for w in ruote:
        h=data[w]; dates=[x[0] for x in h]
        if not (stop and stop.is_set()): sim.extend(dict(RUOTA=w,**r) for r in audit_simmetrici(h,start,end))
        for i,(d,draw) in enumerate(h):
            if not start<=d<=end: continue
            emit(f'Avvio {done+1}/{total} | {w} {d} | preparazione DIM06/DIM07')
            if stop and stop.is_set(): cancelled=True;break
            done+=1
            try:
                origin=i-1 if escludi else i
                status=stato_esito(origin,i,len(h))
                if status:
                    nd.append([w,str(d),status]); emit(f'{done}/{total} {w} {d}: {status}'); continue
                paths=[audit_cache_r361.ensure(out/'cache',arch,d.strftime('%d/%m/%Y'),w,dim,escludi,archive_sha=sha)[0] for dim in (6,7)]
                a,b=map(eq_dim.load,paths)
                ac_end=calidx[d]-int(escludi); ac=ac_analyze(archive,ac_end,w,stop=stop,progress=lambda n,total:emit(f'{w} {d} | formule AC {n}/{total} ({100*n/total:.0f}%)'));  sig=ac_signals(ac); groups=gruppi(a,b,sig,k); chosen=scegli(groups,k); actual=set(h[i+1][1]);
                for metric in ('a','c','score'):
                    for rank,row in enumerate(ac_sorted(ac,metric)[:6],1):
                        rank_records.append([w,str(d),metric,rank,row['n'],row['forms'],row['structures'],round(row['score'],4)])
                for rank,row in enumerate(ac_sorted(ac)[:6],1):
                    ac_records.append(dict(RUOTA=w,DATA=str(d),RANGO=rank,AMBA=row['n'],ALG=round(row['a'],4),CONV=round(row['c'],4),SCORE=round(row['score'],4),FORMULE=row['forms'],LORDE=row['gross'],STRUTTURE=row['structures'],SUPPORTI='|'.join(row['supports']),OOS_SI=row['oh'],OOS_DEN=row['od'],OOS_INCOMPLETI=row['oi'],ESEMPIO=str(row['example']),LORDE_SCANSIONATE=ac['gross'],DISTINTE_SCANSIONATE=ac['unique'],TRAIN='|'.join(str(calendar[x]) for x in ac['train']),TEST='|'.join(str(calendar[x]) for x in ac['test']),ESITO_SUCCESSIVO=int(row['n'] in actual)))
                matched=all(len(ts)==k for ts in chosen.values()); comparable_dates+=int(matched)
                q=budget_comune(groups,k)
                cases.append(dict(RUOTA=w,DATA=str(d),ESITO=str(h[i+1][0]),ACTUAL=actual,GROUPS=groups,Q=q))
                for g,ts in chosen.items():
                    if not ts: continue
                    records.append(dict(RUOTA=w,DATA=str(d),ESITO=str(h[i+1][0]),GRUPPO=g,BUDGET=k,COMPARABILE=matched,POPOLAZIONE=len(groups[g]),SELEZIONE='|'.join(eq_dim.fmt(t) for t in ts),RISCONTRI=sum(bool(set(t)&actual) for t in ts),COPERTURA=len(ts),AMBATE=sum(len(set(t)&actual)==1 for t in ts),AMBI=sum(len(set(t)&actual)==2 for t in ts),TERNE_ESATTE=sum(len(set(t)&actual)==3 for t in ts),DETTAGLIO=' | '.join(eq_dim.fmt(t)+' → '+','.join(f'{n:02d}' for n in sorted(set(t)&actual)) for t in ts if set(t)&actual)))
                emit(f'{done}/{total} {w} {d} | gruppi: '+ ' '.join(f'{g}={len(ts)}' for g,ts in groups.items())+' | casi verificati '+str(len(cases))+' | errori '+str(len(errors)))
            except InterruptedError:
                cancelled=True; emit('Interruzione richiesta; salvataggio risultati parziali.'); break
            except Exception as e:
                import traceback
                detail=traceback.format_exc(); errors.append([w,str(d),detail]);emit(f'{done}/{total} {w} {d}: {detail}')
        if cancelled: break
    with (out/'CONGIUNTO_AC_CLASSIFICHE.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f,delimiter=';'); wr.writerow(['RUOTA','DATA','METRICA','RANGO','AMBA','FORMULE','STRUTTURE','SCORE']); wr.writerows(rank_records)
    with (out/'CONGIUNTO_AC_R14.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=['RUOTA','DATA','RANGO','AMBA','ALG','CONV','SCORE','FORMULE','LORDE','STRUTTURE','SUPPORTI','OOS_SI','OOS_DEN','OOS_INCOMPLETI','ESEMPIO','LORDE_SCANSIONATE','DISTINTE_SCANSIONATE','TRAIN','TEST','ESITO_SUCCESSIVO'],delimiter=';'); wr.writeheader(); wr.writerows(ac_records)
    with (out/'CONGIUNTO.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=['RUOTA','DATA','ESITO','GRUPPO','BUDGET','COMPARABILE','POPOLAZIONE','SELEZIONE','RISCONTRI','COPERTURA','AMBATE','AMBI','TERNE_ESATTE','DETTAGLIO'],delimiter=';');wr.writeheader();wr.writerows(records)
    with (out/'CONGIUNTO_ND.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f,delimiter=';'); wr.writerow(['RUOTA','DATA','STATO']); wr.writerows(nd)
    emit(f'Date senza esito/origine: {len(nd)} | errori tecnici: {len(errors)}')
    with (out/'CONGIUNTO_ERRORI.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f,delimiter=';');wr.writerow(['RUOTA','DATA','ERRORE']);wr.writerows(errors)
    with (out/'CONGIUNTO_SIMMETRICI.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=['RUOTA','DATA','AMBO','DISPONIBILI','DATA_SESTO','COMPONENTI','ESITO','DETTAGLIO'],delimiter=';');wr.writeheader();wr.writerows(sim)
    emit(f'Simmetrici dicembre: {len(sim)} eventi; completi {sum(r["ESITO"]!="N/D" for r in sim)}')
    summary={'completo':not cancelled and done==total,'date_comparabili':comparable_dates,'errori':len(errors),'non_disponibili':len(nd),'periodo':[str(start),str(end)],'ruote':ruote,'budget':k,'orizzonte':1,'regole':'AC R1.4 porting Python, non motore originale ASU','baseline_random_terne':1-math.comb(87,5)/math.comb(90,5),'nota':'Riscontri terne con almeno un estratto; baseline per singola terna, non per gruppo.'}
    for g in 'ABCD':
        subset=[r for r in records if r['GRUPPO']==g]; summary[g]={'casi':len(subset),'riscontri':sum(r['RISCONTRI'] for r in subset),'terne':sum(r['COPERTURA'] for r in subset)}
        matched_rows=[r for r in subset if r['COMPARABILE']]; summary[g]['pari_budget']={'casi':len(matched_rows),'riscontri':sum(r['RISCONTRI'] for r in matched_rows),'terne':sum(r['COPERTURA'] for r in matched_rows)}
        emit(f"{g}: {summary[g]['riscontri']}/{summary[g]['terne']} terne; {len(subset)} casi | pari budget: {summary[g]['pari_budget']['riscontri']}/{summary[g]['pari_budget']['terne']}")
    comparison=confronti(cases,k); summary['confronto']=comparison
    events=mostra_confronti(cases,comparison,k,emit)
    with (out/'CONGIUNTO_PARI_BUDGET.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f,delimiter=';'); wr.writerow(['METODO','GRUPPO','CASI','TERNE','RISCONTRI','AMBATE','AMBI','TERNE_ESATTE'])
        for method in ('budget_fisso','budget_adattivo','budget_comune_periodo'):
            for g,v in comparison[method].items(): wr.writerow([method,g,*[v[x] for x in ('casi','terne','riscontri','ambate','ambi','terne_esatte')]])
    with (out/'CONGIUNTO_ESITI_EVIDENZA.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f,delimiter=';'); wr.writerow(['RUOTA','DATA','ESITO','GRUPPO','RANGO','TERNA','NUMERI_RISCONTRATI'])
        for h,c,g,rank,t,hits in events: wr.writerow([c['RUOTA'],c['DATA'],c['ESITO'],g,rank,eq_dim.fmt(t),'|'.join(map(str,hits))])
    (out/'CONGIUNTO.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8');return summary
