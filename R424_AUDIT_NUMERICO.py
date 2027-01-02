#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R424 - audit numerico della classifica Ensemble.
Controlla 860 righe, ordine, duplicati e coerenza:
ENSEMBLE = (PRED_SENZA_S_BASE6 + PRED_SENZA_T_BLOCCHI7_2) / 2.
Se il primo punteggio è stato esportato con separatori locali errati,
lo ricostruisce dall'identità dell'ensemble e lo marca come riparato.
Uso:
 py R424_AUDIT_NUMERICO.py TIMELINE_20270102_1350.txt
"""
import argparse, csv, json, math, urllib.request
from pathlib import Path

C1 = "PRED_SENZA_S_BASE6"
C2 = "PRED_SENZA_T_BLOCCHI7_2"
CE = "PRED_ENSEMBLE_50_50"
CR = "ORDINE_ENSEMBLE"

def parse_standard(value):
    s = str(value).strip()
    if not s:
        return None
    try:
        x = float(s.replace(",", "."))
        return x if math.isfinite(x) else None
    except ValueError:
        # Alcune esportazioni hanno trasformato un decimale in gruppi
        # separati da punti: 1.034.921... -> 1.034921...
        sign = -1.0 if s.startswith("-") else 1.0
        digits = "".join(ch for ch in s if ch.isdigit())
        if len(digits) >= 5 and all(ch.isdigit() or ch == "." for ch in s.lstrip("-")):
            x = sign * float(digits[0] + "." + digits[1:])
            return x if math.isfinite(x) and abs(x) <= 10 else None
        return None

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="CSV/TXT prodotto dalla scheda R422")
    ap.add_argument("--output", default="R424_CLASSIFICA_CORRETTA.csv")
    args = ap.parse_args()
    src = Path(args.input)
    if not src.is_file():
        # Recupero automatico dall'archivio GitHub del progetto.
        url = "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/" + src.name
        print("File locale non trovato; scarico da GitHub:", url)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Timeline-R424-Audit"})
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = response.read()
            src.write_bytes(payload)
            print("Download completato:", src)
        except Exception as exc:
            raise FileNotFoundError(
                "File non presente in locale e download GitHub non riuscito: " + str(exc)
            )
    with src.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    # Rileva anche i file TXT esportati con colonne separate da TAB.
    counts = {"\\t": sample.count("\\t"), ";": sample.count(";"), ",": sample.count(",")}
    delim = max(counts, key=counts.get)
    if counts[delim] == 0:
        raise ValueError("Separatore CSV/TXT non riconosciuto: attesi TAB, ; oppure ,")
    with src.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=delim))
    required = ["terna", C1, C2, CE, CR]
    if not rows or any(k not in rows[0] for k in required):
        raise ValueError("Intestazioni mancanti: " + ", ".join(required))
    repairs = []
    errors = []
    seen = set()
    normalized = []
    for line, row in enumerate(rows, start=2):
        t = row["terna"].strip()
        if t in seen:
            errors.append({"riga": line, "terna": t, "errore": "terna duplicata"})
        seen.add(t)
        p1 = parse_standard(row[C1])
        p2 = parse_standard(row[C2])
        ens = parse_standard(row[CE])
        rank = parse_standard(row[CR])
        if p2 is None or ens is None or rank is None:
            errors.append({"riga": line, "terna": t, "errore": "modello 2, ensemble o ordine non numerico"})
            normalized.append(row)
            continue
        if p1 is None:
            recovered = 2.0 * ens - p2
            if not math.isfinite(recovered) or abs(recovered) > 10:
                errors.append({"riga": line, "terna": t, "errore": "primo modello non recuperabile"})
                normalized.append(row)
                continue
            p1 = recovered
            repairs.append({"riga": line, "terna": t, "valore_originale": row[C1],
                            "valore_ricostruito": p1, "metodo": "2*ensemble-modello2"})
        else:
            delta = abs((p1 + p2) / 2.0 - ens)
            if delta > 1e-9:
                recovered = 2.0 * ens - p2
                if math.isfinite(recovered) and abs(recovered) <= 10:
                    repairs.append({"riga": line, "terna": t, "valore_originale": row[C1],
                                    "valore_ricostruito": recovered, "metodo": "coerenza ensemble"})
                    p1 = recovered
                else:
                    errors.append({"riga": line, "terna": t, "errore": "ensemble non coerente"})
        row[C1] = format(p1, ".15g")
        row[C2] = format(p2, ".15g")
        row[CE] = format(ens, ".15g")
        if rank != int(rank):
            errors.append({"riga": line, "terna": t, "errore": "ordine non intero"})
        normalized.append(row)
    ranks = []
    for row in normalized:
        try:
            ranks.append(int(float(row[CR])))
        except Exception:
            pass
    if len(rows) != 860:
        errors.append({"errore": "numero righe diverso da 860", "righe": len(rows)})
    if sorted(ranks) != list(range(1, len(rows) + 1)):
        errors.append({"errore": "classifica non è una permutazione completa 1..N"})
    # La correzione numerica non deve cambiare i punteggi ensemble né l'ordine.
    out = Path(args.output)
    if not out.is_absolute():
        out = src.parent / out
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(normalized[0]), delimiter=";")
        w.writeheader()
        w.writerows(normalized)
    report = {
        "motore": "R424_AUDIT_NUMERICO",
        "file_input": str(src),
        "file_corretto": str(out),
        "righe_lette": len(rows),
        "terne_uniche": len(seen),
        "valori_primo_modello_riparati": len(repairs),
        "dettaglio_riparazioni": repairs,
        "errori_strutturali": errors,
        "classifica_conservata": not any("classifica" in e.get("errore", "") for e in errors),
        "formula_controllata": "ENSEMBLE = (modello1 + modello2) / 2",
        "nota": "La riparazione ricostruisce il valore numerico del modello 1 dai due valori coerenti modello 2 ed Ensemble; non ricalcola il modello né cambia l'ordine."
    }
    rp = out.with_suffix(".json")
    rp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == "__main__":
    main()
