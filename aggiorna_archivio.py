"""Aggiornamento online di 'Estrazionales lotto.txt' con verifica incrociata.

Solo libreria standard. Si usa dalla GUI oppure: python aggiorna_archivio.py
"""
import html, os, re, shutil, sys
from datetime import date, datetime
from pathlib import Path
from urllib.request import Request, urlopen

RUOTE = ("BARI", "CAGLIARI", "FIRENZE", "GENOVA", "MILANO", "NAPOLI", "PALERMO",
         "ROMA", "TORINO", "VENEZIA", "NAZIONALE")
MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre")
_MESI = "|".join(f"{m}|{m[:3]}" for m in MESI)
TOKEN = re.compile(
    rf"(?P<num_data>\b\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{4}}\b)"
    rf"|(?P<txt_data>\b\d{{1,2}}\s+(?:{_MESI})\b\.?\s+\d{{4}}\b)"
    rf"|(?P<ruota>\b(?:{'|'.join(RUOTE)})\b)"
    rf"|(?P<num>\b\d{{1,2}}\b)"
    rf"|(?P<altro>\w+)", re.I)


def estrai(pagina):
    """HTML -> {data: {ruota: (5 numeri)}}; solo estrazioni complete di 11 ruote."""
    testo = re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->", " ", pagina)
    testo = html.unescape(re.sub(r"<[^>]*>", " ", testo))
    token = [(m.lastgroup, m.group()) for m in TOKEN.finditer(testo)]
    trovate, giorno = {}, None
    for i, (tipo, val) in enumerate(token):
        if tipo in ("num_data", "txt_data"):
            p = [x for x in re.split(r"[\s/.-]+", val.lower()) if x]
            mese = int(p[1]) if p[1].isdigit() else [m[:3] for m in MESI].index(p[1][:3]) + 1
            try:
                giorno = date(int(p[2]), mese, int(p[0]))
            except ValueError:
                giorno = None
        elif tipo == "ruota" and giorno:
            seg = token[i + 1:i + 6]
            if len(seg) == 5 and all(t == "num" for t, _ in seg):
                n = tuple(int(v) for _, v in seg)
                if len(set(n)) == 5 and all(1 <= x <= 90 for x in n):
                    trovate.setdefault(giorno, {}).setdefault(val.upper(), n)
    return {d: r for d, r in trovate.items() if len(r) == len(RUOTE) and d <= date.today()}


def indirizzi(da, a):
    """Per ogni fonte: (nome, elenco URL, True se copre tutto il periodo)."""
    mesi = []
    y, m = da.year, da.month
    while (y, m) <= (a.year, a.month):
        mesi.append(f"https://www.estrazionilotto.it/10-e-lotto/archivio-storico/{y}/{MESI[m - 1]}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return (
        ("estrazionilotterie.it", [f"https://estrazionilotterie.it/lotto/estrazioni/{y}"
                                   for y in range(da.year, a.year + 1)], True),
        ("totofortuna.it", ["https://www.totofortuna.it/dev/dblotto.php"], False),
        ("estrazionilotto.it", mesi, True),
    )


def scarica(url):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (Timeline-R)"})
    with urlopen(req, timeout=20) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")


def ultima_in_archivio(path):
    ultima = None
    for riga in Path(path).read_text(encoding="utf-8-sig").splitlines():
        a = riga.split()
        if len(a) == 7:
            d = datetime.strptime(a[0], "%d-%m-%Y").date()
            ultima = d if ultima is None or d > ultima else ultima
    if ultima is None:
        raise ValueError("Archivio vuoto o in un formato non riconosciuto.")
    return ultima


def prepara(path, log=print, leggi_url=scarica):
    """Interroga le fonti e decide cosa aggiungere. Non modifica il file.

    Restituisce (nuove, avvisi): nuove = [(data, ruote, fonti concordi)].
    Si ferma alla prima data contraddittoria, per non lasciare buchi.
    """
    ultima = ultima_in_archivio(path)
    log(f"Ultima estrazione in archivio: {ultima:%d/%m/%Y}")
    fonti, completa = {}, False
    for nome, urls, copre in indirizzi(ultima, date.today()):
        try:
            dati = {}
            for url in urls:
                dati.update(estrai(leggi_url(url)))
            if not dati:
                raise ValueError("nessuna estrazione riconosciuta nella pagina")
        except Exception as e:  # una fonte guasta non deve bloccare le altre
            log(f"  {nome}: non disponibile ({e})")
            continue
        fonti[nome] = dati
        completa = completa or copre
        log(f"  {nome}: letta, ultima estrazione {max(dati):%d/%m/%Y}")
    if not fonti:
        raise RuntimeError("Nessuna fonte disponibile. Controllare la connessione.")

    nuove, avvisi = [], []
    for d in sorted({d for dati in fonti.values() for d in dati if d > ultima}):
        versioni = {}
        for nome, dati in fonti.items():
            if d in dati:
                versioni.setdefault(tuple(dati[d][r] for r in RUOTE), []).append(nome)
        ordinate = sorted(versioni.items(), key=lambda v: -len(v[1]))
        chiave, concordi = ordinate[0]
        if len(ordinate) > 1:
            if len(concordi) == len(ordinate[1][1]):
                avvisi.append(f"{d:%d/%m/%Y}: le fonti sono in disaccordo, aggiornamento fermato qui.")
                break
            altre = ", ".join(n for _, nomi in ordinate[1:] for n in nomi)
            avvisi.append(f"{d:%d/%m/%Y}: {altre} non concorda; uso il dato confermato da più fonti.")
        elif len(concordi) == 1:
            avvisi.append(f"{d:%d/%m/%Y}: presente solo su {concordi[0]}, non verificata.")
        nuove.append((d, dict(zip(RUOTE, chiave)), concordi))
    if nuove and not completa:
        avvisi.append("Disponibile solo l'ultima estrazione: potrebbero mancarne di intermedie.")
    return nuove, avvisi


def blocco(d, ruote):
    return "\r\n".join(f"{d:%d-%m-%Y}  {r:<15}" + "    ".join(f"{n:02}" for n in ruote[r])
                       for r in RUOTE)


def scrivi(path, nuove):
    """Aggiunge in coda mantenendo il formato; salva prima una copia .bak."""
    path = Path(path)
    ultima = ultima_in_archivio(path)
    blocchi = [blocco(d, r) for d, r, _ in nuove if d > ultima]
    if not blocchi:
        return 0
    shutil.copy2(path, path.with_name(path.name + ".bak"))
    dati = path.read_bytes().rstrip(b"\r\n")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(dati + b"\r\n\r\n" + "\r\n\r\n".join(blocchi).encode("ascii"))
    os.replace(tmp, path)
    return len(blocchi)


if __name__ == "__main__":
    archivio = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("Estrazionales lotto.txt")
    nuove, avvisi = prepara(archivio)
    for a in avvisi:
        print("ATTENZIONE:", a)
    for d, r, f in nuove:
        print(f"\n{blocco(d, r)}\n  fonti: {', '.join(f)}")
    if not nuove:
        print("Nessuna nuova estrazione.")
    elif input("\nAggiungere all'archivio? [s/N] ").strip().lower() == "s":
        print("Aggiunte:", scrivi(archivio, nuove))
