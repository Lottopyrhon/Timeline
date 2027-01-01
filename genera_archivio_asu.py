from pathlib import Path
from timeline_r import carica
from datetime import datetime
import hashlib

# ==========================================
# RICOSTRUZIONE ARCHIVIO ASU - VERSIONE 1.0
# ==========================================

ARCHIVIO_ORIGINALE = Path("Estrazionales lotto.txt")
ARCHIVIO_ASU = Path("archivio_asu_2500.txt")
RAPPORTO = Path("rapporto_archivio_asu.txt")

NUMERO_ESTRAZIONI = 2500

# Ipotesi da verificare.
# Formato: ("RUOTA", "AAAA-MM-GG")
# Non modifica l'archivio originale.
ESCLUSIONI = {
    # ("RO", "2025-03-21"),
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if not ARCHIVIO_ORIGINALE.exists():
        raise FileNotFoundError(ARCHIVIO_ORIGINALE)

    dati, _ = carica(str(ARCHIVIO_ORIGINALE))

    insufficienti = {
        ruota: len(rows)
        for ruota, rows in dati.items()
        if len(rows) < NUMERO_ESTRAZIONI
    }

    if insufficienti:
        raise ValueError(f"Storico insufficiente: {insufficienti}")

    selezione = {}
    modifiche = []

    for ruota, rows in dati.items():
        filtrate = []

        for data, numeri in rows:
            chiave = (ruota, data.isoformat())

            if chiave in ESCLUSIONI:
                modifiche.append(chiave)
                continue

            filtrate.append((data, numeri))

        if len(filtrate) < NUMERO_ESTRAZIONI:
            raise ValueError(
                f"{ruota}: estrazioni insufficienti dopo le esclusioni"
            )

        selezione[ruota] = filtrate[-NUMERO_ESTRAZIONI:]

    date_comuni = sorted({
        data
        for rows in selezione.values()
        for data, _ in rows
    })

    # Formato: data, ruota, cinque numeri.
    righe = []

    for data in date_comuni:
        for ruota, rows in selezione.items():
            estrazione = next(
                ((dt, nums) for dt, nums in rows if dt == data),
                None
            )

            if estrazione is None:
                continue

            dt, nums = estrazione
            valori = "\t".join(str(n) for n in nums)
            righe.append(f"{dt.strftime('%Y/%m/%d')}\t{ruota}\t{valori}")

    ARCHIVIO_ASU.write_text(
        "\n".join(righe) + "\n",
        encoding="utf-8"
    )

    rapporto = [
        "RICOSTRUZIONE ARCHIVIO ASU - 1.0",
        f"Generato: {datetime.now().isoformat(timespec='seconds')}",
        f"Originale: {ARCHIVIO_ORIGINALE.name}",
        f"SHA256 originale: {sha256(ARCHIVIO_ORIGINALE)}",
        f"Archivio generato: {ARCHIVIO_ASU.name}",
        f"SHA256 generato: {sha256(ARCHIVIO_ASU)}",
        f"Righe: {len(righe)}",
        "",
        "ESTRAZIONI PER RUOTA:",
    ]

    for ruota, rows in selezione.items():
        rapporto.append(
            f"{ruota}: {len(rows)} | "
            f"{rows[0][0]} - {rows[-1][0]}"
        )

    rapporto.extend([
        "",
        "ESCLUSIONI SPERIMENTALI:",
    ])

    rapporto.extend(
        f"{ruota} | {data}" for ruota, data in modifiche
    )

    if not modifiche:
        rapporto.append("Nessuna")

    RAPPORTO.write_text(
        "\n".join(rapporto) + "\n",
        encoding="utf-8"
    )

    print("ARCHIVIO CREATO:", ARCHIVIO_ASU.resolve())
    print("RAPPORTO CREATO:", RAPPORTO.resolve())
    print("RIGHE:", len(righe))
    print("ORIGINALE NON MODIFICATO")


if __name__ == "__main__":
    main()