#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.11 - estrazione delle stesse feature R409 sui 40 riferimenti Mattia.

Uso:
 py R409_11_FEATURE_MATTIA.py "Estrazionales lotto.txt" benchmark_mattia_40.csv

Non tratta i VS Mattia come VS ASU. Estrae le feature con le stesse funzioni
usate da R409.4, ma alla data e sulla ruota di ciascun riferimento.
"""
import argparse,csv,json
from pathlib import Path
import timeline_r
from eventi import misura_eventi_ruota

def dim07_blocchi7(rows,terna,finestre,fase=0):
    rev=[set(nums) for _,nums in reversed(rows)]
    gruppo=set(terna); hits=[len(nums & gruppo) for nums in rev]
    s=[];t=[]
    for blocchi in finestre:
        inizio=fase; fine=min(len(rev),fase+blocchi*7); coperti=0
        for pos in range(inizio,fine,7):
            if any(hits[pos:min(pos+7,fine)]): coperti+=1
        s.append(coperti); t.append(sum(hits[inizio:fine]))
    return s,t

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivio");ap.add_argument("benchmark");ap.add_argument("--output",default="R409_11_FEATURE_MATTIA.csv")
    a=ap.parse_args()
    dati,sha=timeline_r.carica(a.archivio)
    with open(a.benchmark,encoding="utf-8-sig",newline="") as f: refs=list(csv.DictReader(f))
    out=[]
    for ref in refs:
        w=timeline_r.ruota(ref["ruota"]); d=timeline_r.data_iso(ref["data"]); t=timeline_r.terna(ref["terna"])
        rows=[r for r in dati[w] if r[0]<=d]
        if not rows or rows[-1][0]!=d: raise ValueError(f"Data assente/inattiva: {w} {d}")
        rev,prof=timeline_r.profili(rows,7); fin=timeline_r.FINESTRE[7]
        sb,tb,p=timeline_r.misura(t,rev,prof,fin,7)
        s7,t7=dim07_blocchi7(rows,t,fin)
        ev=misura_eventi_ruota(rows,t)
        z={"ruota":w,"data":str(d),"terna":"-".join(f"{n:02}" for n in t),
           "VS_MATTIA":int(ref["vs_mattia"]),
           "PESO_GRUPPO_MATTIA":int(ref["peso_gruppo"]),
           "SHA256_ARCHIVIO":sha}
        for prefix,vals in [("S_base",sb),("T_base",tb),("S_blocchi7",s7),("T_blocchi7",t7)]:
            for i,v in enumerate(vals,1): z[f"{prefix}_{i}"]=v
        for i,v in enumerate(p,1): z[f"P{i}"]=v
        z["PESO_RUOTA"]=sum(p) if all(x is not None for x in p) else None
        for dim in (18,7):
            for fam in ("N1","N2","N3","ANY","SELF"):
                for j in (1,2,3): z[f"E{dim}_{fam}_{j}"]=ev[f"E{dim}_{fam}_{j}"]
        out.append(z)
    fields=list(dict.fromkeys(k for r in out for k in r))
    with open(a.output,"w",encoding="utf-8-sig",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=fields,delimiter=";");wr.writeheader();wr.writerows(out)
    report={"motore":"R409_11_FEATURE_MATTIA","casi":len(out),"archivio_sha256":sha,
      "output":a.output,"nota":"Feature ricalcolate con le stesse funzioni R409.4; VS_MATTIA resta distinto da VS_ASU.","R408_modificato":False}
    Path(a.output+".json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2));print("Creato:",a.output)

if __name__=="__main__": main()
