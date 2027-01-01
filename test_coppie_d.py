import csv
import itertools

def leggi(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))

asu = leggi(
    "riferimenti/asu_bari_2026-12-01_dim07_28-41.csv"
)

det = {
    x["TERNA"]: x
    for x in leggi("riferimenti/prova_determinante_176.csv")
    if x["RUOTA"] == "BA" and x["VS_ASU"].strip()
}

timeline = {
    x["terna"]: x
    for x in leggi("riferimenti/timeline_r_csv_originale.csv")
}

c1 = [
    "P1", "P2", "P3", "PESO",
    "R_S1", "R_S2", "R_S3", "R_S4", "R_S5", "R_S6",
    "R_T1", "R_T2", "R_T3", "R_T4", "R_T5", "R_T6",
    "R_P"
]

c2 = [
    "SOMMA_IND_7",
    "ANY14",
    "H6",
    "RANGHI_S",
    "SOMMA_28_RANGHI_ASC",
    "RANGO_SOMMA_SU_860",
    "RANGO_PESO_DESC_860",
    "RANGO_PESO_DESC_88"
]

z = [
    (int(x["VS_MENO_SCARTO"]),
     timeline[x["terna"]],
     det[x["terna"]])
    for x in asu
    if x["terna"] in timeline and x["terna"] in det
]

v = {
    c: [
        int(q[1][c]) if c in c1 else int(q[2][c])
        for q in z
    ]
    for c in c1 + c2
}

risultati = []

for x, y in itertools.combinations(v, 2):
    for a, b in itertools.product(range(-10, 11), repeat=2):

        if a == 0 or b == 0:
            continue

        errori = [
            abs(q[0] - a*u - b*w)
            for q, u, w in zip(z, v[x], v[y])
        ]

        risultati.append((
            sum(errori) / len(errori),
            max(errori),
            x, a, y, b,
            sum(e == 0 for e in errori)
        ))

risultati.sort()

print("MAE | MAX | FORMULA | ESATTI")

for mae, mx, x, a, y, b, esatti in risultati[:15]:
    print(
        round(mae, 2), "|",
        mx, "|",
        f"{a}*{x} + {b}*{y}", "|",
        f"{esatti}/12"
    )

print("FORMULE PERFETTE:",
      sum(r[0] == 0 for r in risultati))

print("CASI:", len(z))
print("ARCHIVI E CSV NON MODIFICATI")