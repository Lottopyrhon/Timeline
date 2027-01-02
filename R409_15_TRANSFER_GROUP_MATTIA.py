#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R409.15 - trasferimento leave-one-group-out su benchmark Mattia.
Ogni fold esclude completamente una ruota/data: il modello apprende dagli altri
tre gruppi e ordina le 10 terne del gruppo escluso. Target e feature sono
normalizzati usando solo il training; il target è un rango normalizzato dentro
ciascun gruppo di training, per evitare di apprendere differenze di livello
tra date/ruote. Non modifica R408 e non ricostruisce il V.S. originale.
Uso: py R409_15_TRANSFER_GROUP_MATTIA.py R409_MASTER_STUDIO.csv
"""
import argparse, csv, json, math
from collections import defaultdict

FEATURES = ["PESO_RUOTA", "T_base_6", "T_blocchi7_2",
            "S_base_6", "T_blocchi7_3", "E18_SELF_2"]
MODELS = {
    "PESO_SOLO": ["PESO_RUOTA"],
    "TRIADE_TEMPO_SPAZIO": ["T_base_6", "T_blocchi7_3", "S_base_6"],
    "SEI_FEATURE": FEATURES,
}
ALPHAS = [1.0, 10.0, 100.0]

def num(row, key):
    try:
        return float(str(row.get(key, "")).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None

def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        r = ((i + 1) + j) / 2.0
        for k in order[i:j]:
            out[order[k]] = r
        i = j
    return out

def solve(A, b):
    n = len(b)
    m = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            raise ValueError("matrice singolare")
        m[c], m[p] = m[p], m[c]
        q = m[c][c]
        for j in range(c, n + 1):
            m[c][j] /= q
        for r in range(n):
            if r == c:
                continue
            q = m[r][c]
            for j in range(c, n + 1):
                m[r][j] -= q * m[c][j]
    return [m[i][n] for i in range(n)]

def fit_predict(train, test, feats, alpha):
    X0 = [[num(r, f) for f in feats] for r in train]
    if any(v is None for x in X0 for v in x):
        return None
    # Rango target normalizzato separatamente dentro ciascun gruppo training.
    by_group = defaultdict(list)
    for i, r in enumerate(train):
        by_group[(r["ruota"].strip(), r["data"].strip())].append(i)
    target = [None] * len(train)
    for ids in by_group.values():
        vals = [num(train[i], "VS_MATTIA") for i in ids]
        if any(v is None for v in vals):
            return None
        rr = ranks(vals)
        den = max(1, len(ids) - 1)
        for pos, idx in enumerate(ids):
            target[idx] = (rr[pos] - 1.0) / den

    means, scales = [], []
    for col in zip(*X0):
        mu = sum(col) / len(col)
        sd = math.sqrt(sum((v - mu) ** 2 for v in col) / len(col))
        means.append(mu)
        scales.append(sd if sd > 1e-12 else 1.0)
    X = [[(v - means[j]) / scales[j] for j, v in enumerate(row)] for row in X0]
    ym = sum(target) / len(target)
    ys = math.sqrt(sum((v - ym) ** 2 for v in target) / len(target)) or 1.0
    y = [(v - ym) / ys for v in target]

    p = len(feats) + 1
    A = [[0.0] * p for _ in range(p)]
    b = [0.0] * p
    for x, t in zip(X, y):
        z = [1.0] + x
        for a in range(p):
            b[a] += z[a] * t
            for c in range(p):
                A[a][c] += z[a] * z[c]
    for j in range(1, p):
        A[j][j] += alpha
    beta = solve(A, b)

    pred = []
    for r in test:
        raw = [num(r, f) for f in feats]
        if any(v is None for v in raw):
            return None
        z = [1.0] + [(v - means[j]) / scales[j] for j, v in enumerate(raw)]
        pred.append(sum(u * v for u, v in zip(beta, z)))
    return pred

def main():
    ap = argparse.ArgumentParser(description="R409.15 trasferimento leave-one-group-out")
    ap.add_argument("csv", help="R409_MASTER_STUDIO.csv oppure CSV feature R409.11")
    ap.add_argument("-o", "--output", default="R409_15_TRANSFER_GROUP_MATTIA.csv")
    args = ap.parse_args()
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=delim))
    if not rows:
        raise SystemExit("CSV vuoto")
    required = ["ruota", "data", "VS_MATTIA"] + FEATURES
    missing = [k for k in required if k not in rows[0]]
    if missing:
        raise SystemExit("Colonne mancanti: " + ", ".join(missing))

    groups = defaultdict(list)
    for r in rows:
        groups[(r["ruota"].strip(), r["data"].strip())].append(r)

    results = []
    for held_key, test in sorted(groups.items()):
        train = [r for key, rs in groups.items() if key != held_key for r in rs]
        actual = [num(r, "VS_MATTIA") for r in test]
        if any(v is None for v in actual):
            continue
        for model, feats in MODELS.items():
            for alpha in ALPHAS:
                pred = fit_predict(train, test, feats, alpha)
                if pred is None:
                    continue
                correct = decided = ties = 0
                for i in range(len(test)):
                    for j in range(i + 1, len(test)):
                        da = actual[i] - actual[j]
                        dp = pred[i] - pred[j]
                        if da == 0 or abs(dp) < 1e-12:
                            ties += 1
                            continue
                        decided += 1
                        if da * dp > 0:
                            correct += 1
                ar, pr = ranks(actual), ranks(pred)
                mae = sum(abs(a - b) for a, b in zip(ar, pr)) / len(test)
                results.append({
                    "gruppo_escluso": held_key[0] + " " + held_key[1],
                    "modello": model, "feature": "+".join(feats), "alpha": alpha,
                    "n_train": len(train), "n_test": len(test),
                    "coppie_decise": decided, "coppie_tie_o_escluse": ties,
                    "accuratezza_pairwise": correct / decided if decided else "",
                    "mae_rank": mae,
                })

    fields = ["gruppo_escluso", "modello", "feature", "alpha", "n_train",
              "n_test", "coppie_decise", "coppie_tie_o_escluse",
              "accuratezza_pairwise", "mae_rank"]
    with open(args.output, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        w.writeheader()
        w.writerows(results)

    print(json.dumps({
        "motore": "R409_15_TRANSFER_GROUP_MATTIA",
        "casi": len(rows), "gruppi": len(groups),
        "fold": "leave-one-group-out: ogni gruppo test è escluso interamente dal training",
        "modelli": list(MODELS), "alpha": ALPHAS,
        "risultati": len(results), "output": args.output,
        "nota": "Valuta trasferimento dell'ordinamento tra ruote/date; non dimostra la formula V.S. originale."
    }, ensure_ascii=False, indent=2))
    print("\nRISULTATI (gruppo completamente escluso dal training)")
    for r in results:
        acc = r["accuratezza_pairwise"]
        print(f'{r["gruppo_escluso"]:18s} {r["modello"]:22s} a={r["alpha"]:5.1f} '
              f'pair={acc if acc != "" else float("nan"):.3f} MAE-rank={r["mae_rank"]:.3f} '
              f'coppie={r["coppie_decise"]}')

if __name__ == "__main__":
    main()
