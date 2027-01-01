"""Audit delle finestre individuali configurabili (default Mattia 6,13,73)."""
import argparse
from pathlib import Path
from timeline_r import carica,data_iso,ruota,terna
from eventi import misura_eventi_ruota
from eventi_mattia_candidato import eventi_individuali_mattia, USCITE
from audit_finestre_mattia_originale import audit,writer

def parse_finestre(value):
    try: valori=tuple(int(x.strip()) for x in value.replace(';',',').split(',') if x.strip())
    except ValueError as exc: raise argparse.ArgumentTypeError('Usare numeri separati da virgola, es. 6,13,73') from exc
    if not valori or any(x<1 for x in valori) or tuple(sorted(set(valori))) != valori:
        raise argparse.ArgumentTypeError('Le finestre devono essere positive, distinte e in ordine crescente')
    return valori

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--archivio',required=True); p.add_argument('--ruota',required=True)
    p.add_argument('--data',required=True); p.add_argument('--terna',required=True)
    p.add_argument('--finestre',type=parse_finestre,default=USCITE,help='Finestre sulle uscite, es. 6,13,73 (default)')
    p.add_argument('--orizzonte',type=int,default=18)
    p.add_argument('--output',default='risultati_audit_mattia')
    a=p.parse_args(); d,sha=carica(a.archivio); w=ruota(a.ruota); day=data_iso(a.data); nums=terna(a.terna)
    rows=[r for r in d[w] if r[0]<=day]
    if not rows or rows[-1][0]!=day: raise ValueError('Data attiva assente')
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    detail=audit(rows,nums,horizons=(7,a.orizzonte),finestre=a.finestre)
    writer(out/'dettaglio.csv',detail)
    base=misura_eventi_ruota(rows,nums); summary=[]
    for i,n in enumerate(nums,1):
        cand=eventi_individuali_mattia(rows,n,orizzonte=a.orizzonte,finestre=a.finestre)
        summary.append(dict(numero=n,finestre_uscite=','.join(map(str,a.finestre)),orizzonte=a.orizzonte,
                            originale_E18=[base[f'E18_N{i}_{j}'] for j in range(1,4)],candidato_18=cand))
    writer(out/'confronto.csv',summary)
    print('SHA256',sha); print('Finestre uscite',a.finestre,'orizzonte',a.orizzonte,'estrazioni; ipotesi non certificata')
    for r in summary: print(r)
    print('Output:',out)
if __name__=='__main__': main()
