#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R411 - VALIDAZIONE ESTERNA ASU SU BARI 22/12/2026 (20 TERNE).

Esegue in un solo comando:
1) recupera R409.18, benchmark e archivio se mancanti;
2) ricostruisce il master R409;
3) calcola le feature delle 20 terne ASU di Bari 22/12/2026;
4) addestra i tre modelli congelati esclusivamente sui 30 casi Mattia
   degli altri tre gruppi (BA 22/12 escluso integralmente);
5) misura ranking sulle 20 etichette ASU e separatamente sulle 10 terne
   aggiuntive non presenti nel benchmark Mattia.

Le prime 10 terne della lista ASU si sovrappongono alle combinazioni del
benchmark Mattia, ma i target ASU sono quelli pubblicati da As-universo.
Le successive 10 sono nuove rispetto al benchmark Mattia.
Nessun tuning sui target ASU. Non modifica R408.

Uso:
  py R411_TUTTO_IN_UNO.py
  py R411_TUTTO_IN_UNO.py "Estrazionales lotto.txt" benchmark_mattia_40.csv
"""
import csv, json, math, subprocess, sys, urllib.request
from pathlib import Path
from datetime import datetime
from collections import defaultdict

BASE = "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/"
FORUM = "https://forum.lottoced.com/threads/timeline-sequenza-temporale.2194107/page-156"
SOURCE_POST = "#3.110"
TEST_GROUP = ("BA", "2026-12-22")

# Trascrizione letterale della lista ASU: prime 20 terne, ordine V.S. crescente,
# Bari 22/12/2026, lista progressiva per ruota. La scala 860 e' coerente con la successiva spiegazione ASU, ma non e' esplicitata nel post #3.110.
ASU = [
    ("21-44-61", 2266),
    ("05-21-61", 2648),
    ("21-28-61", 2695),
    ("04-21-61", 2770),
    ("21-23-61", 2811),
    ("21-61-80", 2833),
    ("21-61-82", 2860),
    ("21-45-61", 2865),
    ("21-32-61", 2974),
    ("17-21-61", 3023),
    ("18-21-61", 3235),
    ("21-58-61", 3309),
    ("15-21-61", 3402),
    ("21-61-85", 3411),
    ("21-61-88", 3416),
    ("21-25-61", 3466),
    ("21-39-61", 3476),
    ("21-61-89", 3486),
    ("21-61-83", 3584),
    ("13-21-61", 3638),
]
FEATURES = ["PESO_RUOTA", "T_base_6", "T_blocchi7_2",
            "S_base_6", "T_blocchi7_3", "E18_SELF_2"]
CANDIDATES = {
    "SEI_FEATURE_alpha1": (FEATURES, 1.0),
    "SEI_SENZA_S_base_6_alpha1": ([x for x in FEATURES if x != "S_base_6"], 1.0),
    "SEI_SENZA_T_blocchi7_2_alpha10": ([x for x in FEATURES if x != "T_blocchi7_2"], 10.0),
}

def get_file(folder, name, url=None):
    p = folder / name
    if p.is_file() and p.stat().st_size:
        return p
    req = urllib.request.Request(url or (BASE + name),
                                headers={"User-Agent": "LottoTimeline-R411/1.0"})
    with urllib.request.urlopen(req, timeout=120) as response:
        data = response.read()
    if not data:
        raise RuntimeError("Download vuoto: " + name)
    p.write_bytes(data)
    return p

def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def canon(s):
    parts = str(s).strip().replace(".", "-").replace("/", "-").split("-")
    if len(parts) != 3:
        raise ValueError("Terna non valida: " + str(s))
    return "-".join(f"{int(x):02d}" for x in parts)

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
            raise ValueError("Matrice singolare")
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

def num(row, key):
    try:
        return float(str(row.get(key, "")).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None

def fit_predict(train, test, feats, alpha):
    raw = [[num(r, f) for f in feats] for r in train]
    if any(v is None for x in raw for v in x):
        raise ValueError("Feature mancante nel training")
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
            raise ValueError("Feature mancante nel test")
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

def build_test_features(folder, archive):
    import timeline_r
    from eventi import misura_eventi_ruota
    from R409_11_FEATURE_MATTIA import dim07_blocchi7

    dati, sha = timeline_r.carica(str(archive))
    rows_out = []
    for terna_txt, vs in ASU:
        t = timeline_r.terna(terna_txt)
        w = timeline_r.ruota("BA")
        d = timeline_r.data_iso("22/12/2026")
        rows = [r for r in dati[w] if r[0] <= d]
        if not rows or rows[-1][0] != d:
            raise ValueError(f"Data assente/inattiva nell'archivio: BA {d}")
        rev, prof = timeline_r.profili(rows, 7)
        fin = timeline_r.FINESTRE[7]
        sb, tb, p = timeline_r.misura(t, rev, prof, fin, 7)
        s7, t7 = dim07_blocchi7(rows, t, fin)
        ev = misura_eventi_ruota(rows, t)
        z = {"ruota":"BA", "data":"2026-12-22", "terna":canon(terna_txt),
             "VS_ASU":vs, "SHA256_ARCHIVIO":sha}
        for prefix, vals in [("S_base",sb),("T_base",tb),("S_blocchi7",s7),("T_blocchi7",t7)]:
            for i,v in enumerate(vals,1):
                z[f"{prefix}_{i}"] = v
        for i,v in enumerate(p,1):
            z[f"P{i}"] = v
        z["PESO_RUOTA"] = sum(p) if all(x is not None for x in p) else None
        for dim in (18,7):
            for fam in ("N1","N2","N3","ANY","SELF"):
                for j in (1,2,3):
                    z[f"E{dim}_{fam}_{j}"] = ev[f"E{dim}_{fam}_{j}"]
        rows_out.append(z)
    return rows_out, sha

def main():
    folder = Path(__file__).resolve().parent
    archive = Path(sys.argv[1]).expanduser() if len(sys.argv)>1 else Path("Estrazionales lotto.txt")
    benchmark = Path(sys.argv[2]).expanduser() if len(sys.argv)>2 else Path("benchmark_mattia_40.csv")
    if not archive.is_absolute():
        archive = folder / archive
    if not benchmark.is_absolute():
        benchmark = folder / benchmark

    get_file(folder, "R409_18_TUTTO_IN_UNO.py")
    get_file(folder, "benchmark_mattia_40.csv")
    if not archive.is_file():
        get_file(folder, archive.name,
                 "https://raw.githubusercontent.com/Lottopyrhon/Estrazioni_Unificate/refs/heads/main/Estrazionales%20lotto.txt")
    if not benchmark.is_file():
        raise FileNotFoundError("Benchmark Mattia non trovato: " + str(benchmark))

    cmd = [sys.executable, str(folder/"R409_18_TUTTO_IN_UNO.py"),
           str(archive), str(benchmark)]
    print(">>>", subprocess.list2cmdline(cmd), flush=True)
    subprocess.run(cmd, cwd=str(folder), check=True)

    master_path = folder / "R409_MASTER_STUDIO.csv"
    if not master_path.is_file():
        raise RuntimeError("R409 non ha prodotto R409_MASTER_STUDIO.csv")
    master = read_csv(master_path)
    train = [r for r in master
             if (r.get("ruota","").strip(), r.get("data","").strip()) != TEST_GROUP]
    if len(train) != 30:
        raise RuntimeError(f"Training atteso 30 righe, trovate {len(train)}")
    if len({(r["ruota"].strip(),r["data"].strip()) for r in train}) != 3:
        raise RuntimeError("Numero gruppi training inatteso: devono essere 3")

    test, archive_sha = build_test_features(folder, archive)
    if len(test) != 20 or len({r["terna"] for r in test}) != 20:
        raise RuntimeError("Join ASU: numero righe o terne duplicate inatteso")

    overlap = {canon(x[0]) for x in ASU[:10]}
    novel = {canon(x[0]) for x in ASU[10:]}
    master_keys = {canon(r["terna"]) for r in master
                   if (r.get("ruota","").strip(),r.get("data","").strip()) == TEST_GROUP}
    if not overlap.issubset(master_keys):
        raise RuntimeError("Le prime 10 terne ASU non coincidono con il gruppo Mattia atteso")
    if novel & master_keys:
        raise RuntimeError("Le 10 terne dichiarate nuove risultano già nel benchmark Mattia")

    actual = [r["VS_ASU"] for r in test]
    output = []
    summaries = []
    for name,(feats,alpha) in CANDIDATES.items():
        pred = fit_predict(train,test,feats,alpha)
        all_m = metrics(actual,pred)
        novel_ids = [i for i,r in enumerate(test) if r["terna"] in novel]
        novel_m = metrics([actual[i] for i in novel_ids],[pred[i] for i in novel_ids])
        summaries.append({"modello":name,"feature":feats,"alpha":alpha,
                          "metriche_20_terne_ASU":all_m,
                          "metriche_10_terne_nuove":novel_m})
        pred_ranks = ranks(pred)
        actual_ranks = ranks(actual)
        for i,r in enumerate(test):
            output.append({
                "ruota":r["ruota"],"data":r["data"],"terna":r["terna"],
                "VS_ASU":r["VS_ASU"],"rango_ASU":actual_ranks[i],
                "predizione_modello":pred[i],"rango_predetto":pred_ranks[i],
                "nuova_rispetto_benchmark_Mattia":r["terna"] in novel,
                "modello":name,"alpha":alpha
            })

    detail = folder/"R411_VALIDAZIONE_ASU_DETTAGLIO.csv"
    with open(detail,"w",encoding="utf-8-sig",newline="") as f:
        wr=csv.DictWriter(f,fieldnames=list(output[0]),delimiter=";")
        wr.writeheader();wr.writerows(output)

    report = {
        "motore":"R411_TUTTO_IN_UNO",
        "esecuzione":datetime.now().isoformat(timespec="seconds"),
        "fonte":{"forum":FORUM,"post":SOURCE_POST,"autore":"As-universo",
                 "data":"22/12/2026","ruota":"BA","ambito":"lista progressiva per ruota, 20 righe; scala 860 da considerare coerente ma non esplicitata nel post #3.110"},
        "archivio_sha256":archive_sha,
        "casi_ASU":20,"casi_nuovi_rispetto_benchmark_Mattia":10,
        "cautela_fonte":"Il post #3.110 pubblica 20 righe in ordine progressivo ma non nomina esplicitamente la scala 860; la successiva spiegazione #3.142 distingue la scansione 8600 e quella 860 per singola ruota. Interpretare quindi il test come condizionato alla corretta attribuzione della lista alla scala 860.",
        "casi_sovrapposti_con_benchmark_Mattia":10,
        "training_casi":len(train),"training_gruppi":sorted({r["ruota"]+" "+r["data"] for r in train}),
        "gruppo_test_escluso_integralmente_dal_training":"BA 22/12/2026",
        "modelli_congelati":summaries,
        "interpretazione":(
            "Validazione esterna su 20 valori V.S. ASU pubblicati per Bari 22/12/2026. "
            "Il training usa solo 30 casi Mattia degli altri tre gruppi. Le prime 10 combinazioni "
            "si sovrappongono al benchmark Mattia ma i target sono i valori ASU; le ultime 10 "
            "sono combinazioni nuove rispetto al benchmark. La metrica sulle 10 nuove è la verifica "
            "più indipendente. Le coppie non sono osservazioni statisticamente indipendenti e un solo "
            "gruppo non dimostra la formula originale."
        ),
        "R408_modificato":False,
        "file_prodotti":[str(detail),"R411_RAPPORTO_FINALE.json"]
    }
    (folder/"R411_RAPPORTO_FINALE.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("\n"+"="*72)
    print("R411 COMPLETATO")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("R408 NON MODIFICATO")
    print("="*72)

if __name__=="__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print("ERRORE: pipeline R409 terminata con codice",e.returncode)
        sys.exit(e.returncode)
    except Exception as e:
        print("ERRORE R411:",e)
        sys.exit(1)
