"""Presentazione sintetica R3.9.5; i dati originali restano invariati."""
from pathlib import Path
import csv

def leggi(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f,delimiter=';'))

def percent(n,d): return f'{100*n/d:.2f}%' if d else 'N/D'

def genera(out,summary):
    out=Path(out)
    groups=leggi(out/'CONGIUNTO.csv'); nd=leggi(out/'CONGIUNTO_ND.csv'); errors=leggi(out/'CONGIUNTO_ERRORI.csv'); events=leggi(out/'CONGIUNTO_ESITI_EVIDENZA.csv')
    def write(name, fields, rows):
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f,delimiter=';');w.writerow(fields);w.writerows(rows)
    write('R395_RIEPILOGO.csv',['VOCE','VALORE'],[(k,v) for k,v in summary.items() if not isinstance(v,dict)])
    write('R395_CONTEGGI_GRUPPI.csv',['GRUPPO','CASI','TERNE_VERIFICATE','RISCONTRI_CON_ALMENO_UN_ESTRATTO','PERCENTUALE'],[(g,summary[g]['casi'],summary[g]['terne'],summary[g]['riscontri'],percent(summary[g]['riscontri'],summary[g]['terne'])) for g in 'ABCD'])
    write('R395_DETTAGLIO_DATE.csv',list(groups[0]) if groups else ['RUOTA','DATA','GRUPPO'],[list(r.values()) for r in groups])
    write('R395_NON_DISPONIBILI.csv',['RUOTA','DATA','STATO'],[list(r.values()) for r in nd])
    lines=['','CONVERGENZA STRUTTURALE — R3.9.5','='*54,f'Periodo: {summary["periodo"][0]} – {summary["periodo"][1]}',f'Ruote: {", ".join(summary["ruote"])}',f'Budget: {summary["budget"]} | Orizzonte: {summary["orizzonte"]} estrazione/i',f'Verifiche non disponibili: {len(nd)} | Errori tecnici: {len(errors)}',f'Stato: {"COMPLETATO" if summary["completo"] and not errors else "DA VERIFICARE"}','', 'GRUPPI — almeno un estratto nella terna:']
    for g in 'ABCD':
        v=summary[g];lines.append(f'  {g}: {v["riscontri"]}/{v["terne"]} ({percent(v["riscontri"],v["terne"])}) | {v["casi"]} casi')
    lines+=['','CONFRONTO A PARI BUDGET:']
    for label,key in [('Fisso','budget_fisso'),('Adattivo','budget_adattivo'),('Comune','budget_comune_periodo')]:
        vals=summary['confronto'][key]; eligible=any(v['terne'] for v in vals.values());lines.append(f'  {label}: {"valutabile" if eligible else "N/D — nessun caso con budget richiesto"}')
    lines+=['','EVIDENZE DA APPROFONDIRE (prime 5, ordine originale):']
    for r in events[:5]: lines.append(f'  {r["RUOTA"]} {r["DATA"]} | gruppo {r["GRUPPO"]} | {r["TERNA"]} | {r["NUMERI_RISCONTRATI"]}')
    if not events: lines.append('  Nessun riscontro disponibile.')
    lines+=['','GIUDIZIO: esplorativo; nessuna superiorità statistica dimostrata da questo riepilogo.','Dettagli completi: CONGIUNTO*.csv e R395*.csv',f'Cartella: {out}']
    (out/'R395_ESITO.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (out/'R395_LEGGIMI.txt').write_text('Aprire R395_ESITO.txt per il riepilogo. CONGIUNTO.csv contiene i dati per gruppo e data; CONGIUNTO_PARI_BUDGET.csv il confronto; CONGIUNTO_ESITI_EVIDENZA.csv gli eventi. RISCONTRI = terne con almeno un estratto, non ambi. I file R395 sono derivati, gli originali non vengono modificati.\n',encoding='utf-8')
    return '\n'.join(lines)
