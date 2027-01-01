"""R401: confronto diagnostico, non ricostruzione certificata ASU."""
import csv
from pathlib import Path
import timeline_r as tr

RO = ("RO","18/06/2026",(11,63,64),7,(4,11,18,26,33,141),(8,19,29,40,50,235),720)
CASES = (
 ("BA","22/12/2026",(21,44,61),6,(2,7,13,21,27,42),(3,11,20,38,50,67),494),
 ("FI","05/09/2026",(9,78,89),6,(4,7,11,18,27,43),(5,10,16,26,39,62),700),
 ("NA","19/12/2026",(21,34,41),6,(2,5,12,19,26,40),(3,8,18,27,38,58),764),
 RO)

def diagnose(path, case=RO):
    w,day,t,dim,ref_s,ref_t,ref_p=case
    data,sha=tr.carica(path)
    date=tr.data_iso(day)
    if not any(r[0]==date for r in data[w]):
        raise ValueError("Data assente o inattiva: "+day)
    results=[]
    for inc in (True,False):
        rows=[r for r in data[w] if r[0]<date or (inc and r[0]==date)]
        rev,prof=tr.profili(rows,dim)
        if dim==6:
            from dim06_verificata import prepara
            prof=prepara(prof)
        for label, fn in (("PRODUZIONE",tr.misura),("DIM07 DIRETTA",tr.misura_dim07)):
            if dim==6 and label!="PRODUZIONE": continue
            s,tt,p=fn(t,rev,prof,tr.FINESTRE[dim],dim)
            weight=sum(p) if all(x is not None for x in p) else None
            results.append(dict(ruota=w,data=day,terna=t,dim=dim,inclusa=inc,
                metodo=label,finestre=tr.FINESTRE[dim],s=tuple(s),t=tuple(tt),
                peso=weight,delta_s=tuple(a-b for a,b in zip(s,ref_s)),
                delta_t=tuple(a-b for a,b in zip(tt,ref_t)),
                delta_p=None if weight is None else weight-ref_p,
                attese_s=ref_s,attese_t=ref_t,atteso_p=ref_p))
    return sha,results

def report(sha,results):
    lines=["R401 | DIAGNOSTICA INTERVALLI V.S.",
           "SHA256: "+sha,
           "Confronto con riferimenti trascritti; non certificazione ASU.",
           "La misura DIM07 diretta e' la stessa ipotesi matematica del motore di produzione.",
           ""]
    for r in results:
        lines.extend([f"{r['ruota']} {r['data']} DIM{r['dim']:02d} | {r['metodo']} | DATA {'INCLUSA' if r['inclusa'] else 'ESCLUSA'}",
          f"Finestre: {r['finestre']}",
          f"S locali: {r['s']} | attesi: {r['attese_s']} | delta: {r['delta_s']}",
          f"T locali: {r['t']} | attesi: {r['attese_t']} | delta: {r['delta_t']}",
          f"Peso ruota: {r['peso']} | atteso: {r['atteso_p']} | delta: {r['delta_p']}",""])
    lines.append("Delta = locale - riferimento. Nessuna formula V.S. modificata.")
    return "\n".join(lines)

def save_csv(path,sha,results):
    fields=list(results[0])+["sha256"]
    with Path(path).open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,delimiter=";")
        writer.writeheader()
        for r in results: writer.writerow({**r,"sha256":sha})
