#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R423 - costruisce un dataset neutrale, deduplicato e tracciabile.

Input:
  BENCHMARK_BASE_40.csv
  R423_RIFERIMENTI_STORICI_01.csv
  R423_RIFERIMENTI_STORICI_02.csv

I due CSV storici mancanti vengono scaricati automaticamente dal repository.
Output:
  BENCHMARK_RIFERIMENTI.csv
  R423_AUDIT_DUPLICATI.csv
  R423_RAPPORTO_DATASET.json

Le sigle fonte sono codici neutri. I record con la stessa ruota/data/terna
sono deduplicati. In caso di valori discordanti prevale la fonte con priorita
piu alta; ogni conflitto viene registrato nell'audit.
"""
import csv, json, urllib.request
from pathlib import Path
from collections import Counter

BASE_URL = "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/"
BASE_FILE = "BENCHMARK_BASE_40.csv"
SOURCES = {
    "R423_RIFERIMENTI_STORICI_01.csv": ("RO", "2026-06-18", "H01", 2),
    "R423_RIFERIMENTI_STORICI_02.csv": ("RO", "2026-06-18", "H02", 2),
}
# Gruppo storico aggiuntivo, data 02/12/2025.
HISTORICAL = [
 ("TO","14-41-86",203),("NA","03-36-67",222),("TO","14-58-75",263),
 ("VE","15-36-57",299),("VE","36-37-69",302),("TO","14-41-83",314),
 ("PA","08-14-47",329),("NA","34-36-67",332),("VE","36-49-55",337),
 ("MI","34-49-57",338),("VE","37-49-73",340),("PA","08-14-17",342),
 ("PA","08-17-44",358),("VE","36-49-73",381),("VE","03-36-49",443),
]
# Riferimenti pubblicati per il gruppo Napoli 19/12/2026.
GROUP_NA = {
 "21-34-41":2622,"34-41-88":2869,"03-34-41":2995,"05-34-41":3176,
 "04-34-41":3290,"20-34-41":3362,"34-41-83":3823,"34-41-59":3848,
 "20-34-47":3952,"34-41-85":3971,
}
# Riferimenti pubblicati per Bari 22/12/2026: 20 righe, di cui 10 ampliano il gruppo.
GROUP_BA = [
 ("21-44-61",2266),("05-21-61",2648),("21-28-61",2695),("04-21-61",2770),
 ("21-23-61",2811),("21-61-80",2833),("21-61-82",2860),("21-45-61",2865),
 ("21-32-61",2974),("17-21-61",3023),("18-21-61",3235),("21-58-61",3309),
 ("15-21-61",3402),("21-61-85",3411),("21-61-88",3416),("21-25-61",3466),
 ("21-39-61",3476),("21-61-89",3486),("21-61-83",3584),("13-21-61",3638),
]

def download(name):
    p=Path(name)
    if p.is_file() and p.stat().st_size:
        return p
    req=urllib.request.Request(BASE_URL+name,headers={"User-Agent":"Timeline-R423/1.0"})
    with urllib.request.urlopen(req,timeout=60) as r: data=r.read()
    p.write_bytes(data)
    return p

def read_csv(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        sample=f.read(4096)
    delim=";" if sample.count(";")>sample.count(",") else ","
    with open(path,encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=delim))

def canon_terna(s):
    p=str(s).strip().replace(".","-").replace("/","-").split("-")
    if len(p)!=3: raise ValueError("Terna non valida: "+str(s))
    return "-".join(f"{int(x):02d}" for x in p)

def add(records,w,d,t,vs,source,priority,extra=""):
    records.append({"ruota":w,"data":d,"terna":canon_terna(t),
                    "vs_riferimento":int(vs),"codice_fonte":source,
                    "priorita":priority,"nota":extra})

def main():
    records=[]
    base=read_csv(download(BASE_FILE))
    for r in base:
        d=r["data"].strip()
        dd,mm,yy=d.split("/")
        add(records,r["ruota"].strip(),f"{yy}-{mm}-{dd}",r["terna"],
            r["vs_riferimento"],"B01",1,"base iniziale")

    for name,(wheel,day,source,priority) in SOURCES.items():
        rows=read_csv(download(name))
        for r in rows:
            add(records,wheel,day,r["terna"],r["VS_AUTORE"],source,priority,"archivio storico")

    for w,t,vs in HISTORICAL:
        add(records,w,"2025-12-02",t,vs,"H03",2,"gruppo storico")

    for t,vs in GROUP_NA.items():
        add(records,"NA","2026-12-19",t,vs,"P01",3,"riferimento indipendente")

    for t,vs in GROUP_BA:
        add(records,"BA","2026-12-22",t,vs,"P02",3,"riferimento indipendente")

    grouped={}
    for r in records:
        key=(r["ruota"],r["data"],r["terna"])
        grouped.setdefault(key,[]).append(r)

    final=[]; audit=[]
    for key,items in sorted(grouped.items()):
        vals={x["vs_riferimento"] for x in items}
        maxp=max(x["priorita"] for x in items)
        winners=[x for x in items if x["priorita"]==maxp]
        winner_vals={x["vs_riferimento"] for x in winners}
        if len(winner_vals)>1:
            audit.append({"ruota":key[0],"data":key[1],"terna":key[2],
                          "esito":"ESCLUSO_CONFLITTO_STESSA_PRIORITA",
                          "valori":",".join(map(str,sorted(vals))),
                          "fonti":";".join(x["codice_fonte"] for x in items)})
            continue
        chosen=dict(winners[0])
        chosen.pop("priorita",None)
        chosen.pop("nota",None)
        chosen["fonti_conferma"]=";".join(sorted({x["codice_fonte"] for x in items}))
        final.append(chosen)
        if len(items)>1:
            audit.append({"ruota":key[0],"data":key[1],"terna":key[2],
                          "esito":"DUPLICATO_IDENTICO" if len(vals)==1 else "CONFLITTO_RISOLTO_PRIORITA",
                          "valori":",".join(map(str,sorted(vals))),
                          "fonte_scelta":winners[0]["codice_fonte"],
                          "fonti":";".join(x["codice_fonte"] for x in items)})

    final.sort(key=lambda r:(r["data"],r["ruota"],r["terna"]))
    out=Path("BENCHMARK_RIFERIMENTI.csv")
    fields=["ruota","data","terna","vs_riferimento","codice_fonte","fonti_conferma"]
    with out.open("w",encoding="utf-8-sig",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=fields,delimiter=";");wr.writeheader();wr.writerows(final)
    audit_fields=["ruota","data","terna","esito","valori","fonte_scelta","fonti"]
    with Path("R423_AUDIT_DUPLICATI.csv").open("w",encoding="utf-8-sig",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=audit_fields,delimiter=";");wr.writeheader();wr.writerows(audit)
    report={"motore":"R423_COSTRUISCI_DATASET","righe_input":len(records),
            "casi_unici_utilizzabili":len(final),"gruppi":len({(r["ruota"],r["data"]) for r in final}),
            "duplicati_o_conflitti_auditati":len(audit),
            "distribuzione_fonti":dict(Counter(r["codice_fonte"] for r in final)),
            "gruppi_dati":dict(Counter(r["data"] for r in final)),
            "output":str(out),"audit": "R423_AUDIT_DUPLICATI.csv",
            "regola":"chiave ruota+data+terna; prevale la priorita piu alta; conflitti alla stessa priorita esclusi",
            "R408_modificato":False}
    Path("R423_RAPPORTO_DATASET.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
