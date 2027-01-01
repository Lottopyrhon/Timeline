"""R403: confronto reale con benchmark Mattia; formule non certificate."""
import csv, json, statistics
from pathlib import Path
import timeline_r as motore
import vs_lab_r400 as lab
from eventi_fast_r34 import prepara_eventi, misura_eventi_veloci
from confronto_mattia import read, audit, key

BENCH=Path(__file__).with_name('benchmark_mattia_40.csv')
OUT=Path(__file__).with_name('risultati_R403')

def seq(s): return tuple(map(int,s.split('-')))
def run(path, dest=OUT, *, dimensione):
    dimensione=int(dimensione)
    if dimensione not in (6,7): raise ValueError("Selezionare DIM06 o DIM07")
    refs=read(BENCH); audit(refs)
    data,sha=motore.carica(path); dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    details=[]; lines=['R403 | CONFRONTO MATTIA',f'SHA256 archivio: {sha}',f'Modalità effettiva: DIM{dimensione:02d}, estrazione inclusa (ipotesi da verificare)', 'Benchmark Mattia: DIM06 ipotizzata; DIM07 confronto esplorativo.','Formule F03/F04 sperimentali, non V.S. originale.']
    for r in refs:
        w,ds,tstr=key(r); dt=motore.data_iso(ds); t=seq(tstr)
        rows=[x for x in data[w] if x[0]<=dt]
        if not rows or rows[-1][0]!=dt:
            details.append(dict(ruota=w,data=ds,terna=tstr,vs_mattia=r['vs_mattia'],stato='DATA ASSENTE'));continue
        try:
            rev,prof=motore.profili(rows,dimensione)
            if dimensione==6:
                from dim06_verificata import prepara
                prof=prepara(prof)
            s,tt,p=motore.misura(t,rev,prof,motore.FINESTRE[dimensione],dimensione)
            ev=misura_eventi_veloci(prepara_eventi(rows),t)
            e=tuple(sum(ev[f'E7_N{i}_{j}'] for j in (1,2,3)) for i in (1,2,3))
            c=lab.calculate(lab.Components(dimensione,tuple(s),tuple(tt),e,sum(p) if None not in p else None,None))
            row=dict(ruota=w,data=ds,terna=tstr,posizione_mattia=r['posizione'],vs_mattia=r['vs_mattia'],S_locale='-'.join(map(str,s)),S_mattia=r['blocchi_coperti'],S_coincide=tuple(s)==seq(r['blocchi_coperti']),T_locale='-'.join(map(str,tt)),T_mattia=r['somma_uscite'],T_coincide=tuple(tt)==seq(r['somma_uscite']),peso_locale=sum(p) if None not in p else '',peso_mattia=r['peso_gruppo'],peso_coincide=sum(p)==int(r['peso_gruppo']) if None not in p else '',eventos_individuales=e,peso_tutte='',F03=c['F03'] if c['F03'] is not None else '',F04=c['F04'] if c['F04'] is not None else '',stato='OK_INTERMEDI_FORMULE_NON_DISPONIBILI_PESO_TUTTE')
            for k,v in ev.items(): row[k]=v
            details.append(row)
        except Exception as exc:
            details.append(dict(ruota=w,data=ds,terna=tstr,vs_mattia=r['vs_mattia'],stato=f'ERRORE: {exc}'))
    for row in details: row["dimensione"]=dimensione
    fields=list(dict.fromkeys(k for r in details for k in r))
    with open(dest/f'confronto_mattia_40_dim{dimensione:02d}.csv','w',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=fields,delimiter=';');wr.writeheader();wr.writerows(details)
    ok=[r for r in details if 'S_coincide' in r]
    lines += [f'Terne confrontate: {len(ok)}/40',f'Spaziali coincidenti: {sum(r["S_coincide"] for r in ok)}/{len(ok)}',f'Temporali coincidenti: {sum(r["T_coincide"] for r in ok)}/{len(ok)}',f'Pesi coincidenti: {sum(r["peso_coincide"] is True for r in ok)}/{len(ok)}','Peso tutte non implementato dal motore di base: F03/F04 non calcolabili integralmente.','Eventi locali esportati separatamente; non confrontati con le ripetizioni Mattia senza mappatura verificata.']
    for w in ('BA','PA','NA'):
        rr=[r for r in ok if r['ruota']==w]
        lines.append(f'{w}: S {sum(r["S_coincide"] for r in rr)}/{len(rr)}; T {sum(r["T_coincide"] for r in rr)}/{len(rr)}; P {sum(r["peso_coincide"] is True for r in rr)}/{len(rr)}')
    text='\n'.join(lines); (dest/f'diagnostica_r403_dim{dimensione:02d}.txt').write_text(text,encoding='utf-8'); return text

if __name__=='__main__':
 import sys
 print(run(sys.argv[1] if len(sys.argv)>1 else Path(__file__).with_name('Estrazionales lotto.txt'),sys.argv[2] if len(sys.argv)>2 else OUT, dimensione=int(sys.argv[3])))
