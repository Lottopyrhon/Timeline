from timeline_r import carica, data_iso

ARCHIVIO = "Estrazionales lotto.txt"
DATA_RIF = data_iso("18/06/2026")
DATA_SALTATA = data_iso("21/03/2025")
SOGLIE = (13, 25, 91)
FINESTRA = 18

RIFERIMENTI = {
    11: [4, 12, 60],
    63: [4, 9, 49],
    64: [7, 12, 50],
}


def calcola(rows, numero, salta=None):
    rev = list(reversed(rows))

    # Tutte le occorrenze reali, utilizzate
    # per verificare i ritorni.
    pos = [
        i for i, (_, nums) in enumerate(rev)
        if numero in nums
    ]

    # Occorrenze storiche da valutare.
    valutate = [
        p for p in pos
        if p > 0 and rev[p][0] != salta
    ]

    esiti = []

    for p in valutate:
        ritorni = [
            q for q in pos
            if p - FINESTRA <= q < p
        ]

        esiti.append(bool(ritorni))

    return [
        sum(esiti[:k])
        for k in SOGLIE
    ]


def main():
    dati, _ = carica(ARCHIVIO)

    rows = [
        x for x in dati["RO"]
        if x[0] <= DATA_RIF
    ]

    print("TEST A3 LOGICA - ROMA 18/06/2026")
    print("Archivio originale invariato")
    print()

    totale = 0

    for n, atteso in RIFERIMENTI.items():
        normale = calcola(rows, n)

        a3 = calcola(
            rows,
            n,
            DATA_SALTATA if n == 11 else None
        )

        coincidenze = sum(
            a == b for a, b in zip(a3, atteso)
        )

        totale += coincidenze

        print("NUMERO:", n)
        print("ORIGINALE:", normale)
        print("A3 LOGICA:", a3)
        print("ASU:", atteso)
        print("COINCIDENZE:", coincidenze, "/3")
        print()

    print("RISULTATO COMPLESSIVO:", totale, "/9")

    if totale == 9:
        print("COMPATIBILITA A3: PERFETTA SUI 9 VALORI")
        print("FORMULA VS: NON ANCORA DIMOSTRATA")


if __name__ == "__main__":
    main()