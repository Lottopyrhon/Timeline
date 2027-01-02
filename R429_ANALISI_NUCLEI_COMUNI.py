#!/usr/bin/env python3
# R429 - Analisi dei nuclei comuni e della struttura interna dei gruppi.
# Solo diagnostica descrittiva: non stima V.S. di ruota e non apprende la preferenza.
import csv, json, sys
from pathlib import Path
from collections import Counter
from itertools import combinations

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("R427_CANDIDATI_RIBALTAMENTO_31122026.csv")
out = Path("R429_RAPPORTO_NUCLEI_COMUNI.json")

if not src.exists():
    raise SystemExit(f"File non trovato: {src}")

with src.open(encoding="utf-8-sig", newline="") as f:
    raw = list(csv.DictReader(f, delimiter=";"))

required = {"ruota", "terna", "vs_tutte", "preferenza"}
missing = required - set(raw[0] if raw else [])
if missing:
    raise SystemExit("Colonne mancanti: " + ", ".join(sorted(missing)))

rows = []
seen = set()
for line, r in enumerate(raw, start=2):
    try:
        nums = tuple(sorted(int(x) for x in r["terna"].replace(".", "-").split("-")))
        vs = int(r["vs_tutte"])
        pref = int(r["preferenza"])
    except Exception as e:
        raise SystemExit(f"Riga {line} non valida: {e}")
    if len(nums) != 3 or len(set(nums)) != 3 or any(n < 1 or n > 90 for n in nums):
        raise SystemExit(f"Terna non valida alla riga {line}: {r['terna']}")
    key = (r["ruota"].strip(), nums)
    if key in seen:
        raise SystemExit(f"Duplicato ruota/terna alla riga {line}: {key}")
    seen.add(key)
    rows.append({"ruota": key[0], "terna": "-".join(f"{n:02d}" for n in nums),
                 "numeri": nums, "vs_tutte": vs, "preferenza": pref})

by = {}
for r in rows:
    by.setdefault(r["ruota"], []).append(r)

wheel_report = []
global_pairs = Counter()
global_numbers = Counter()
for wheel, items in sorted(by.items(), key=lambda kv: min(x["preferenza"] for x in kv[1])):
    items = sorted(items, key=lambda x: x["vs_tutte"])
    pair_counts = Counter(p for x in items for p in combinations(x["numeri"], 2))
    number_counts = Counter(n for x in items for n in x["numeri"])
    global_pairs.update(pair_counts)
    global_numbers.update(number_counts)
    n = len(items)
    dominant_pair, dominant_count = pair_counts.most_common(1)[0]
    core = sorted(set.intersection(*(set(x["numeri"]) for x in items))) if items else []
    # Candidate rows are already curated; metrics describe this sample only.
    wheel_report.append({
        "ruota": wheel,
        "preferenza_ruota": items[0]["preferenza"],
        "candidati_trascritti": n,
        "nucleo_numeri_comune_a_tutte_le_terne": core,
        "ambo_piu_ricorrente": f"{dominant_pair[0]:02d}-{dominant_pair[1]:02d}",
        "presenze_ambo": dominant_count,
        "quota_terne_con_ambo_dominante": round(dominant_count / n, 4),
        "numeri_ricorrenti": [{"numero": k, "presenze": v} for k,v in sorted(number_counts.items(), key=lambda z:(-z[1],z[0]))],
        "classifica_vstutte": [
            {"posizione": i+1, "terna": x["terna"], "vs_tutte": x["vs_tutte"],
             "distanza_dal_minimo": x["vs_tutte"]-items[0]["vs_tutte"]}
            for i,x in enumerate(items)
        ],
        "ampiezza_vstutte": max(x["vs_tutte"] for x in items)-min(x["vs_tutte"] for x in items),
        "mediana_vstutte": sorted(x["vs_tutte"] for x in items)[(n-1)//2] if n % 2 else (sorted(x["vs_tutte"] for x in items)[n//2-1]+sorted(x["vs_tutte"] for x in items)[n//2])/2
    })

cross_pairs = [{"ambo": f"{a:02d}-{b:02d}", "presenze_terne": c}
               for (a,b),c in sorted(global_pairs.items(), key=lambda z:(-z[1],z[0])) if c > 1]
cross_numbers = [{"numero": k, "presenze_terne": v}
                 for k,v in sorted(global_numbers.items(), key=lambda z:(-z[1],z[0]))]
# Number of pairwise comparisons among the four wheel preference labels is descriptive only.
pref_order = sorted((x["preferenza_ruota"], x["ruota"]) for x in wheel_report)
report = {
    "motore": "R429_ANALISI_NUCLEI_COMUNI",
    "file_input": str(src),
    "righe": len(rows),
    "ruote": len(by),
    "analisi_per_ruota": wheel_report,
    "ambi_ricorrenti_trasversali": cross_pairs,
    "numeri_ricorrenti_trasversali": cross_numbers,
    "ordine_preferenza_trascritto": [{"preferenza": p, "ruota": w} for p,w in pref_order],
    "verifiche_metodologiche": [
        "Il nucleo comune e gli ambi dominanti descrivono soltanto i candidati trascritti.",
        "I candidati sono un sottoinsieme selezionato, non l'universo delle 860 terne.",
        "La preferenza è un'etichetta a livello di ruota, non una valutazione individuale delle terne.",
        "La ripetizione di un ambo all'interno di un gruppo non dimostra che l'ambo causi la preferenza.",
        "Con quattro ruote e una sola data non è possibile validare una regola generale."
    ],
    "conclusione_automatica": "Nessuna regola di ribaltamento viene inferita: il rapporto identifica nuclei e concentrazioni da confrontare con altre date."
}
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
print("\nRapporto scritto in:", out)
