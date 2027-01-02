#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R409 MASTER - pipeline unico per verifica e studio dei riferimenti Mattia.

Uso:
  py R409_MASTER.py "Estrazionales lotto.txt" benchmark_mattia_40.csv

Dipendenze locali (nella stessa cartella):
  timeline_r.py, eventi.py,
  R409_11_FEATURE_MATTIA.py, R409_12_ANALISI_MATTIA.py,
  R409_13_LOOCV_MATTIA.py, R409_14_PAIRWISE_MATTIA.py

Produce un solo CSV finale: R409_MASTER_STUDIO.csv.
Gli intermedi vengono creati in una cartella temporanea e cancellati.
Non modifica R408 e non presenta le stime come formula V.S. originale.
"""
import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

FEATURE_SCRIPT = "R409_11_FEATURE_MATTIA.py"
ANALYSIS_SCRIPT = "R409_12_ANALISI_MATTIA.py"
LOOCV_SCRIPT = "R409_13_LOOCV_MATTIA.py"
PAIRWISE_SCRIPT = "R409_14_PAIRWISE_MATTIA.py"

def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def run(script, args, folder):
    path = folder / script
    if not path.is_file():
        raise FileNotFoundError(f"Script richiesto non trovato: {path}")
    cmd = [sys.executable, str(path)] + [str(x) for x in args]
    print("\n>>>", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(folder), check=True)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivio", help="Archivio estrazioni completo")
    ap.add_argument("benchmark", help="CSV dei riferimenti V.S. Mattia")
    ap.add_argument("-o", "--output", default="R409_MASTER_STUDIO.csv")
    args = ap.parse_args()

    folder = Path(__file__).resolve().parent
    archive = Path(args.archivio).expanduser().resolve()
    benchmark = Path(args.benchmark).expanduser().resolve()
    if not archive.is_file():
        raise SystemExit(f"Archivio non trovato: {archive}")
    if not benchmark.is_file():
        raise SystemExit(f"Benchmark non trovato: {benchmark}")

    dependencies = ["timeline_r.py", "eventi.py", FEATURE_SCRIPT,
                    ANALYSIS_SCRIPT, LOOCV_SCRIPT, PAIRWISE_SCRIPT]
    missing = [x for x in dependencies if not (folder / x).is_file()]
    if missing:
        raise SystemExit("Dipendenze mancanti nella cartella dello script: " + ", ".join(missing))

    with tempfile.TemporaryDirectory(prefix="r409_master_") as tmp:
        tmp = Path(tmp)
        f_features = tmp / "features.csv"
        f_analysis = tmp / "analysis.csv"
        f_loocv = tmp / "loocv.csv"
        f_pair = tmp / "pairwise.csv"

        run(FEATURE_SCRIPT, [archive, benchmark, "--output", f_features], folder)
        run(ANALYSIS_SCRIPT, [f_features, "--output", f_analysis], folder)
        run(LOOCV_SCRIPT, [f_features, "--output", f_loocv], folder)
        run(PAIRWISE_SCRIPT, [f_features, "--output", f_pair], folder)

        base = read_csv(f_features)
        analysis = read_csv(f_analysis)
        loocv = read_csv(f_loocv)
        pairwise = read_csv(f_pair)
        if not base:
            raise SystemExit("Estrazione feature vuota: impossibile creare il master.")

        # Unione delle correlazioni per gruppo e feature.
        corr_map = {}
        for r in analysis:
            key = (r.get("ambito", ""), r.get("gruppo", ""), r.get("feature", ""))
            corr_map[key] = r.get("spearman", "")

        # Metriche di validazione per gruppo/modello/alpha.
        cv_map = {}
        for r in loocv:
            key = (r.get("gruppo", ""), r.get("modello", ""), str(r.get("alpha", "")))
            cv_map[key] = r

        pw_map = {}
        for r in pairwise:
            key = (r.get("gruppo", ""), r.get("modello", ""), str(r.get("alpha", "")))
            pw_map[key] = r

        features = ["PESO_RUOTA", "T_base_6", "T_blocchi7_2",
                    "S_base_6", "T_blocchi7_3", "E18_SELF_2"]
        models = ["PESO_SOLO", "TRIADE_TEMPO_SPAZIO", "SEI_FEATURE"]
        alphas = ["1.0", "10.0", "100.0"]

        # Colonne aggiunte al record di ciascuna terna: rho della sua feature
        # nel gruppo e risultati di validazione del gruppo/modello.
        extra = []
        for feat in features:
            extra += [f"RHO_GRUPPO__{feat}"]
        extra += ["RHO_TOTALE_GREZZO__" + x for x in features]
        extra += ["RHO_TOTALE_CENTRATO__" + x for x in features]
        for model in models:
            for alpha in alphas:
                tag = model + "__A" + alpha.replace(".", "_")
                extra += [f"LOOCV_RHO__{tag}", f"LOOCV_MAE_RANK__{tag}",
                          f"PAIR_ACCURACY__{tag}", f"PAIR_RHO_BORDA__{tag}",
                          f"PAIR_MAE_RANK_BORDA__{tag}",
                          f"PAIR_DECIDED__{tag}", f"PAIR_TESTED__{tag}"]

        out = []
        for row in base:
            r = dict(row)
            group = str(row.get("ruota", "")).strip() + " " + str(row.get("data", "")).strip()
            for feat in features:
                r[f"RHO_GRUPPO__{feat}"] = corr_map.get(("GRUPPO", group, feat), "")
                r[f"RHO_TOTALE_GREZZO__{feat}"] = corr_map.get(("TOTALE_GREZZO", "TUTTI", feat), "")
                r[f"RHO_TOTALE_CENTRATO__{feat}"] = corr_map.get(("CENTRATO_PER_GRUPPO", "TUTTI", feat), "")
            for model in models:
                for alpha in alphas:
                    tag = model + "__A" + alpha.replace(".", "_")
                    key = (group, model, alpha)
                    cv = cv_map.get(key, {})
                    pw = pw_map.get(key, {})
                    r[f"LOOCV_RHO__{tag}"] = cv.get("rho", "")
                    r[f"LOOCV_MAE_RANK__{tag}"] = cv.get("mae_rank", "")
                    r[f"PAIR_ACCURACY__{tag}"] = pw.get("accuratezza_pairwise", "")
                    r[f"PAIR_RHO_BORDA__{tag}"] = pw.get("rho_borda_vs_VS", "")
                    r[f"PAIR_MAE_RANK_BORDA__{tag}"] = pw.get("mae_rank_borda", "")
                    r[f"PAIR_DECIDED__{tag}"] = pw.get("coppie_decise", "")
                    r[f"PAIR_TESTED__{tag}"] = pw.get("coppie_testate", "")
            out.append(r)

        fields = list(base[0].keys()) + extra
        output = Path(args.output).expanduser()
        if not output.is_absolute():
            output = Path.cwd() / output
        output.parent.mkdir(parents=True, exist_ok=True)
        with open(output, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, delimiter=";", extrasaction="ignore")
            w.writeheader()
            w.writerows(out)

    report = {
        "motore": "R409_MASTER",
        "righe_terne": len(out),
        "colonne": len(fields),
        "gruppi": len({(r.get("ruota"), r.get("data")) for r in out}),
        "output_unico": str(output),
        "pipeline": [FEATURE_SCRIPT, ANALYSIS_SCRIPT, LOOCV_SCRIPT, PAIRWISE_SCRIPT],
        "intermedi": "temporanei, eliminati al termine",
        "R408_modificato": False,
        "nota": "Il CSV unisce feature, correlazioni, LOOCV e pairwise. Misura capacità di ordinamento sui riferimenti Mattia; non dimostra la formula V.S. originale."
    }
    print("\nR409 MASTER COMPLETATO")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("CSV finale:", output)

if __name__ == "__main__":
    main()
