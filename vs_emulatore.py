"""
TIMELINE R - V.S. EMULATORE
Versione 1.0

Motore autonomo di valutazione statistica.
Non riproduce né utilizza il V.S. originale ASU.

Input:
    CSV generato dal motore Timeline R.

Output:
    Classifica ordinata per V.S. emulato.
"""

import csv
from bisect import bisect_left, bisect_right
from pathlib import Path


VERSIONE = "1.0"

SCALA_VS = 5000

# Pesi progettuali iniziali.
PESI = {
    "SPAZIALE": 0.25,
    "TEMPORALE": 0.25,
    "PESO": 0.15,
    "RANGHI": 0.20,
    "EVENTI": 0.15,
}

COLONNE = {
    "SPAZIALE": [
        "S1", "S2", "S3",
        "S4", "S5", "S6"
    ],
    "TEMPORALE": [
        "T1", "T2", "T3",
        "T4", "T5", "T6"
    ],
    "PESO": [
        "PESO"
    ],
    "RANGHI": [
        "R_S1", "R_S2", "R_S3",
        "R_S4", "R_S5", "R_S6",
        "R_T1", "R_T2", "R_T3",
        "R_T4", "R_T5", "R_T6",
        "R_P"
    ],
    "EVENTI": [
        "E_SUM_18",
        "E_SUM_7"
    ],
}

# True: preferire valori più alti.
# False: preferire valori più bassi.
DIREZIONE = {
    "SPAZIALE": True,
    "TEMPORALE": True,
    "PESO": True,
    "RANGHI": False,
    "EVENTI": True,
}


def numero(valore):
    return float(str(valore).strip().replace(",", "."))


def leggi_csv(percorso):
    with open(
        percorso,
        encoding="utf-8-sig",
        newline=""
    ) as f:
        reader = csv.DictReader(f, delimiter=";")
        return list(reader), list(reader.fieldnames or [])


def percentile(valore, ordinati):
    """
    Percentile empirico con gestione degli ex aequo.

    Se tutti i valori coincidono, restituisce 0.5.
    """

    n = len(ordinati)

    if n <= 1:
        return 0.5

    sinistra = bisect_left(ordinati, valore)
    destra = bisect_right(ordinati, valore)

    rango_medio = (sinistra + destra - 1) / 2

    return rango_medio / (n - 1)


def componenti_disponibili(campi):
    return {
        nome: colonne
        for nome, colonne in COLONNE.items()
        if all(c in campi for c in colonne)
    }


def prepara_distribuzioni(righe, gruppi):
    distribuzioni = {}

    for nome, colonne in gruppi.items():
        distribuzioni[nome] = {}

        for colonna in colonne:
            valori = sorted(
                numero(r[colonna])
                for r in righe
            )

            distribuzioni[nome][colonna] = valori

    return distribuzioni


def calcola_componenti(riga, gruppi, distribuzioni):
    risultato = {}

    for nome, colonne in gruppi.items():
        percentili = []

        for colonna in colonne:
            valore = numero(riga[colonna])

            p = percentile(
                valore,
                distribuzioni[nome][colonna]
            )

            if not DIREZIONE[nome]:
                p = 1 - p

            percentili.append(p)

        risultato[nome] = (
            sum(percentili) / len(percentili)
        )

    return risultato


def calcola_vs(componenti):
    """
    Media ponderata dei componenti disponibili.

    Se una componente non è disponibile,
    il suo peso viene ridistribuito
    proporzionalmente fra le altre.
    """

    peso_totale = sum(
        PESI[nome]
        for nome in componenti
    )

    punteggio = sum(
        componenti[nome] * PESI[nome]
        for nome in componenti
    ) / peso_totale

    return round(punteggio * SCALA_VS)


def fascia(vs):
    """
    Etichette descrittive del punteggio,
    non probabilità di vincita.
    """

    if vs >= 4000:
        return "MOLTO ALTO"
    if vs >= 3000:
        return "ALTO"
    if vs >= 2000:
        return "INTERMEDIO"
    if vs >= 1000:
        return "BASSO"
    return "MOLTO BASSO"


def emula(percorso_input, percorso_output):

    righe, campi = leggi_csv(percorso_input)

    if not righe:
        raise ValueError("CSV vuoto")

    if "terna" not in campi:
        raise ValueError(
            "Colonna 'terna' non presente"
        )

    gruppi = componenti_disponibili(campi)

    obbligatorie = [
        "SPAZIALE",
        "TEMPORALE",
        "PESO",
        "RANGHI"
    ]

    mancanti = [
        g for g in obbligatorie
        if g not in gruppi
    ]

    if mancanti:
        raise ValueError(
            "Componenti mancanti: "
            + ", ".join(mancanti)
        )

    distribuzioni = prepara_distribuzioni(
        righe,
        gruppi
    )

    risultati = []

    for riga in righe:

        componenti = calcola_componenti(
            riga,
            gruppi,
            distribuzioni
        )

        vs = calcola_vs(componenti)

        nuova = dict(riga)

        for nome in COLONNE:
            nuova["EMU_" + nome] = (
                round(componenti[nome] * 100, 2)
                if nome in componenti
                else ""
            )

        nuova["VS_EMULATO"] = vs
        nuova["FASCIA_EMU"] = fascia(vs)
        nuova["VERSIONE_EMU"] = VERSIONE

        risultati.append(nuova)

    risultati.sort(
        key=lambda r: (
            -r["VS_EMULATO"],
            r["terna"]
        )
    )

    # Rango competitivo: 1, 1, 3...
    precedente = None
    posizione = 0

    for indice, riga in enumerate(risultati, 1):

        vs = riga["VS_EMULATO"]

        if vs != precedente:
            posizione = indice

        riga["POS_EMU"] = posizione
        precedente = vs

    colonne_extra = [
        "EMU_SPAZIALE",
        "EMU_TEMPORALE",
        "EMU_PESO",
        "EMU_RANGHI",
        "EMU_EVENTI",
        "VS_EMULATO",
        "POS_EMU",
        "FASCIA_EMU",
        "VERSIONE_EMU"
    ]

    intestazione = list(dict.fromkeys(
        campi + colonne_extra
    ))

    with open(
        percorso_output,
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

    print("=" * 65)
    print("TIMELINE R - V.S. EMULATORE", VERSIONE)
    print("=" * 65)

    print("Input:", percorso_input)
    print("Output:", percorso_output)
    print("Terne elaborate:", len(risultati))

    print("\nCOMPONENTI ATTIVE")

    totale_pesi = sum(PESI[g] for g in gruppi)

    for g in gruppi:
        effettivo = 100 * PESI[g] / totale_pesi
        print(f"  {g:15} {effettivo:6.2f}%")

    print("\nTOP 10 EMULATORE")
    print("-" * 65)

    print(
        f"{'POS':>5} "
        f"{'TERNA':>12} "
        f"{'V.S. EMU':>10} "
        f"{'SP':>7} "
        f"{'TP':>7} "
        f"{'PESO':>7} "
        f"{'RANGHI':>8}"
    )

    for r in risultati[:10]:

        print(
            f"{r['POS_EMU']:>5} "
            f"{r['terna']:>12} "
            f"{r['VS_EMULATO']:>10} "
            f"{r['EMU_SPAZIALE']:>7} "
            f"{r['EMU_TEMPORALE']:>7} "
            f"{r['EMU_PESO']:>7} "
            f"{r['EMU_RANGHI']:>8}"
        )

    print("\nSTATISTICHE")

    valori = [r["VS_EMULATO"] for r in risultati]

    print("Minimo:", min(valori))
    print("Massimo:", max(valori))
    print("Media:", round(sum(valori) / len(valori), 2))

    print("\nFASCE")

    for nome in [
        "MOLTO ALTO",
        "ALTO",
        "INTERMEDIO",
        "BASSO",
        "MOLTO BASSO"
    ]:
        n = sum(
            r["FASCIA_EMU"] == nome
            for r in risultati
        )
        print(f"{nome:15} {n}")

    print("\nCSV originale non modificato.")
    print("V.S. originale non utilizzato.")

    return risultati


if __name__ == "__main__":

    import sys

    if len(sys.argv) != 3:

        print(
            "Uso: py vs_emulatore.py "
            "input.csv output.csv"
        )

    else:

        emula(sys.argv[1], sys.argv[2])