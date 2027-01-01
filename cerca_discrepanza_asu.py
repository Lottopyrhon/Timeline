from pathlib import Path
from timeline_r import carica, data_iso
from eventi import eventi_individuali

ARCHIVIO = "archivio_asu_variante_A2.txt"
RAPPORTO = Path("ricerca_discrepanza_asu.txt")

DATA_RIF = data_iso("18/06/2026")

RIFERIMENTI = {
    11: [4, 12, 60],
    63: [4, 9, 49],
    64: [7, 12, 50],
}


def confronta(rows):
    risultati = {
        n: eventi_individuali(rows, n, 18)
        for n in RIFERIMENTI
    }

    coincidenze = sum(
        a == b
        for n in RIFERIMENTI
        for a, b in zip(risultati[n], RIFERIMENTI[n])
    )

    errore = sum(
        abs(a - b)
        for n in RIFERIMENTI
        for a, b in zip(risultati[n], RIFERIMENTI[n])
    )

    return coincidenze, errore, risultati


def main():
    dati, _ = carica(ARCHIVIO)
    rows = [
        x for x in dati["RO"]
        if x[0] <= DATA_RIF
    ]

    base_score, base_err, base = confronta(rows)

    rev = list(reversed(rows))
    occ = [
        i for i, (_, nums) in enumerate(rev)
        if i > 0 and 11 in nums
    ]

    # Limite: includiamo le 14 occorrenze storiche
    # per coprire il confine delle prime 13.
    limite = rev[occ[13]][0]

    candidate = [
        x for x in rows
        if limite <= x[0] <= DATA_RIF
    ]

    report = [
        "RICERCA SECONDA DISCREPANZA ASU",
        f"Archivio: {ARCHIVIO}",
        f"Riferimento: {DATA_RIF}",
        f"Periodo testato: {limite} - {DATA_RIF}",
        f"Date candidate: {len(candidate)}",
        f"BASE: {base}",
        f"Coincidenze BASE: {base_score}/9",
        f"Errore BASE: {base_err}",
        "",
    ]

    perfette = []
    migliori = []

    for i, (data, nums) in enumerate(candidate, 1):
        prova = [
            x for x in rows
            if x[0] != data
        ]

        score, err, risultati = confronta(prova)

        record = (data, nums, score, err, risultati)

        if score == 9:
            perfette.append(record)

        if score > base_score or err < base_err:
            migliori.append(record)

        if i % 50 == 0:
            print(f"Testate {i}/{len(candidate)} date")

    print("\nCANDIDATE PERFETTE 9/9:")
    report.append("CANDIDATE PERFETTE 9/9:")

    for data, nums, score, err, risultati in perfette:
        linea = f"{data} | {nums} | {score}/9 | {risultati}"
        print(linea)
        report.append(linea)

    if not perfette:
        print("Nessuna esclusione singola raggiunge 9/9.")
        report.append("Nessuna esclusione singola raggiunge 9/9.")

    report.extend([
        "",
        f"Totale perfette: {len(perfette)}",
        f"Totale migliorative: {len(migliori)}",
        "",
        "NOTA: esclusioni sperimentali, non correzioni storiche dimostrate.",
    ])

    RAPPORTO.write_text(
        "\n".join(report) + "\n",
        encoding="utf-8"
    )

    print("\nRAPPORTO CREATO:", RAPPORTO.resolve())
    print("ARCHIVIO A2 NON MODIFICATO")


if __name__ == "__main__":
    main()