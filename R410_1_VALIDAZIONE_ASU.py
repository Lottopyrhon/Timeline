#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R410.1 - VALIDAZIONE ESTERNA SU RIFERIMENTI ASU PUBBLICATI.

Test indipendente rispetto alle etichette Mattia:
- training: 30 righe dei tre gruppi Mattia diversi da NA 19/12/2026;
- test: 10 terne NA 19/12/2026 con V.S. pubblicati da As-universo nel post
  #3.142, pagina 158 del thread LottoCED;
- i tre modelli e gli alpha sono congelati prima di leggere i V.S. ASU;
- nessun riaddestramento sul gruppo test e nessuna selezione del modello sul test.

Uso:
  py R410_1_VALIDAZIONE_ASU.py R409_MASTER_STUDIO.csv

Produce:
  R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv
  R410_1_VALIDAZIONE_ASU_RAPPORTO.json

Non modifica R408 né i file R409.
Le metriche misurano soltanto l'ordinamento dei dieci riferimenti, non la
ricostruzione numerica della formula originale V.S.
"""
import argparse, csv, json, math
from collections import defaultdict
from datetime import datetime

SOURCE = {
    "forum": "https://forum.lottoced.com/threads/timeline-sequenza-temporale.2194107/page-158",
    "post": "#3.142",
    "autore_valori": "As-universo",
    "data_estrazione": "19/12/2026",
    "ruota": "NA",
    "ambito": "V.S. 860, classifica singola ruota",
}
TARGET = {
    "21-34-41": 2622,
    "34-41-88": 2869,
    "03-34-41": 2995,
    "05-34-41": 3176,
    "04-34-41": 3290,
    "20-34-41": 3362,
    "34-41-83": 3823,
    "34-41-59": 3848,
    "20-34-47": 3952,
    "34-41-85": 3971,
}
FEATURES = ["PESO_RUOTA", "T_base_6", "T_blocchi7_2",
            "S_base_6", "T_blocchi7_3", "E18_SELF_2"]
CANDIDATES = {
    "SEI_FEATURE_alpha1": (FEATURES, 1.0),
    "SEI_SENZA_S_base_6_alpha1": ([x for x in FEATURES if x != "S_base_6"], 1.0),
    "SEI_SENZA_T_blocchi7_2_alpha10": ([x for x in FEATURES if x != "T_blocchi7_2"], 10.0),
}
TEST_GROUP = ("NA", "2026-12-19")

def num(row, key):
    try:
        return float(str(row.get(key, "")).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None

def canon(s):
    parts = str(s).strip().replace(".", "-").replace("/", "-").split("-")
    if len(parts) != 3:
        return str(s).strip()
    try:
        return "-".join(f"{int(x):02d}" for x in parts)
    except ValueError:
        return str(s).strip()

def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = ((i + 1) + j) / 2.0
        for k in range(i, j):
            out[order[k]] = rank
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
    raw = [[num(r, f) for f in feats] for r in train]
    if any(v is None for x in raw for v in x):
        raise ValueError("feature mancante nel training")
    by_group = defaultdict(list)
    for i, r in enumerate(train):
        by_group[(r["ruota"].strip(), r["data"].strip())].append(i)
    target = [None] * len(train)
    for ids in by_group.values():
        vals = [num(train[i], "VS_MATTIA") for i in ids]
        if any(v is None for v in vals):
            raise ValueError("VS Mattia mancante nel training")
        rr = ranks(vals)
        den = max(1, len(ids) - 1)
        for pos, idx in enumerate(ids):
            target[idx] = (rr[pos] - 1.0) / den

    means, scales = [], []
    for col in zip(*raw):
        mu = sum(col) / len(col)
        sd = math.sqrt(sum((v - mu) ** 2 for v in col) / len(col))
        means.append(mu)
        scales.append(sd if sd > 1e-12 else 1.0)
    X = [[(v - means[j]) / scales[j] for j, v in enumerate(row)] for row in raw]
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
        vals = [num(r, f) for f in feats]
        if any(v is None for v in vals):
            raise ValueError("feature mancante nel test")
        z = [1.0] + [(v - means[j]) / scales[j] for j, v in enumerate(vals)]
        pred.append(sum(u * v for u, v in zip(beta, z)))
    return pred

def metrics(actual, pred):
    ar, pr = ranks(actual), ranks(pred)
    decided = correct = ties = 0
    for i in range(len(actual)):
        for j in range(i + 1, len(actual)):
            da, dp = actual[i] - actual[j], pred[i] - pred[j]
            if da == 0 or abs(dp) < 1e-12:
                ties += 1
            else:
                decided += 1
                correct += int(da * dp > 0)
    ma, mp = sum(ar)/len(ar), sum(pr)/len(pr)
    va = sum((x-ma)**2 for x in ar)
    vp = sum((x-mp)**2 for x in pr)
    rho = sum((x-ma)*(y-mp) for x,y in zip(ar,pr)) / math.sqrt(va*vp) if va and vp else None
    mae = sum(abs(x-y) for x,y in zip(ar,pr))/len(ar)
    return {"coppie_corrette": correct, "coppie_decise": decided,
            "coppie_tie": ties, "accuratezza_pairwise": correct/decided if decided else None,
            "spearman_rho": rho, "mae_rank": mae}

def main():
    ap = argparse.ArgumentParser(description="Validazione esterna su classifica V.S. ASU")
    ap.add_argument("csv", help="R409_MASTER_STUDIO.csv prodotto dalla pipeline R409")
    ap.add_argument("-o", "--output", default="R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv")
    ap.add_argument("--report", default="R410_1_VALIDAZIONE_ASU_RAPPORTO.json")
    args = ap.parse_args()
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=delim))
    if not rows:
        raise SystemExit("CSV master vuoto")
    needed = ["ruota", "data", "terna", "VS_MATTIA"] + FEATURES
    missing = [k for k in needed if k not in rows[0]]
    if missing:
        raise SystemExit("Colonne mancanti: " + ", ".join(missing))

    test = []
    for r in rows:
        if (r["ruota"].strip(), r["data"].strip()) == TEST_GROUP:
            key = canon(r["terna"])
            if key in TARGET:
                rr = dict(r)
                rr["VS_ASU"] = TARGET[key]
                test.append(rr)
    found = {canon(r["terna"]) for r in test}
    absent = sorted(set(TARGET) - found)
    duplicates = sorted(k for k in found if sum(canon(r["terna"]) == k for r in test) > 1)
    if absent or duplicates or len(test) != 10:
        raise SystemExit("Join non valido: assenti=" + repr(absent) + " duplicati=" + repr(duplicates) + " righe=" + str(len(test)))

    train = [r for r in rows if (r["ruota"].strip(), r["data"].strip()) != TEST_GROUP]
    train_groups = sorted({r["ruota"].strip() + " " + r["data"].strip() for r in train})
    actual_asu = [float(r["VS_ASU"]) for r in test]
    actual_mattia = [num(r, "VS_MATTIA") for r in test]
    if any(v is None for v in actual_mattia):
        raise SystemExit("VS Mattia mancante nei 10 casi di confronto")

    output = []
    summaries = []
    for name, (feats, alpha) in CANDIDATES.items():
        pred = fit_predict(train, test, feats, alpha)
        m = metrics(actual_asu, pred)
        m_mattia = metrics(actual_mattia, pred)
        summaries.append({"modello": name, "feature": feats, "alpha": alpha,
                          "metriche_vs_ASU": m, "metriche_vs_Mattia": m_mattia})
        for i, r in enumerate(test):
            output.append({
                "ruota": "NA", "data": "19/12/2026", "terna": canon(r["terna"]),
                "VS_ASU": int(r["VS_ASU"]), "VS_MATTIA": int(actual_mattia[i]),
                "predizione_modello": pred[i], "rango_ASU": ranks(actual_asu)[i],
                "rango_Mattia": ranks(actual_mattia)[i],
                "rango_predetto": ranks(pred)[i], "modello": name, "alpha": alpha,
            })
    fields = list(output[0].keys())
    with open(args.output, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        w.writeheader()
        w.writerows(output)
    report = {
        "motore": "R410.1_VALIDAZIONE_ESTERNA_ASU",
        "esecuzione": datetime.now().isoformat(timespec="seconds"),
        "fonte": SOURCE, "casi_test": len(test), "casi_training": len(train),
        "gruppi_training": train_groups,
        "gruppo_test_escluso_integralmente_dal_training": "NA 19/12/2026",
        "terze_joinate": sorted(found), "terze_assenti": absent,
        "modelli_congelati": summaries,
        "interpretazione": (
            "Validazione esterna di ordinamento su dieci valori V.S. pubblicati da As-universo. "
            "Il training usa esclusivamente i 30 riferimenti Mattia degli altri tre gruppi. "
            "I dieci casi di test sono esclusi dal training. Il confronto con Mattia è diagnostico; "
            "la metrica primaria è quella contro i V.S. ASU. Campione singolo e piccolo: non dimostra "
            "la formula originale né autorizza una percentuale di ricostruzione."
        ),
        "R408_modificato": False,
        "output_csv": args.output,
    }
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
