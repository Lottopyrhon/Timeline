import csv
import argparse
from pathlib import Path

from timeline_r import carica, ruota, data_iso
from eventi import misura_eventi_ruota


def leggi_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        return list(reader), list(reader.fieldnames or [])


def parse_terna(valore):
    numeri = tuple(sorted(int(x) for x in valore.split("-")))

    if (
        len(numeri) != 3
        or len(set(numeri)) != 3
        or not all(1 <= n <= 90 for n in numeri)
    ):
        raise ValueError(f"Terna non valida: {valore}")

    return numeri


def integra(archivio, sorgente, destinazione,
            ruota_input, data_input, escludi_data=False):

    if Path(sorgente).resolve() == Path(destinazione).resolve():
        raise ValueError("Il file di output deve essere diverso dal CSV sorgente.")

    print("=" * 70)
    print("TIMELINE R - INTEGRAZIONE EVENTI V1.1")
    print("=" * 70)

    dati, sha = carica(archivio)

    w = ruota(ruota_input)
    d = data_iso(data_input)

    if not any(r[0] == d for r in dati[w]):
        raise ValueError(
            f"Data {data_input} assente o inattiva sulla ruota {w}"
        )

    rows = [
        r for r in dati[w]
        if r[0] < d or (r[0] == d and not escludi_data)
    ]

    if not rows:
        raise ValueError("Nessuna estrazione disponibile.")

    righe, campi = leggi_csv(sorgente)

    if not righe:
        raise ValueError("CSV sorgente vuoto.")

    if "terna" not in campi:
        raise ValueError("Colonna 'terna' non presente.")

    # Calcola i primi eventi per ricavare le 30 colonne.
    prima = misura_eventi_ruota(
        rows, parse_terna(righe[0]["terna"])
    )

    colonne_eventi = list(prima.keys())

    if len(colonne_eventi) != 30:
        raise ValueError(
            f"Attesi 30 eventi, trovati {len(colonne_eventi)}"
        )

    nuovi_campi = campi + [
        c for c in colonne_eventi if c not in campi
    ]

    viste = set()

    for i, r in enumerate(righe, 1):

        t = parse_terna(r["terna"])

        if t in viste:
            raise ValueError(f"Terna duplicata: {t}")

        viste.add(t)

        eventi = misura_eventi_ruota(rows, t)

        if set(eventi) != set(colonne_eventi):
            raise ValueError(f"Eventi incoerenti per {t}")

        r.update(eventi)

        if i % 100 == 0:
            print(f"Elaborate {i}/{len(righe)} terne")

    with open(
        destinazione, "w",
        encoding="utf-8-sig", newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=nuovi_campi,
            delimiter=";"
        )

        writer.writeheader()
        writer.writerows(righe)

    print("-" * 70)
    print("RUOTA:", w)
    print("DATA RICHIESTA:", data_input)
    print("ULTIMA ESTRAZIONE USATA:", rows[-1][0])
    print("ESTRAZIONI DISPONIBILI:", len(rows))
    print("TERNE:", len(righe))
    print("EVENTI PER TERNA:", len(colonne_eventi))
    print("MISURE EVENTO TOTALI:", len(righe)*len(colonne_eventi))
    print("SHA256 ARCHIVIO:", sha)
    print("OUTPUT:", destinazione)
    print("=" * 70)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--archivio", required=True)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--ruota", required=True)
    parser.add_argument("--data", required=True)
    parser.add_argument(
        "--escludi-data", action="store_true"
    )

    args = parser.parse_args()

    try:
        integra(
            args.archivio,
            args.csv,
            args.output,
            args.ruota,
            args.data,
            args.escludi_data
        )

    except (ValueError, OSError) as e:
        print("ERRORE:", e)
        raise SystemExit(1)