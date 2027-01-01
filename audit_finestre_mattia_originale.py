"""Audit Timeline R3.2: finestre Mattia, nessuna modifica al motore.
Uso: py audit_finestre_mattia.py "Estrazionales lotto.txt"
Produce CSV di dettaglio e confronto Napoli.
"""
import csv, sys
from timeline_r import carica, data_iso
from eventi import misura_eventi_ruota

def writer(path, rows):
    if not rows: return
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';')
        w.writeheader(); w.writerows(rows)

def audit(rows, nums, horizons=(7,18), finestre=(6,13,73)):
    rev=list(reversed(rows))
    positions={n:[i for i,(_,a) in enumerate(rev) if n in a] for n in nums}
    out=[]
    for n, pos in positions.items():
        historical=[i for i in pos if i>0]
        if len(historical)<91: raise ValueError(f'Storico insufficiente {n}')
        for k in finestre:
            for horizon in horizons:
                for j,p in enumerate(historical[:k],1):
                    q=next((x for x in pos if x<p),None)
                    out.append(dict(numero=n,finestra_uscite=k,finestra_estrazioni=horizon,
                        data_evento=rev[p][0],indice_storico=j,
                        data_uscita_successiva=rev[q][0] if q is not None else '',
                        distanza_estrazioni=p-q if q is not None else '',
                        successo=int(q is not None and p-q<=horizon)))
    return out

def main(path):
    data,sha=carica(path)
    cases=[('NA','19/12/2026',(21,34,41)),('RO','18/06/2026',(11,63,64))]
    for wheel,day,nums in cases:
        target=data_iso(day)
        rows=[r for r in data[wheel] if r[0]<=target]
        if rows[-1][0]!=target: raise ValueError('Data assente')
        baseline=misura_eventi_ruota(rows,nums)
        detail=audit(rows,nums)
        writer(f'audit_mattia_{wheel}_{target}.csv',detail)
        writer(f'audit_mattia_{wheel}_{target}_riepilogo.csv',
               [dict(numero=n,finestra_uscite=k,finestra_estrazioni=h,
                     successi=sum(x['successo'] for x in detail if x['numero']==n and x['finestra_uscite']==k and x['finestra_estrazioni']==h))
                for n in nums for k in (6,13,73) for h in (7,18)])
        print(wheel,target,baseline)
    print('SHA256',sha)
if __name__=='__main__': main(sys.argv[1])
