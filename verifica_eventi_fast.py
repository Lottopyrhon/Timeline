import csv
import sys
from pathlib import Path

RUOTA = "BA"
DATA = "20261201"
DIMENSIONI = (6, 7)

BASE = Path(__file__).resolve().parent
CARTELLA = BASE / "risultati_emulatore"


def leggi_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        if not reader.fieldnames or "terna" not in reader.fieldnames:
            raise ValueError(f"Colonna terna mancante: {path}")
        righe = {}
        for r in reader:
            t = r["terna"].strip()
            if t in righe:
                raise ValueError(f"Terna duplicata: {t}")
            righe[t] = r
        return reader.fieldnames, righe


def colonne_eventi(campi):
    return [
        c for c in campi
        if c.startswith(("E18_", "E7_"))
    ]


def numero(v):
    s = str(v).strip().replace(",", ".")
    if not s:
        raise ValueError("Valore evento vuoto")
    return float(s)


def verifica(dim):
    prefisso = f"{RUOTA}_{DATA}_DIM{dim:02d}"
    base = CARTELLA / f"{prefisso}_base.csv"
    integrato = CARTELLA / f"{prefisso}_eventi.csv"

    campi_b, rb = leggi_csv(base)
    campi_i, ri = leggi_csv(integrato)

    eb = colonne_eventi(campi_b)
    ei = colonne_eventi(campi_i)

    print("=" * 65)
    print(f"DIMENSIONE {dim:02d}")
    print("=" * 65)
    print(f"Terne base:       {len(rb)}")
    print(f"Terne integrate:  {len(ri)}")
    print(f"Eventi base:      {len(eb)}")
    print(f"Eventi integrati: {len(ei)}")

    if len(eb) != 30 or len(ei) != 30:
        print("ESITO: EVENTI NON COMPLETI")
        return False

    if set(eb) != set(ei):
        print("ESITO: NOMI EVENTI DIFFERENTI")
        print("Solo base:", sorted(set(eb) - set(ei)))
        print("Solo integrato:", sorted(set(ei) - set(eb)))
        return False

    if set(rb) != set(ri):
        print("ESITO: INSIEMI DI TERNE DIFFERENTI")
        return False

    errori = 0
    esempi = []
    verificati = 0

    for t in rb:
        for c in eb:
            try:
                a = numero(rb[t][c])
                b = numero(ri[t][c])
            except ValueError as exc:
                print(f"Valore non valido: {t} {c}: {exc}")
                return False

            verificati += 1
            if a != b:
                errori += 1
                if len(esempi) < 10:
                    esempi.append((t, c, a, b))

    print(f"Misure confrontate: {verificati}")
    print(f"Differenze:         {errori}")

    for t, c, a, b in esempi:
        print(f"  {t} | {c} | base={a} | integrato={b}")

    if len(rb) != 860:
        print("ESITO: POPOLAZIONE DIVERSA DA 860")
        return False

    if errori == 0:
        print("ESITO: EQUIVALENZA EVENTI CONFERMATA")
        return True

    print("ESITO: INTEGRAZIONE DA CONSERVARE")
    return False


def main():
    risultati = []

    for dim in DIMENSIONI:
        try:
            risultati.append(verifica(dim))
        except (OSError, ValueError, csv.Error) as exc:
            print(f"ERRORE DIM{dim:02d}: {exc}")
            risultati.append(False)

    print("=" * 65)

    if all(risultati):
        print("V1.5 FAST: SI PUO ELIMINARE IL RICALCOLO EVENTI")
        print("Conservare il CSV base come sorgente dell'emulatore.")
    else:
        print("V1.5 FAST: NON ELIMINARE ANCORA L'INTEGRAZIONE")

    print("=" * 65)
    return 0 if all(risultati) else 1


if __name__ == "__main__":
    sys.exit(main())