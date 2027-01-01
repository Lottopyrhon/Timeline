"""R403 - confronto benchmark Mattia. Python 3, nessuna dipendenza esterna.
Uso: python confronto_mattia.py benchmark_mattia_40.csv
     python confronto_mattia.py benchmark_mattia_40.csv risultati_nostri.csv
CSV nostri: ruota;data;terna;vs_stimato (virgola o punto e virgola).
Le date devono essere DD/MM/YYYY; terne separate da trattini.
"""
import csv, sys, math
from pathlib import Path
from statistics import mean, median
from datetime import datetime
from collections import defaultdict

def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample=f.read(4096); f.seek(0)
        dialect=csv.Sniffer().sniff(sample, delimiters=",;\t")
        return list(csv.DictReader(f,dialect=dialect))

def key(r):
    t=tuple(sorted(map(int,r["terna"].replace(" ","").split("-"))))
    assert len(t)==3 and len(set(t))==3 and all(1<=n<=90 for n in t)
    d=datetime.strptime(r["data"],"%d/%m/%Y").strftime("%d/%m/%Y")
    return r["ruota"].strip().upper(),d,"-".join(f"{n:02}" for n in t)

def write(path,rows):
    if not rows:return
    with open(path,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=";");w.writeheader();w.writerows(rows)

def audit(rows):
    seen=set(); groups=defaultdict(list)
    for r in rows:
        k=key(r)
        if k in seen: raise ValueError(f"Duplicato {k}")
        seen.add(k);groups[k[:2]].append(r)
        for c,n in [("blocchi_coperti",6),("somma_uscite",6),("rip_gruppo_1",3),("rip_gruppo_2",3)]:
            if len(list(map(int,r[c].split("-"))))!=n: raise ValueError(f"{k}: {c}")
    for g,rs in groups.items():
        assert sorted(int(r["posizione"]) for r in rs)==list(range(1,11)),g
        print(f"{g}: {len(rs)} terne; primo V.S. {min(int(r['vs_mattia']) for r in rs)}")
    assert len(rows)==40
    print("OK: 40 chiavi uniche, 4 gruppi, posizioni 1-10, dimensioni colonne valide.")

def compare(ref,ours):
    idx={}
    for r in ours:
        k=key(r)
        if k in idx:raise ValueError(f"Duplicato risultati: {k}")
        idx[k]=r
    out=[]
    for r in ref:
        k=key(r); q=idx.get(k); target=float(r["vs_mattia"])
        v="" if q is None or not q.get("vs_stimato","").strip() else float(q["vs_stimato"].replace(",","."))
        out.append(dict(ruota=k[0],data=k[1],terna=k[2],posizione_mattia=r["posizione"],
                        vs_mattia=target,vs_stimato=v,
                        errore_assoluto="" if v=="" else abs(v-target),
                        errore_percentuale="" if v=="" else abs(v-target)/target*100,
                        stato="MANCANTE" if v=="" else "CALCOLATO"))
    return out

if __name__=="__main__":
    if len(sys.argv)<2: print(__doc__);sys.exit(1)
    ref=read(sys.argv[1]);audit(ref)
    if len(sys.argv)>2:
        out=compare(ref,read(sys.argv[2]))
        write("confronto_vs_40.csv",out)
        valid=[r["errore_assoluto"] for r in out if r["stato"]=="CALCOLATO"]
        print(f"Copertura: {len(valid)}/40")
        if valid:
            print(f"MAE: {mean(valid):.2f}; mediana: {median(valid):.2f}; massimo: {max(valid):.2f}")
        else: print("Nessun V.S. calcolato: metriche non disponibili.")
