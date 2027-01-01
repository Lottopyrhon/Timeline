
import argparse
import subprocess
import sys
import csv
import time

from pathlib import Path
from datetime import datetime


VERSIONE = "1.5 FAST"

RUOTE = [
    "BA", "CA", "FI", "GE", "MI",
    "NA", "PA", "RO", "TO", "VE", "NZ"
]

BASE = Path(__file__).resolve().parent


def seleziona_ruote(valori):

    valori = [v.upper() for v in valori]

    if "TUTTE" in valori or "ALL" in valori:
        return RUOTE.copy()

    if not valori:
        raise ValueError("Specificare almeno una ruota")

    for v in valori:
        if v not in RUOTE:
            raise ValueError(f"Ruota non valida: {v}")

    return list(dict.fromkeys(valori))


def esegui(script, argomenti):
    if script == "timeline_r.py":
        import timeline_r
        timeline_r.main([str(x) for x in argomenti])
        return

    if script == "vs_emulatore_v12.py":
        import vs_emulatore_v12
        vs_emulatore_v12.calcola(*argomenti)
        return
    comando = [
        sys.executable,
        str(BASE / script)
    ] + [str(x) for x in argomenti]

    subprocess.run(
        comando,
        cwd=BASE,
        check=True
    )


def leggi_classifica(path):

    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as f:

        return list(
            csv.DictReader(f, delimiter=";")
        )


def migliore(path):

    righe = leggi_classifica(path)

    if not righe:
        raise ValueError(f"Classifica vuota: {path}")

    return max(
        righe,
        key=lambda r: float(
            r["VS_EMULATO"].replace(",", ".")
        )
    )


def verifica_csv_base(path, popolazione):

    righe = leggi_classifica(path)

    if not righe:
        raise ValueError("CSV base vuoto")

    if popolazione == "860" and len(righe) != 860:
        raise ValueError(
            f"Attese 860 terne, trovate {len(righe)}"
        )

    colonne = list(righe[0].keys())

    eventi = [
        k for k in colonne
        if k.startswith("E18_") or k.startswith("E7_")
    ]

    if len(eventi) != 30:
        raise ValueError(
            "FAST interrotto: attese 30 colonne evento, "
            f"trovate {len(eventi)}"
        )

    vuoti = sum(
        1
        for r in righe
        for k in eventi
        if r.get(k) is None or str(r[k]).strip() == ""
    )

    if vuoti:
        raise ValueError(
            f"FAST interrotto: {vuoti} valori evento vuoti"
        )

    return righe, eventi


def elabora_ruota(
    archivio,
    cartella,
    w,
    data,
    dim,
    popolazione,
    escludi_data
):

    inizio = time.perf_counter()

    data_file = datetime.strptime(
        data, "%d/%m/%Y"
    ).strftime("%Y%m%d")

    prefisso = f"{w}_{data_file}_DIM{dim:02d}"

    originale = cartella / f"{prefisso}_base.csv"

    classifica = cartella / f"{prefisso}_classifica.csv"

    print("\n" + "=" * 70, flush=True)
    print(f"ELABORAZIONE RUOTA {w}", flush=True)
    print(f"DATA: {data}", flush=True)
    print(f"DIMENSIONE: {dim}", flush=True)
    print(f"POPOLAZIONE: {popolazione}", flush=True)
    print("MODALITA: FAST V1.5", flush=True)
    print("=" * 70, flush=True)

    # FASE 1 - Timeline R: comprende già i 30 eventi

    print("\n[1/2] Calcolo Timeline R + eventi", flush=True)

    args = [
        "--archivio", archivio,
        "--ruota", w,
        "--data", data,
        "--dim", dim,
        "--popolazione", popolazione,
        "--output", originale
    ]

    if escludi_data:
        args.append("--escludi-data")

    esegui("timeline_r.py", args)

    tempo_timeline = time.perf_counter() - inizio

    if not originale.exists():
        raise ValueError(
            f"CSV base non generato: {originale}"
        )

    # Controllo delle 30 misure evento

    righe_base, colonne_eventi = verifica_csv_base(
        originale,
        popolazione
    )

    print("\n" + "-" * 70, flush=True)
    print("CONTROLLO FAST SUPERATO", flush=True)
    print("Terne:", len(righe_base), flush=True)
    print("Eventi per terna:", len(colonne_eventi), flush=True)
    print(
        "Valori evento:",
        len(righe_base) * len(colonne_eventi),
        flush=True
    )
    print("Valori evento vuoti: 0", flush=True)
    print("Ricalcolo eventi: NON NECESSARIO", flush=True)
    print("-" * 70, flush=True)

    # FASE 2 - Classificatore direttamente sul CSV base

    print("\n[2/2] Calcolo V.S. emulato FAST", flush=True)

    esegui(
        "vs_emulatore_v12.py",
        [originale, classifica]
    )

    if not classifica.exists():
        raise ValueError(
            f"Classifica non generata: {classifica}"
        )

    righe_classifica = leggi_classifica(classifica)

    if len(righe_classifica) != len(righe_base):
        raise ValueError(
            "Numero terne classificate non coerente: "
            f"base={len(righe_base)}, "
            f"classifica={len(righe_classifica)}"
        )

    best = migliore(classifica)

    tempo_totale = time.perf_counter() - inizio
    tempo_emulatore = tempo_totale - tempo_timeline

    print("\n" + "-" * 70, flush=True)
    print("RISULTATO FAST", flush=True)
    print("RUOTA:", w, flush=True)
    print("DIMENSIONE:", dim, flush=True)
    print("MIGLIORE TERNA:", best["terna"], flush=True)
    print("V.S. EMULATO:", best["VS_EMULATO"], flush=True)
    print(
        f"TEMPO TIMELINE: {tempo_timeline:.2f} secondi",
        flush=True
    )
    print(
        f"TEMPO EMULATORE + CONTROLLI: {tempo_emulatore:.2f} secondi",
        flush=True
    )
    print(
        f"TEMPO TOTALE: {tempo_totale:.2f} secondi",
        flush=True
    )
    print("CSV BASE:", originale, flush=True)
    print("CLASSIFICA:", classifica, flush=True)
    print("-" * 70, flush=True)

    return {
        "RUOTA": w,
        "DATA": data,
        "DIM": dim,
        "POPOLAZIONE": popolazione,
        "TERNE": len(righe_classifica),
        "MIGLIORE_TERNA": best["terna"],
        "VS_EMULATO": best["VS_EMULATO"],
        "SPAZIALE": best.get("EMU_SPAZIALE", ""),
        "TEMPORALE": best.get("EMU_TEMPORALE", ""),
        "PESO": best.get("EMU_PESO", ""),
        "RANGHI": best.get("EMU_RANGHI", ""),
        "EVENTI": best.get("EMU_EVENTI", ""),
        "TEMPO_TOTALE_SEC": round(tempo_totale, 2),
        "CLASSIFICA": str(classifica)
    }


def salva_riepilogo(path, risultati):

    if not risultati:
        return

    with open(
        path,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(risultati[0].keys()),
            delimiter=";"
        )

        writer.writeheader()
        writer.writerows(risultati)


def main():

    parser = argparse.ArgumentParser(
        description="Timeline R - Emulatore V1.5 FAST"
    )

    parser.add_argument(
        "--archivio",
        default="Estrazionales lotto.txt"
    )

    parser.add_argument(
        "--ruote",
        nargs="+",
        required=True
    )

    parser.add_argument(
        "--data",
        required=True,
        help="Formato GG/MM/AAAA"
    )

    parser.add_argument(
        "--dim",
        choices=["6", "7", "entrambe"],
        default="entrambe",
        help="6, 7 oppure entrambe"
    )

    parser.add_argument(
        "--popolazione",
        choices=["860", "completa"],
        default="860"
    )

    parser.add_argument(
        "--escludi-data",
        action="store_true"
    )

    parser.add_argument(
        "--output",
        default="risultati_emulatore_fast"
    )

    args = parser.parse_args()

    try:

        ruote = seleziona_ruote(args.ruote)

        dimensioni = (
            [6, 7]
            if args.dim == "entrambe"
            else [int(args.dim)]
        )

        datetime.strptime(args.data, "%d/%m/%Y")

        archivio = Path(args.archivio)

        if not archivio.is_absolute():
            archivio = BASE / archivio

        if not archivio.exists():
            raise FileNotFoundError(archivio)

        cartella = Path(args.output)

        if not cartella.is_absolute():
            cartella = BASE / cartella

        cartella.mkdir(parents=True, exist_ok=True)

    except (ValueError, OSError) as e:

        raise SystemExit(f"ERRORE CONFIGURAZIONE: {e}")

    modalita = (
        "ESCLUSA"
        if args.escludi_data
        else "INCLUSA"
    )

    data_file = datetime.strptime(
        args.data, "%d/%m/%Y"
    ).strftime("%Y%m%d")

    print("=" * 70, flush=True)
    print("TIMELINE R - EMULATORE MULTIDIMENSIONE", flush=True)
    print("VERSIONE:", VERSIONE, flush=True)
    print("=" * 70, flush=True)

    print("RUOTE:", ", ".join(ruote), flush=True)
    print("DATA:", args.data, flush=True)
    print("DIMENSIONI:", dimensioni, flush=True)
    print("POPOLAZIONE:", args.popolazione, flush=True)
    print("INCLUDE DATA:", not args.escludi_data, flush=True)
    print("MODALITA: FAST", flush=True)

    print(
        "ELABORAZIONI PREVISTE:",
        len(ruote) * len(dimensioni),
        flush=True
    )

    risultati = []
    errori = []

    inizio_generale = time.perf_counter()

    for w in ruote:

        for dim in dimensioni:

            try:

                risultato = elabora_ruota(
                    archivio,
                    cartella,
                    w,
                    args.data,
                    dim,
                    args.popolazione,
                    args.escludi_data
                )

                risultati.append(risultato)

            except (
                subprocess.CalledProcessError,
                ValueError,
                OSError,
                KeyError
            ) as e:

                print(
                    f"\nERRORE {w} DIM{dim:02d}: {e}",
                    flush=True
                )

                errori.append((w, dim, str(e)))

    if risultati and not errori:
        print('\n[STUDIO] Analisi descrittiva delle classifiche', flush=True)
        try:
            esegui('studio_timeline.py', [cartella])
        except (subprocess.CalledProcessError, OSError) as e:
            print(f'AVVISO: studio non completato: {e}', flush=True)

    tempo_generale = time.perf_counter() - inizio_generale

    if not risultati:

        raise SystemExit(
            "Nessuna elaborazione completata."
        )

    # Riepiloghi separati per dimensione

    for dim in dimensioni:

        gruppo = [
            r for r in risultati
            if r["DIM"] == dim
        ]

        if not gruppo:
            continue

        gruppo.sort(
            key=lambda r: float(
                r["VS_EMULATO"].replace(",", ".")
            ),
            reverse=True
        )

        path_dim = cartella / (
            f"RIEPILOGO_{data_file}_DIM{dim:02d}_"
            f"{args.popolazione}_{modalita}.csv"
        )

        salva_riepilogo(path_dim, gruppo)

    # Riepilogo multidimensionale

    risultati.sort(
        key=lambda r: (r["RUOTA"], r["DIM"])
    )

    riepilogo = cartella / (
        f"CONFRONTO_DIM_{data_file}_"
        f"{args.popolazione}_{modalita}.csv"
    )

    salva_riepilogo(riepilogo, risultati)

    print("\n" + "=" * 70, flush=True)
    print("CONFRONTO DIM06 / DIM07", flush=True)
    print("=" * 70, flush=True)

    print(
        f"{'RUOTA':>6} "
        f"{'DIM':>5} "
        f"{'MIGLIORE TERNA':>16} "
        f"{'VS':>8} "
        f"{'EVENTI':>8}"
    )

    for r in risultati:

        print(
            f"{r['RUOTA']:>6} "
            f"{r['DIM']:>5} "
            f"{r['MIGLIORE_TERNA']:>16} "
            f"{r['VS_EMULATO']:>8} "
            f"{r['EVENTI']:>8}"
        )

    # Confronto delle migliori terne per ruota

    if dimensioni == [6, 7]:

        print("\n" + "-" * 70)
        print("MIGLIORI TERNE PER DIMENSIONE")
        print("-" * 70)

        print(
            f"{'RUOTA':>6} "
            f"{'DIM06':>12} "
            f"{'VS06':>7} "
            f"{'DIM07':>12} "
            f"{'VS07':>7} "
            f"{'DIFF':>7}"
        )

        for w in ruote:

            r6 = next(
                (
                    r for r in risultati
                    if r["RUOTA"] == w and r["DIM"] == 6
                ),
                None
            )

            r7 = next(
                (
                    r for r in risultati
                    if r["RUOTA"] == w and r["DIM"] == 7
                ),
                None
            )

            if r6 and r7:

                v6 = float(
                    r6["VS_EMULATO"].replace(",", ".")
                )

                v7 = float(
                    r7["VS_EMULATO"].replace(",", ".")
                )

                print(
                    f"{w:>6} "
                    f"{r6['MIGLIORE_TERNA']:>12} "
                    f"{v6:>7.0f} "
                    f"{r7['MIGLIORE_TERNA']:>12} "
                    f"{v7:>7.0f} "
                    f"{v7-v6:>+7.0f}"
                )

    print("\n" + "-" * 70, flush=True)

    print(
        "ELABORAZIONI COMPLETATE:",
        len(risultati)
    )

    print(
        "ELABORAZIONI FALLITE:",
        len(errori)
    )

    print(
        "RIGHE CLASSIFICA TOTALI:",
        sum(r["TERNE"] for r in risultati)
    )

    print(
        "VALORI EVENTO TOTALI:",
        sum(r["TERNE"] for r in risultati) * 30
    )

    print(
        f"TEMPO GENERALE: {tempo_generale:.2f} secondi"
    )

    print("RIEPILOGO:", riepilogo)

    if errori:

        print("\nERRORI:")

        for w, dim, errore in errori:

            print(
                f"{w} DIM{dim:02d}: {errore}"
            )

    print("=" * 70, flush=True)


if __name__ == "__main__":
    main()
