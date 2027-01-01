
import csv
from collections import Counter

with open(
    "riferimenti/prova_determinante_176.csv",
    encoding="utf-8-sig",
    newline=""
) as f:
    righe = list(csv.DictReader(f, delimiter=";"))

print("TOTALE RIGHE:", len(righe))

validi = [
    r for r in righe
    if r["VS_ASU"].strip()
]

print("VS_ASU PRESENTI:", len(validi))
print("VS_ASU VUOTI:", len(righe) - len(validi))

if validi:
    print("\nDISTRIBUZIONE RUOTE:")
    print(Counter(r["RUOTA"] for r in validi))

    print("\nPRIMI 20 RIFERIMENTI CON VS:")
    for r in validi[:20]:
        print(
            r["RUOTA"], r["DATA"], r["TERNA"],
            "| VS:", r["VS_ASU"],
            "| PESO:", r["PESO"],
            "| RANGHI:", r["RANGHI_S"],
            "| SOMMA28:", r["SOMMA_28_RANGHI_ASC"]
        )
