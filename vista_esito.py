"""R3.9.8: esito leggibile con grafici. Solo presentazione, nessun calcolo nuovo."""
import csv
import tkinter as tk
from tkinter import ttk

SFONDO, INK, GRIGIO = "#ffffff", "#1f2344", "#6b7099"
BLU, VERDE, ARANCIO, VIOLA, ROSA, ROSSO = "#2f7df6", "#12a36b", "#f08a24", "#6c4cf1", "#e0468e", "#c9363b"
PARTI = (("consenso", .30, BLU, "Le due classifiche (DIM06, DIM07) la mettono in alto"),
         ("accordo", .15, VERDE, "Le due classifiche sono d'accordo tra loro"),
         ("ac", .25, VIOLA, "Forza del segnale delle formule AC"),
         ("conv", .15, ROSA, "Quanti dei 3 numeri hanno un segnale AC"),
         ("ritardi", .15, ARANCIO, "Da quanto mancano numeri e ambi"))


def contributi(r):
    """riga classifica: (totale, ac, conv, accordo, terna, supporto ambi, consenso)"""
    tot, ac, conv, acc, _, _, cons = r
    v = [.30 * cons, .15 * acc, .25 * ac, .15 * conv]
    return v + [max(0, tot - sum(v)), tot]


def candidate(s):
    righe = {r[4]: r for r in s["classifica"]}
    scelte = [("(1ª, scelta)", s["classifica"][0][4]), ("(2ª)", s["classifica"][1][4]),
              ("(3ª)", s["classifica"][2][4]), ("(prima DIM06)", s["dim06"]), ("(prima DIM07)", s["dim07"])]
    viste, out = set(), []
    for nome, t in scelte:
        if t not in viste:
            viste.add(t)
            out.append((nome, t, contributi(righe[t])))
    return out


def salva_csv(cartella, ris, vincente):
    cartella.mkdir(parents=True, exist_ok=True)
    testa = ["CONSENSO", "ACCORDO", "AC", "CONVERGENZA", "RITARDI", "TOTALE"]
    def scrivi(nome, campi, righe):
        with (cartella / nome).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(campi)
            w.writerows(righe)
    punti = lambda r: [f"{100 * v:.2f}".replace(".", ",") for v in contributi(r)]
    ordine = sorted(ris, key=lambda w: (w != vincente, -ris[w]["punti"]))
    scrivi("01_CONFRONTO_RUOTE.csv", ["RUOTA", "TERNA", "AMBO", "AMBATA"] + testa,
           [[w, ris[w]["terna"], ris[w]["ambo"], ris[w]["estratto"]] + punti(ris[w]["classifica"][0]) for w in ordine])
    scrivi("02_DETTAGLIO_" + vincente + ".csv", ["POS", "TERNA"] + testa,
           [[i, r[4]] + punti(r) for i, r in enumerate(ris[vincente]["classifica"], 1)])


class Vista(tk.Frame):
    def __init__(self, padre):
        super().__init__(padre, bg=SFONDO)
        self.c = tk.Canvas(self, bg=SFONDO, highlightthickness=0)
        s = ttk.Scrollbar(self, command=self.c.yview)
        self.c.configure(yscrollcommand=s.set)
        s.pack(side="right", fill="y")
        self.c.pack(side="left", fill="both", expand=True)
        self.dati_finale = self.dati_verifica = None
        self.c.bind("<Configure>", lambda e: self.disegna())
        self.c.bind("<MouseWheel>", lambda e: self.c.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.c.bind("<Button-4>", lambda e: self.c.yview_scroll(-1, "units"))
        self.c.bind("<Button-5>", lambda e: self.c.yview_scroll(1, "units"))

    def finale(self, ris, migliore, nomi, data, regola):
        self.dati_finale = (ris, migliore, nomi, data, regola)
        self.dati_verifica = None  # un controllo precedente non vale per il nuovo esito
        self.disegna()
        self.c.yview_moveto(0)

    def verifica(self, v, regole):
        self.dati_verifica = (v, regole)
        self.disegna()
        self.c.yview_moveto(max(0, self.y_verifica - 10) / max(1, self.y + 30))

    def testo(self, t, size=10, col=INK, bold=False, x=20, spazio=6):
        i = self.c.create_text(x, self.y, text=t, anchor="nw", fill=col, width=max(300, self.w - x - 20),
                               font=("Segoe UI", size, "bold" if bold else "normal"))
        self.y = self.c.bbox(i)[3] + spazio

    def titolo(self, t):
        self.y += 14
        self.testo(t, 13, bold=True)

    def barra(self, etichetta, valore, massimo, col, scritta):
        x, largo = 220, max(120, self.w - 390)
        self.c.create_text(20, self.y + 8, text=etichetta, anchor="w", fill=INK, font=("Segoe UI", 10))
        self.c.create_rectangle(x, self.y, x + largo, self.y + 16, fill="#eef1ff", outline="")
        self.c.create_rectangle(x, self.y, x + largo * min(1, valore / massimo if massimo else 0),
                                self.y + 16, fill=col, outline="")
        self.c.create_text(x + largo + 10, self.y + 8, text=scritta, anchor="w", fill=GRIGIO, font=("Segoe UI", 9))
        self.y += 24

    def disegna(self):
        c = self.c
        c.delete("all")
        self.w, self.y = max(620, c.winfo_width()), 14
        self.y_verifica = 0
        if self.dati_finale:
            self.disegna_finale()
        elif not self.dati_verifica:
            self.testo("Come procedere", 18, bold=True)
            for riga in ("1. Aggiorna l'archivio, così hai le ultime estrazioni.",
                         "2. A sinistra scegli data e ruote.",
                         "3. Calcola l'esito: qui compaiono terna, ambo, ambata e grafici.",
                         "4. Controlla sul passato: dice se la regola ha fatto meglio del caso.",
                         "Infine salva il testo con «Salva tutto»."):
                self.testo(riga, 12)
        if self.dati_verifica:
            self.y += 20
            self.y_verifica = self.y
            self.disegna_verifica()
        c.configure(scrollregion=(0, 0, self.w, self.y + 30))

    def disegna_finale(self):
        ris, w, nomi, data, regola = self.dati_finale
        s = ris[w]
        self.testo(f"Esito al {data}: ruota di {nomi[w]}", 18, bold=True)
        self.testo(regola, 9, GRIGIO)
        x = 20
        for nome, numeri, col in (("Terna", s["terna"].split("-"), BLU), ("Ambo", s["ambo"].split("-"), VIOLA),
                                  ("Ambata", [s["estratto"]], ROSA)):
            self.c.create_text(x, self.y, text=nome, anchor="nw", fill=GRIGIO, font=("Segoe UI", 11))
            for n in numeri:
                self.c.create_oval(x, self.y + 24, x + 46, self.y + 70, fill=col, outline="")
                self.c.create_text(x + 23, self.y + 47, text=n, fill="white", font=("Segoe UI", 15, "bold"))
                x += 52
            x += 34
        self.y += 82
        self.testo("È la scelta del programma, non una probabilità di uscita.", 10, ROSSO)

        if "ac" in s:
            self.titolo("Perché questa terna")
            self.testo(f"Punteggio totale {100 * s['punti']:.0f} su 100. Ogni barra mostra i punti presi sul massimo.", 10, GRIGIO)
            for chiave, peso, col, spiega in PARTI:
                v = s["ritardi"]["score"] if chiave == "ritardi" else s[chiave]
                self.barra(chiave.replace("conv", "convergenza").replace("ac", "AC") if chiave != "accordo" else "accordo",
                           v, 1, col, f"{100 * peso * v:.0f} / {100 * peso:.0f}")
                self.testo(spiega, 9, GRIGIO, x=220, spazio=8)
            if not s["ac_disponibile"]:
                self.testo("Nessun segnale AC: quella parte vale zero.", 10, ROSSO)

        if "classifica" in s:
            self.confronto(s)

        if len(ris) > 1:
            self.titolo("Confronto tra le ruote")
            mx = max(r["punti"] for r in ris.values())
            for k in sorted(ris, key=lambda k: -ris[k]["punti"]):
                self.barra(f"{nomi[k]}  {ris[k]['terna']}", ris[k]["punti"], mx,
                           VERDE if k == w else "#a9aecb", f"{100 * ris[k]['punti']:.1f}")

        if "classifica" in s:
            self.titolo("Le 5 terne migliori su questa ruota")
            for r in s["classifica"][:5]:
                self.barra(r[4], r[0], 1, VERDE if r[4] == s["terna"] else "#a9aecb", f"{100 * r[0]:.1f}")

        if "ritardi" in s:
            self.titolo("Ritardi (estrazioni trascorse dall'ultima uscita)")
            r = s["ritardi"]
            voci = [(f"Numero {k:02}", v) for k, v in r["ind"].items()]
            voci += [(f"Ambo {a:02}-{b:02}", v) for (a, b), v in r["amb"].items()]
            mx = max([v for _, v in voci if v is not None] + [1])
            for nome, v in voci:
                self.barra(nome, mx if v is None else v, mx, ARANCIO, "mai uscito" if v is None else str(v))

    def confronto(self, s):
        self.titolo("Perché ha vinto: punti a confronto sulla stessa ruota")
        col = [20, 300, 372, 444, 516, 588, 660]
        def riga(valori, colore=INK, bold=False):
            for x, v in zip(col, valori):
                self.c.create_text(x, self.y, text=v, anchor="nw", fill=colore,
                                   font=("Segoe UI", 10, "bold" if bold else "normal"))
            self.y += 22
        riga(("Candidata", "Cons.", "Acc.", "AC", "Conv.", "Ritardi", "TOTALE"), GRIGIO, True)
        for nome, t, punti in candidate(s):
            riga([f"{t}  {nome}"] + [f"{100 * v:.1f}" for v in punti], VERDE if t == s["terna"] else INK, t == s["terna"])
        self.testo("Massimi: consenso 30, accordo 15, AC 25, convergenza 15, ritardi 15.", 9, GRIGIO)
        self.titolo("Algoritmica AC: i numeri più sostenuti")
        for r in sorted(s["ac_righe"], key=lambda r: (-r["score"], r["n"]))[:6]:
            mx = max(x["score"] for x in s["ac_righe"]) or 1
            self.barra(f"Numero {int(r['n']):02}", r["score"], mx, VIOLA, f"{r['forms']} formule")

    def disegna_verifica(self):
        v, regole = self.dati_verifica
        x = v["tavola"][v["migliore"]][1]
        ok = v["batte_il_caso"]
        self.testo("Controllo sul passato: " + ("supera il caso in questa prova" if ok else "NON fa meglio del caso"),
                   16, VERDE if ok else ROSSO, True)
        self.testo(f"Barre = numeri indovinati nel periodo di controllo (dal {v['taglio']:%d/%m/%Y}). "
                   "Accanto trovi quanti ne darebbe il caso.", 10, GRIGIO)
        mx = max([max(c[1]["estratti"], c[1]["attesi"]) for c in v["tavola"].values()] + [1])
        for k, (_, b) in v["tavola"].items():
            nome = "R397 strutturale" if k == "STRUTTURALE" else regole[k]
            self.barra(nome, b["estratti"], mx, VERDE if k == v["migliore"] else "#a9aecb",
                       f"{b['estratti']} (caso {b['attesi']:.1f})")
        self.testo(f"Regola scelta sul primo periodo: {regole[v['migliore']]}. z = {x['z']:.2f}, soglia 2.", 10)
        self.testo("Anche un risultato sopra soglia può essere fortuna.", 9, GRIGIO)
