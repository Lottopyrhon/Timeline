
import csv
import itertools
import statistics
from pathlib import Path

BASE = Path("riferimenti")

def leggi(nome):
    with (BASE / nome).open(
        encoding="utf-8-sig", newline=""
    ) as f:
        return list(csv.DictReader(f, delimiter=";"))

b = leggi("timeline_r_csv_originale.csv")
a = [
    x for x in leggi("prova_determinante_176.csv")
    if x["VS_ASU"].strip() and x["RUOTA"] == "BA"
]
s = {
    x["terna"]: x
    for x in leggi("asu_bari_2026-12-01_dim07_28-41.csv")
}
bm = {x["terna"]: x for x in b}

cases = []
for x in a:
    tern = x["TERNA"]
    if tern not in bm or tern not in s:
        continue
    spatial = sum(
        int(s[tern][f"S{k}_ASU"]) for k in range(1, 7)
    )
    d = int(x["VS_ASU"]) - (2884 - 7 * spatial)
    cases.append((bm[tern], d))

if not cases:
    raise RuntimeError("Nessun caso BA abbinato.")

names = [
    "R_S1", "R_S2", "R_S3", "R_S4", "R_S5", "R_S6",
    "R_T1", "R_T2", "R_T3", "R_T4", "R_T5", "R_T6",
    "R_P"
]

rank_values = {}
for col in ("P1", "P2", "P3"):
    population = [int(x[col]) for x in b]
    for direction in ("ASC", "DESC"):
        name = f"R_{col}_{direction}"
        if direction == "ASC":
            rank_values[name] = {
                v: 1 + sum(z < v for z in population)
                for v in set(population)
            }
        else:
            rank_values[name] = {
                v: 1 + sum(z > v for z in population)
                for v in set(population)
            }
        names.append(name)

values = {}
for name in names:
    if name in rank_values:
        col = name.split("_")[1]
        values[name] = [
            rank_values[name][int(row[col])]
            for row, _ in cases
        ]
    else:
        values[name] = [
            int(row[name]) for row, _ in cases
        ]

target = [d for _, d in cases]
results = []

# D = C + a*R_i + b*(R_j*R_k)
for i in range(len(names)):
    for j, k in itertools.combinations(range(len(names)), 2):
        if i == j or i == k:
            continue

        for ca, cb in itertools.product(range(-3, 4), repeat=2):
            if cb == 0:
                continue

            residuals = [
                target[t]
                - ca * values[names[i]][t]
                - cb * values[names[j]][t]
                    * values[names[k]][t]
                for t in range(len(cases))
            ]

            constant = statistics.median(residuals)
            errors = [
                abs(v - constant) for v in residuals
            ]

            results.append((
                sum(errors) / len(errors),
                max(errors),
                sum(v == constant for v in residuals),
                names[i], names[j], names[k],
                ca, cb, constant
            ))

results.sort()

print("CASI:", len(cases))
print("RANGHI:", len(names))
print("FORMULE:", len(results))
print()
print("MAE | MAX | ESATTI | LINEARE | PRODOTTO | COEFF | COSTANTE")

for r in results[:20]:
    print(
        f"{r[0]:.2f} | {r[1]:.2f} | "
        f"{r[2]}/{len(cases)} | {r[3]} | "
        f"{r[4]}*{r[5]} | {r[6]},{r[7]} | {r[8]:.2f}"
    )

print()
print("TEST ESPLORATIVO: NON CERTIFICA LA FORMULA ASU.")
