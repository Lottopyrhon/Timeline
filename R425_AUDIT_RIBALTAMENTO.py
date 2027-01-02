#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R425 - audit incrociato V.S. ruota / V.S. tutte / preferenza ribaltamento.

Non ricostruisce formule mancanti e non modifica R422.
Input CSV (separatore ;):
data;ruota;terna;vs_ruota;vs_tutte;preferenza;fonte;nota

I campi vs_ruota e preferenza possono essere vuoti. I valori devono provenire
da tabelle pubblicate o da calcoli verificati, non da stime del classificatore.
Uso:
  py R425_AUDIT_RIBALTAMENTO.py R425_DATI_RIBALTAMENTO_31122026.csv
"""
import argparse, csv, json
from pathlib import Path
from itertools import combinations
from math import sqrt

def number(v):
    v = str(v or "").strip().replace(",", ".")
    if not v or v in {"/", "-"}: return None
    return float(v)

def rank_map(rows, key, ascending=True):
    vals = [(r["ruota"], r[key]) for r in rows if r.get(key) is not None]
    vals.sort(key=lambda x: x[1], reverse=not ascending)
    return {w:i+1 for i,(w,_) in enumerate(vals)}

def pair_stats(rows, value_key, preference_key="preferenza"):
    usable=[r for r in rows if r.get(value_key) is not None and r.get(preference_key) is not None]
    concordant=discordant=tied=0
    details=[]
    for a,b in combinations(usable,2):
        # Preferenza numericamente più piccola = scelta migliore.
        pref=(a[preference_key] < b[preference_key]) - (a[preference_key] > b[preference_key])
        # V.S. più basso = valore numericamente migliore.
        val=(a[value_key] < b[value_key]) - (a[value_key] > b[value_key])
        if pref == 0 or val == 0: tied += 1
        elif pref == val: concordant += 1
        else:
            discordant += 1
            details.append({
                "ruota_preferita": a["ruota"] if pref > 0 else b["ruota"],
                "ruota_con_vs_minore": a["ruota"] if val > 0 else b["ruota"],
                "preferenze": [a["ruota"],a["preferenza"],b["ruota"],b["preferenza"]],
                "vs": [a["ruota"],a[value_key],b["ruota"],b[value_key]]
            })
    n=concordant+discordant
    return {"coppie_decisive":n,"concordanti":concordant,"discordanti":discordant,
            "pari_o_ex_aequo":tied,"accuratezza_concordanza":concordant/n if n else None,
            "discordanze":details}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?", default="R425_DATI_RIBALTAMENTO_31122026.csv")
    ap.add_argument("--output", default="R425_RAPPORTO_RIBALTAMENTO.json")
    a=ap.parse_args()
    path=Path(a.input)
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f,delimiter=";"))
    if not rows: raise ValueError("CSV vuoto")
    data=[]
    for r in rows:
        data.append({"data":r.get("data",""),"ruota":r["ruota"].strip().upper(),
            "terna":r.get("terna","").strip(),"vs_ruota":number(r.get("vs_ruota")),
            "vs_tutte":number(r.get("vs_tutte")),
            "preferenza":number(r.get("preferenza")),"fonte":r.get("fonte",""),
            "nota":r.get("nota","")})
    wheels=[r for r in data if r["vs_tutte"] is not None]
    wheels.sort(key=lambda r:r["vs_tutte"])
    for i,r in enumerate(wheels,1): r["posizione_vs_tutte"]=i
    pref=[r for r in data if r["preferenza"] is not None]
    pref.sort(key=lambda r:r["preferenza"])
    for i,r in enumerate(pref,1): r["posizione_preferenza"]=i
    # Analisi separata dei due criteri, senza fondere scale non omogenee.
    report={
      "motore":"R425_AUDIT_RIBALTAMENTO","data_esame":sorted(set(r["data"] for r in data)),
      "righe":len(data),"ruote_con_vs_tutte":len(wheels),
      "ruote_con_vs_ruota":sum(r["vs_ruota"] is not None for r in data),
      "ruote_con_preferenza":len(pref),
      "classifica_vs_tutte":[{"ruota":r["ruota"],"vs_tutte":r["vs_tutte"]} for r in wheels],
      "classifica_preferenza":[{"ruota":r["ruota"],"preferenza":r["preferenza"]} for r in pref],
      "concordanza_vs_tutte_preferenza":pair_stats(data,"vs_tutte"),
      "concordanza_vs_ruota_preferenza":pair_stats(data,"vs_ruota"),
      "dati_originali":data,
      "limiti":[
        "Il confronto è possibile solo sulle ruote con entrambi i valori pubblicati.",
        "Un V.S. mancante non viene stimato né sostituito con il punteggio R422.",
        "La concordanza descrive questa tabella e non dimostra una regola generale.",
        "Il V.S. più basso è trattato come migliore solo per confrontare l'ordine numerico osservato."
      ]}
    out=Path(a.output);out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="dati_originali"},ensure_ascii=False,indent=2))
    print("\nRapporto completo:",out)

if __name__=="__main__":
    try: main()
    except Exception as e: raise SystemExit("ERRORE R425: "+str(e))
