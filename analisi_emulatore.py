import csv
import itertools
from collections import Counter, defaultdict
from bisect import bisect_left, bisect_right

INPUT = "classifica_emulatore_v1.csv"
OUTPUT = "classifica_emulatore_v1_analizzata.csv"


def numeri(terna):
    return tuple(
        int(n)
        for n in terna.strip().split("-")
    )


def leggi(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        return list(reader), list(reader.fieldnames)


def percentile(v, ordinati):
    if len(ordinati) <= 1:
        return 0.5

    sx = bisect_left(ordinati, v)
    dx = bisect_right(ordinati, v)

    return (sx + dx - 1) / (2 * (len(ordinati) - 1))


righe, campi = leggi(INPUT)

for r in righe:
    r["_VS"] = int(r["VS_EMULATO"])
    r["_NUM"] = numeri(r["terna"])

righe.sort(
    key=lambda r: (-r["_VS"], r["terna"])
)

valori = sorted(r["_VS"] for r in righe)

for r in righe:
    r["VS_RELATIVO"] = round(
        percentile(r["_VS"], valori) * 5000
    )


print("=" * 60)
print("TIMELINE R - ANALISI EMULATORE")
print("=" * 60)

print("TERNE:", len(righe))


# FREQUENZA DEI NUMERI NELLE VARIE TOP

for limite in (10, 25, 50, 100, len(righe)):

    top = righe[:limite]

    frequenze = Counter(
        n
        for r in top
        for n in r["_NUM"]
    )

    print(f"\nTOP {limite} - NUMERI PIU PRESENTI")

    for n, f in sorted(
        frequenze.items(),
        key=lambda x: (-x[1], x[0])
    )[:10]:

        print(
            f"{n:02d} : {f:4d} "
            f"({100*f/limite:6.2f}%)"
        )

    print(
        "NUMERI DISTINTI:",
        len(frequenze)
    )


# FREQUENZA AMBI

ambi = Counter(
    coppia
    for r in righe[:100]
    for coppia in itertools.combinations(
        sorted(r["_NUM"]), 2
    )
)

print("\nTOP 100 - AMBI PIU PRESENTI")

for (a, b), f in sorted(
    ambi.items(),
    key=lambda x: (-x[1], x[0])
)[:20]:

    print(f"{a:02d}-{b:02d} : {f}")


# ANALISI COMPLESSIVA NUMERI

dati = defaultdict(list)

for r in righe:
    for n in r["_NUM"]:
        dati[n].append(r["_VS"])

statistiche = []

for n in range(1, 91):

    v = dati[n]

    if not v:
        continue

    statistiche.append({
        "NUMERO": n,
        "PRESENZE": len(v),
        "MEDIA_VS": sum(v) / len(v),
        "MAX_VS": max(v),
        "MIN_VS": min(v),
    })


print("\nTOP 20 NUMERI PER MEDIA V.S.")
print("(Descrittivo: confrontare anche il numero di presenze)")

statistiche.sort(
    key=lambda x: (
        -x["MEDIA_VS"],
        x["NUMERO"]
    )
)

for s in statistiche[:20]:

    print(
        f"{s['NUMERO']:02d} | "
        f"PRESENZE={s['PRESENZE']:3d} | "
        f"MEDIA={s['MEDIA_VS']:.2f} | "
        f"MAX={s['MAX_VS']}"
    )


# ESPORTAZIONE CON V.S. RELATIVO

for r in righe:
    del r["_VS"]
    del r["_NUM"]

if "VS_RELATIVO" not in campi:
    campi.append("VS_RELATIVO")

with open(
    OUTPUT,
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=campi,
        delimiter=";"
    )

    writer.writeheader()
    writer.writerows(righe)


print("\nOUTPUT:", OUTPUT)
print("INPUT NON MODIFICATO")