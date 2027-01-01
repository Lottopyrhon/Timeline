"""
TIMELINE R - EMULATORE AMBO
Versione 1.0

Estrae dalla classifica generale tutte le terne
contenenti l'ambo richiesto.

Non modifica i CSV precedenti.
"""

import csv
import sys


INPUT = "classifica_emulatore_v1_analizzata.csv"


def leggi_csv(path):
    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as f:

        reader = csv.DictReader(
            f,
            delimiter=";"
        )

        return (
            list(reader),
            list(reader.fieldnames)
        )


def terna_numeri(terna):
    return tuple(
        sorted(
            int(n.strip())
            for n in terna.split("-")
        )
    )


def cerca_ambo(n1, n2, percorso=INPUT):

    if not (1 <= n1 <= 90 and 1 <= n2 <= 90):
        raise ValueError(
            "I numeri devono essere tra 1 e 90"
        )

    if n1 == n2:
        raise ValueError(
            "L'ambo deve contenere due numeri distinti"
        )

    ambo = {n1, n2}

    righe, campi = leggi_csv(percorso)

    risultati = []

    for riga in righe:

        ns = terna_numeri(riga["terna"])

        if len(ns) != 3 or len(set(ns)) != 3:
            continue

        if ambo.issubset(ns):

            terzo = next(
                n for n in ns
                if n not in ambo
            )

            nuova = dict(riga)
            nuova["TERZO_EMU"] = terzo

            risultati.append(nuova)

    risultati.sort(
        key=lambda r: (
            -int(r["VS_EMULATO"]),
            int(r["TERZO_EMU"])
        )
    )

    precedente = None
    posizione = 0

    for i, r in enumerate(risultati, 1):

        vs = int(r["VS_EMULATO"])

        if vs != precedente:
            posizione = i

        r["POS_AMBO"] = posizione
        precedente = vs

    output = (
        f"ambo_{min(n1,n2):02d}_"
        f"{max(n1,n2):02d}_emulatore.csv"
    )

    colonne_extra = [
        "TERZO_EMU",
        "POS_AMBO"
    ]

    intestazione = list(dict.fromkeys(
        campi + colonne_extra
    ))

    with open(
        output,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=intestazione,
            delimiter=";"
        )

        writer.writeheader()
        writer.writerows(risultati)

    print("=" * 70)
    print("TIMELINE R - EMULATORE AMBO")
    print("=" * 70)

    print(f"AMBO: {min(n1,n2):02d}-{max(n1,n2):02d}")
    print("COMPLETAMENTI DISPONIBILI:", len(risultati))
    print("COMPLETAMENTI TEORICI:", 88)

    print(
        f"COPERTURA: "
        f"{100 * len(risultati) / 88:.2f}%"
    )

    print("-" * 70)

    print(
        f"{'POS':>4} "
        f"{'TERZO':>6} "
        f"{'TERNA':>12} "
        f"{'VS_EMU':>8} "
        f"{'SP':>7} "
        f"{'TP':>7} "
        f"{'PESO':>7} "
        f"{'RANGHI':>8}"
    )

    for r in risultati[:20]:

        print(
            f"{r['POS_AMBO']:>4} "
            f"{r['TERZO_EMU']:>6} "
            f"{r['terna']:>12} "
            f"{r['VS_EMULATO']:>8} "
            f"{r['EMU_SPAZIALE']:>7} "
            f"{r['EMU_TEMPORALE']:>7} "
            f"{r['EMU_PESO']:>7} "
            f"{r['EMU_RANGHI']:>8}"
        )

    if risultati:

        print("\nMIGLIOR COMPLETAMENTO DISPONIBILE")

        migliore = risultati[0]

        print("TERNA:", migliore["terna"])
        print("TERZO:", migliore["TERZO_EMU"])
        print("V.S. EMULATO:", migliore["VS_EMULATO"])

    else:

        print("\nNessun completamento nel CSV.")

    print("\nOUTPUT:", output)

    return risultati


if __name__ == "__main__":

    if len(sys.argv) not in (3, 4):

        print(
            "Uso: py emulatore_ambo.py "
            "NUMERO1 NUMERO2 [input.csv]"
        )

        sys.exit(1)

    try:

        percorso = (
            sys.argv[3]
            if len(sys.argv) == 4
            else INPUT
        )

        cerca_ambo(
            int(sys.argv[1]),
            int(sys.argv[2]),
            percorso
        )

    except ValueError as e:

        print("ERRORE:", e)
        sys.exit(1)