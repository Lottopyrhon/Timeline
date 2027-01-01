"""Validazione indipendente del V.S. emulato, mai dichiarato originale."""
import csv, math, statistics
from pathlib import Path
from datetime import datetime
import r407_engine as engine
import esito_finale as E

HEAD=['DATA','RUOTA','DIM','TERNA','VS_ORIGINALE','VS_EMULATO','DIFFERENZA_ASSOLUTA','ERRORE_PERCENTUALE','STATO','FONTE','ESITO','NOTA']
MET=['CASI','MAE','MAPE_PERCENTO','RMSE','CORRELAZIONE','COINCIDENZE_ESATTE','PERCENTUALE_ENTRO_5','PERCENTUALE_ENTRO_10']
def leggi(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f,delimiter=';'))
def scrivi(path,head,rows):
    with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';'); w.writerow(head); w.writerows(rows)
def numero(x): return float(str(x).strip().replace(',','.'))
def metrics(rows):
    pairs=[(numero(r[4]),numero(r[5])) for r in rows if r[10]=='OK']
    if not pairs: return [0]+['']*7
    a,b=zip(*pairs); err=[abs(x-y) for x,y in pairs]; rel=[e/abs(x)*100 for x,e in zip(a,err) if x!=0]; n=len(pairs)
    corr=statistics.correlation(a,b) if n>=2 and len(set(a))>1 and len(set(b))>1 else ''
    return [n,statistics.mean(err),statistics.mean(rel) if rel else '',math.sqrt(statistics.mean(e*e for e in err)),corr,sum(e==0 for e in err),sum(e<=5 for e in rel)/len(rel)*100 if rel else '',sum(e<=10 for e in rel)/len(rel)*100 if rel else '']
def valida(dati,refs,escludi=False,progresso=lambda a,b:None,stop=None):
    refs=list(refs); out=[]; seen={}; cache={}
    for r in refs:
        key=(r.get('DATA',''),r.get('RUOTA',''),r.get('DIM',''),r.get('TERNA',''),r.get('ESTRAZIONE','INCLUSA'))
        if r.get('STATO','').strip().upper()=='CONFERMATO': seen.setdefault(key,set()).add(str(r.get('VS_ORIGINALE','')).strip())
    for i,r in enumerate(refs,1):
        data=r.get('DATA','').strip(); w=r.get('RUOTA','').strip().upper(); dim=r.get('DIM','').strip(); t=r.get('TERNA','').strip(); orig=r.get('VS_ORIGINALE','').strip(); stato=r.get('STATO',''); fonte=r.get('FONTE',''); mode=r.get('ESTRAZIONE','INCLUSA').strip().upper(); key=(data,w,dim,t,mode)
        row=[data,w,dim,t,orig,'','','',stato,fonte,'','']
        try:
            if stop is not None and stop.is_set(): row[10]='INTERROTTO'; out.append(row); break
            if stato.strip().upper()!='CONFERMATO': raise ValueError('Riferimento non confermato')
            if len(seen.get(key,set()))>1: raise ValueError('Valori originali contraddittori')
            if mode != ('ESCLUSA' if escludi else 'INCLUSA'): raise ValueError('Modalità estrazione non coincidente')
            original=numero(orig); d=int(dim); date=datetime.strptime(data,'%d/%m/%Y').date()
            t='-'.join(f'{n:02d}' for n in sorted(map(int,t.split('-')))); row[3]=t
            ck=(date,w,d,escludi)
            if ck not in cache:
                righe=E.righe_fino(dati,w,date,escludi)
                if not righe or righe[-1][0]!=date and not escludi: raise ValueError('Data non disponibile per ruota')
                cache[ck]=engine.classifica_vs(righe,d,engine._chiave(righe,d,w))
            emu=cache[ck][t]; delta=abs(original-emu); row[5:8]=[emu,delta,delta/abs(original)*100 if original else '']; row[10]='OK'; row[11]='Errore percentuale non definito per originale zero' if not original else ''
        except Exception as e: row[10]='NON_CONFRONTABILE'; row[11]=str(e)
        out.append(row); progresso(i,len(refs))
    return out
