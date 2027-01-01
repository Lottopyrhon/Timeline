import csv
import argparse
from bisect import bisect_left, bisect_right
from pathlib import Path
from statistics import mean

VERSIONE = "1.2"

PESI = {
    "SPAZIALE": 0.25,
    "TEMPORALE": 0.25,
    "PESO": 0.15,
    "RANGHI": 0.20,
    "EVENTI": 0.15,
}

SP = [f"S{i}" for i in range(1, 7)]
TP = [f"T{i}" for i in range(1, 7)]

RANGHI = (
    [f"R_S{i}" for i in range(1, 7)]
    + [f"R_T{i}" for i in range(1, 7)]
    + ["R_P"]
)

EVENTI_IND18 = [
    f"E18_N{n}_{j}"
    for n in range(1, 4)
    for j in range(1, 4)
]

EVENTI_IND7 = [
    f"E7_N{n}_{j}"
    for n in range(1, 4)
    for j in range(1, 4)
]

EVENTI_ANY = [
    f"E{d}_ANY_{j}"
    for d in (18, 7)
    for j in range(1, 4)
]

EVENTI_SELF = [
    f"E{d}_SELF_{j}"
    for d in (18, 7)
    for j in range(1, 4)
]


def numero(v):
    if v is None or str(v).strip() == "":
        return None

    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return None


def percentile(v, ordinati):
    if len(ordinati) <= 1:
        return 0.5

    sinistra = bisect_left(ordinati, v)
    destra = bisect_right(ordinati, v)

    rango_medio = (sinistra + destra - 1) / 2

    return rango_medio / (len(ordinati) - 1)


def normalizza_colonne(righe, colonne, inverti=False):
    risultato = {}

    for c in colonne:
        valori = [numero(r.get(c)) for r in righe]
        ordinati = sorted(v for v in valori if v is not None)

        percentili = []

        for v in valori:
            if v is None:
                percentili.append(None)
            else:
                p = percentile(v, ordinati)
                percentili.append(1 - p if inverti else p)

        risultato[c] = percentili

    return risultato


def media_disponibile(valori):
    validi = [v for v in valori if v is not None]
    return mean(validi) if validi else None


def calcola(ingresso, uscita):
    if Path(ingresso).resolve() == Path(uscita).resolve():
        raise ValueError("Ingresso e uscita devono essere diversi.")

    with open(ingresso, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        campi = list(reader.fieldnames or [])
        righe = list(reader)

    if not righe:
        raise ValueError("CSV vuoto.")

    if "terna" not in campi:
        raise ValueError("Colonna terna assente.")

    tutte_colonne = (
        SP + TP + ["PESO"] + RANGHI
        + EVENTI_IND18 + EVENTI_IND7
        + EVENTI_ANY + EVENTI_SELF
    )

    mancanti = [c for c in tutte_colonne if c not in campi]

    if mancanti:
        raise ValueError(
            "Colonne mancanti: " + ", ".join(mancanti)
        )

    terne = [r["terna"] for r in righe]

    if len(set(terne)) != len(terne):
        raise ValueError("Terne duplicate nel CSV.")

    print("=" * 70)
    print("TIMELINE R - V.S. EMULATO V1.2")
    print("=" * 70)
    print("TERNE:", len(righe))
    print("NORMALIZZAZIONE IN CORSO...")

    sp = normalizza_colonne(righe, SP)
    tp = normalizza_colonne(righe, TP)
    pe = normalizza_colonne(righe, ["PESO"])

    # Ipotesi V1.0: rango numerico basso preferito.
    ra = normalizza_colonne(righe, RANGHI, inverti=True)

    # Ipotesi sperimentale: eventi numericamente alti preferiti.
    ind18 = normalizza_colonne(righe, EVENTI_IND18)
    ind7 = normalizza_colonne(righe, EVENTI_IND7)
    any_ = normalizza_colonne(righe, EVENTI_ANY)
    self_ = normalizza_colonne(righe, EVENTI_SELF)

    def media_riga(mappa, colonne, i):
        return media_disponibile(
            [mappa[c][i] for c in colonne]
        )

    for i, r in enumerate(righe):

        s = media_riga(sp, SP, i)
        t = media_riga(tp, TP, i)
        p = pe["PESO"][i]
        rank = media_riga(ra, RANGHI, i)

        e18 = media_riga(ind18, EVENTI_IND18, i)
        e7 = media_riga(ind7, EVENTI_IND7, i)
        ea = media_riga(any_, EVENTI_ANY, i)
        es = media_riga(self_, EVENTI_SELF, i)

        eventi = media_disponibile([e18, e7, ea, es])

        componenti = {
            "SPAZIALE": s,
            "TEMPORALE": t,
            "PESO": p,
            "RANGHI": rank,
            "EVENTI": eventi,
        }

        attivi = {
            k: v for k, v in componenti.items()
            if v is not None
        }

        if not attivi:
            raise ValueError(f"Nessun indicatore per {r['terna']}")

        somma_pesi = sum(PESI[k] for k in attivi)

        totale = sum(
            PESI[k] * v for k, v in attivi.items()
        ) / somma_pesi

        def scala(v):
            return "" if v is None else round(v * 100, 2)

        r["EMU_SPAZIALE"] = scala(s)
        r["EMU_TEMPORALE"] = scala(t)
        r["EMU_PESO"] = scala(p)
        r["EMU_RANGHI"] = scala(rank)

        r["EMU_EVENTI_IND18"] = scala(e18)
        r["EMU_EVENTI_IND7"] = scala(e7)
        r["EMU_EVENTI_ANY"] = scala(ea)
        r["EMU_EVENTI_SELF"] = scala(es)
        r["EMU_EVENTI"] = scala(eventi)

        r["VS_EMULATO"] = round(totale * 5000)
        r["VERSIONE_EMU"] = VERSIONE

    righe.sort(
        key=lambda r: (
            -int(r["VS_EMULATO"]),
            r["terna"]
        )
    )

    precedente = None
    posizione = 0

    for i, r in enumerate(righe, 1):

        punteggio = r["VS_EMULATO"]

        if punteggio != precedente:
            posizione = i

        r["POS_EMU"] = posizione
        precedente = punteggio

    nuove = [
        "EMU_SPAZIALE",
        "EMU_TEMPORALE",
        "EMU_PESO",
        "EMU_RANGHI",
        "EMU_EVENTI_IND18",
        "EMU_EVENTI_IND7",
        "EMU_EVENTI_ANY",
        "EMU_EVENTI_SELF",
        "EMU_EVENTI",
        "VS_EMULATO",
        "POS_EMU",
        "VERSIONE_EMU",
    ]

    campi_finali = campi + [
        c for c in nuove if c not in campi
    ]

    with open(
        uscita, "w", encoding="utf-8-sig", newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=campi_finali,
            delimiter=";"
        )

        writer.writeheader()
        writer.writerows(righe)

    print("-" * 70)
    print(
        f"{'POS':>4} {'TERNA':>12} {'VS':>6}"
        f" {'SP':>6} {'TP':>6} {'PESO':>6}"
        f" {'RANGHI':>7} {'EVENTI':>7}"
    )

    for r in righe[:20]:
        print(
            f"{r['POS_EMU']:>4} "
            f"{r['terna']:>12} "
            f"{r['VS_EMULATO']:>6} "
            f"{r['EMU_SPAZIALE']:>6} "
            f"{r['EMU_TEMPORALE']:>6} "
            f"{r['EMU_PESO']:>6} "
            f"{r['EMU_RANGHI']:>7} "
            f"{r['EMU_EVENTI']:>7}"
        )

    vs = [r["VS_EMULATO"] for r in righe]

    print("-" * 70)
    print("MINIMO:", min(vs))
    print("MASSIMO:", max(vs))
    print("MEDIA:", round(mean(vs), 2))
    print("OUTPUT:", uscita)
    print("=" * 70)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ingresso")
    parser.add_argument("uscita")
    args = parser.parse_args()

    try:
        calcola(args.ingresso, args.uscita)
    except (ValueError, OSError) as e:
        print("ERRORE:", e)
        raise SystemExit(1)