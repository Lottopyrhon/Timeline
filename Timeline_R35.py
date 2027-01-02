"""TIMELINE R 3.5 - interfaccia grafica (il motore di calcolo non e' modificato)."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, font as tkfont
from itertools import combinations
from pathlib import Path
from datetime import datetime
import csv, os, queue, shutil, subprocess, sys, tempfile, threading
import aggiorna_archivio
import audit_cache_r361
import esito_finale
import r407_engine
import r408_validation as r408
import eq_dim_avanzata
import timeline_r
import vista_esito
import vista_vs_lab_r400
import vista_r422
import vista_r426

BASE = Path(__file__).resolve().parent
RUOTE = [("BA", "Bari"), ("CA", "Cagliari"), ("FI", "Firenze"), ("GE", "Genova"),
         ("MI", "Milano"), ("NA", "Napoli"), ("PA", "Palermo"), ("RO", "Roma"),
         ("TO", "Torino"), ("VE", "Venezia"), ("NZ", "Nazionale")]
NOMI = dict(RUOTE)

BG, CARD, TXT, MUTED = "#eef1ff", "#ffffff", "#1f2344", "#6b7099"
VIOLA, BLU, VERDE, ARANCIO, ROSA, TURCHESE, ROSSO, GRIGIO = (
    "#6c4cf1", "#2f7df6", "#12a36b", "#f08a24", "#e0468e", "#0f9fb5", "#e5484d", "#7a7f9d")


class Interrotto(Exception):
    pass


class App:
    def __init__(self, root):
        self.root = root
        root.title("TIMELINE R 4.0.8 - LABORATORIO V.S.")
        root.geometry("1240x780")
        root.minsize(1060, 660)
        if sys.platform == "win32":
            root.state("zoomed")
        root.configure(bg=BG)
        self.q = queue.Queue()
        self.ultimo_backtest = None
        self.ultimo_r408 = None
        self.ultimo_congiunto = None
        self.stop = threading.Event()
        self.busy = False
        self.proc = None
        self.cache = {}                 # parametri -> CSV classifica
        self.salvato = True
        self.tmp = Path(tempfile.mkdtemp(prefix="timeline_r_"))
        self.azioni = []
        self.archivio = tk.StringVar(value=str(BASE / "Estrazionales lotto.txt"))
        self.data = tk.StringVar(value=self.ultima_data() or "01/12/2026")
        self.dim = tk.StringVar(value="entrambe")
        self.escludi = tk.BooleanVar(value=False)
        self.ordine = tk.StringVar(value="alti")
        self.cerca = tk.StringVar()
        self.csv_extra = tk.BooleanVar(value=False)
        self.ruote = {s: tk.BooleanVar(value=True) for s, _ in RUOTE}
        self.regola = tk.StringVar(value="R422 — Ensemble (punteggio previsto crescente)")
        self.quante = tk.StringVar(value="30")
        self.intestazione()
        self.corpo()
        self.benvenuto()
        root.protocol("WM_DELETE_WINDOW", self.chiudi)
        self.poll()

    # ---------- grafica ----------
    def intestazione(self):
        c = tk.Canvas(self.root, height=72, highlightthickness=0, bg=VIOLA)
        c.pack(fill="x")

        def disegna(e):
            c.delete("all")
            a, b = (108, 76, 241), (224, 70, 142)
            for i in range(0, e.width, 4):
                t = i / max(e.width, 1)
                col = "#%02x%02x%02x" % tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))
                c.create_rectangle(i, 0, i + 4, 72, fill=col, outline="")
            c.create_text(22, 26, anchor="w", text="TIMELINE R 4.0.8", fill="white",
                          font=("Segoe UI", 20, "bold"))
            c.create_text(22, 54, anchor="w", fill="white", font=("Segoe UI", 10),
                          text="Emulatore sperimentale  •  il V.S. è EMULATO, non è il V.S. originale ASU")
        c.bind("<Configure>", disegna)

    def card(self, padre, titolo, colore):
        f = tk.Frame(padre, bg=CARD)
        f.pack(fill="x", pady=(0, 8))
        tk.Frame(f, bg=colore, height=4).pack(fill="x")
        tk.Label(f, text=titolo, bg=CARD, fg=colore, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=10, pady=(4, 0))
        dentro = tk.Frame(f, bg=CARD)
        dentro.pack(fill="x", padx=10, pady=(2, 8))
        return dentro

    def bottone(self, padre, testo, colore, comando, blocca=True):
        b = tk.Button(padre, text=testo, command=comando, bg=colore, fg="white",
                      activebackground=TXT, activeforeground="white", relief="flat", bd=0,
                      font=("Segoe UI", 10, "bold"), padx=10, pady=8, cursor="hand2")
        if blocca:
            self.azioni.append(b)
        return b

    def spunta(self, padre, testo, var, tipo=tk.Checkbutton, **kw):
        return tipo(padre, text=testo, variable=var, bg=CARD, fg=TXT, activebackground=CARD,
                    selectcolor="white", font=("Segoe UI", 9), anchor="w", highlightthickness=0, **kw)

    def corpo(self):
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=10, pady=10)
        sx = tk.Frame(main, bg=BG, width=300)
        sx.pack(side="left", fill="y", padx=(0, 10))
        dx = tk.Frame(main, bg=BG)
        dx.pack(side="left", fill="both", expand=True)

        f = self.card(sx, "ARCHIVIO E DATA", BLU)
        tk.Entry(f, textvariable=self.archivio, width=30).grid(row=0, column=0, columnspan=2, sticky="ew")
        self.bottone(f, "Sfoglia", BLU, self.sfoglia).grid(row=0, column=2, padx=(5, 0))
        tk.Label(f, text="Data", bg=CARD, fg=TXT).grid(row=1, column=0, sticky="w", pady=(6, 0))
        tk.Entry(f, textvariable=self.data, width=12, font=("Segoe UI", 11)).grid(row=1, column=1, sticky="w", pady=(6, 0))
        self.bottone(f, "Ultima", TURCHESE, self.usa_ultima).grid(row=1, column=2, padx=(5, 0), pady=(6, 0))
        self.spunta(f, "Escludi l'estrazione di questa data", self.escludi).grid(row=2, column=0, columnspan=3, sticky="w")
        self.bottone(f, "⟳  AGGIORNA ARCHIVIO ONLINE", VERDE, self.aggiorna).grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        f.columnconfigure(1, weight=1)

        f = self.card(sx, "RUOTE", VERDE)
        for i, (s, nome) in enumerate(RUOTE):
            self.spunta(f, nome, self.ruote[s]).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 20))
        for col, (testo, valore) in enumerate((("Tutte", True), ("Nessuna", False))):
            self.bottone(f, testo, VERDE, lambda v=valore: [x.set(v) for x in self.ruote.values()]).grid(row=6, column=col, sticky="ew", padx=2, pady=(4, 0))

        f = self.card(sx, "DIMENSIONE", ARANCIO)
        for testo, v in (("DIM06", "6"), ("DIM07", "7"), ("Entrambe", "entrambe")):
            self.spunta(f, testo, self.dim, tk.Radiobutton, value=v).pack(side="left", padx=(0, 8))

        f = self.card(sx, "TOP 10 (terna principale in 1ª posizione)", ROSA)
        self.spunta(f, "Le 10 terne con V.S. più ALTO", self.ordine, tk.Radiobutton, value="alti").pack(fill="x")
        self.spunta(f, "Le 10 terne con V.S. più BASSO", self.ordine, tk.Radiobutton, value="bassi").pack(fill="x")

        f = self.card(sx, "AUDIT VS", TURCHESE)
        self.bottone(f, "▶  AUDIT VS", TURCHESE, self.avvia_audit).pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.bottone(f, "+ V.S. ORIGINALE", GRIGIO, self.aggiungi_riferimento).pack(side="left")
        self.bottone(f, "CONFRONTO V.S. ASU R408", ROSA, self.avvia_validazione_r408).pack(fill="x", pady=(6,0))
        self.bottone(f, "LAB V.S. DIM06/07", VIOLA, lambda: vista_vs_lab_r400.apri(self), blocca=False).pack(fill="x", pady=(6,0))
        self.bottone(f, "R422 ENSEMBLE - NUOVO CLASSIFICATORE", VERDE, self.apri_r422_gui, blocca=False).pack(fill="x", pady=(6,0))

        passi = tk.Frame(dx, bg=BG)
        passi.pack(fill="x")
        for i, (t, col, cmd) in enumerate((("1  Aggiorna archivio", BLU, self.aggiorna),
                ("3  ELABORAZIONE COMPLETA", ROSSO, lambda: self.avvia_esito("finale")),
                ("4  Controlla sul passato", VIOLA, lambda: self.avvia_esito("verifica")))):
            self.bottone(passi, t, col, cmd).pack(side="left", padx=3)
        tk.Button(passi, text="Strumenti avanzati", command=lambda: barra.pack_forget() if barra.winfo_ismapped()
                  else barra.pack(fill="x", pady=(8, 0), after=passi)).pack(side="right", padx=3)
        tk.Button(passi, text="Interrompi", command=self.interrompi).pack(side="right", padx=3)
        self.bottone(dx, "CONFRONTO 11 RUOTE - LAB R3", TURCHESE, self.apri_lab_r3, blocca=False).pack(fill="x", padx=3, pady=(6, 0))
        barra = tk.Frame(dx, bg=BG)
        righe = (
            (("▶  CALCOLA", VERDE, lambda: self.avvia("calcola")),
             ("★  TOP 10", ROSA, lambda: self.avvia("top10")),
             ("≡  CLASSIFICA COMPLETA", BLU, lambda: self.avvia("completa")),
             ("◎  STUDIO DIM06/07", VIOLA, lambda: self.avvia("studio"))),
        )
        for i, (testo, col, cmd) in enumerate(righe[0]):
            self.bottone(barra, testo, col, cmd).grid(row=0, column=i, sticky="ew", padx=3, pady=(0, 6))
            barra.columnconfigure(i, weight=1)
        r = tk.Frame(barra, bg=BG)
        r.grid(row=1, column=0, columnspan=4, sticky="ew")
        tk.Label(r, text="Terna:", bg=BG, fg=TXT, font=("Segoe UI", 10, "bold")).pack(side="left", padx=3)
        e = tk.Entry(r, textvariable=self.cerca, width=12, font=("Consolas", 12))
        e.pack(side="left", padx=3)
        e.bind("<Return>", lambda _: self.avvia("cerca"))
        self.bottone(r, "🔍 CERCA TERNA", TURCHESE, lambda: self.avvia("cerca")).pack(side="left", padx=3)
        self.bottone(r, "APRI CSV", GRIGIO, self.apri_csv).pack(side="left", padx=3)
        self.bottone(r, "APRI RISULTATI", BLU, self.apri_risultati).pack(side="left", padx=3)
        self.stop_btn = self.bottone(r, "■ INTERROMPI", ROSSO, self.interrompi, blocca=False)
        self.stop_btn.configure(state="disabled")
        self.stop_btn.pack(side="right", padx=3)

        r2 = tk.Frame(barra, bg=BG)
        r2.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(8, 0))
        self.bottone(r2, "🎯  ESITO FINALE", ROSSO, lambda: self.avvia_esito("finale")).pack(side="left", padx=3)
        tk.Label(r2, text="Regola:", bg=BG, fg=TXT).pack(side="left", padx=(8, 3))
        ttk.Combobox(r2, textvariable=self.regola, values=list(esito_finale.REGOLE.values()) + ["R422 — Ensemble (punteggio previsto crescente)"],
                     state="readonly", width=42).pack(side="left")
        self.bottone(r2, "✔  VERIFICA STORICA", VIOLA, lambda: self.avvia_esito("verifica")).pack(side="left", padx=(12, 3))
        tk.Label(r2, text="su", bg=BG, fg=TXT).pack(side="left")
        tk.Spinbox(r2, from_=15, to=300, increment=15, textvariable=self.quante, width=5).pack(side="left", padx=3)
        tk.Label(r2, text="estrazioni", bg=BG, fg=TXT).pack(side="left")
        self.bottone(r2, "E.Q DIM — VERIFICA COMPLETA", TURCHESE, self.avvia_eq).pack(side="left", padx=6)
        self.bottone(r2, "BACKTEST E.Q", BLU, self.avvia_eq_backtest).pack(side="left", padx=3)
        self.bottone(r2, "BACKTEST CONVERGENZA R3.9.5", VIOLA, self.avvia_congiunto).pack(side="left", padx=3)

        self.schede = ttk.Notebook(dx)
        self.schede.pack(fill="both", expand=True, pady=8, padx=3)
        self.vista = vista_esito.Vista(self.schede)
        box = tk.Frame(self.schede, bg="#171a33")
        self.schede.add(self.vista, text="  Esito chiaro  ")
        self.vista_r422 = vista_r422.VistaR422(self.schede, self.archivio, self.data)
        self.schede.add(self.vista_r422, text="  R422 Ensemble  ")
        self.vista_r426 = vista_r426.VistaR426(self.schede)
        self.schede.add(self.vista_r426, text="  Incrocio R426  ")
        self.schede.add(box, text="  Dettagli (testo)  ")
        self.font_testo = tkfont.Font(family="Consolas", size=12)
        self.font_grassetto = tkfont.Font(family="Consolas", size=12, weight="bold")
        self.testo = tk.Text(box, wrap="none", bg="#171a33", fg="#e8eaff", insertbackground="white",
                             font=self.font_testo, relief="flat", padx=12, pady=10)
        sy = ttk.Scrollbar(box, orient="vertical", command=self.testo.yview)
        so = ttk.Scrollbar(box, orient="horizontal", command=self.testo.xview)
        self.testo.configure(yscrollcommand=sy.set, xscrollcommand=so.set)
        self.testo.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        so.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        for tag, col in (("titolo", "#ff7ac3"), ("sezione", "#5ee6ff"), ("testa", "#ffd166"),
                         ("primo", "#6dffb0"), ("errore", "#ff7b7b"), ("info", "#9aa0d0")):
            self.testo.tag_configure(tag, foreground=col)
        for tag in ("titolo", "sezione", "testa", "primo"):
            self.testo.tag_configure(tag, font=self.font_grassetto)
        self.testo.tag_configure("ambo", background="#ffe14d", foreground="#171a33", font=self.font_grassetto)
        self.testo.bind("<Control-MouseWheel>", lambda e: self.zoom(1 if e.delta > 0 else -1))
        self.testo.bind("<Control-Button-4>", lambda e: self.zoom(1))
        self.testo.bind("<Control-Button-5>", lambda e: self.zoom(-1))
        # sola lettura, ma con selezione e copia
        self.testo.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in ("c", "a")) or e.keysym in ("Up", "Down", "Left", "Right", "Prior", "Next", "Home", "End") else "break")
        for ev in ("<<Paste>>", "<<Cut>>", "<<PasteSelection>>"):
            self.testo.bind(ev, lambda e: "break")

        fondo = tk.Frame(dx, bg=BG)
        fondo.pack(fill="x")
        self.bottone(fondo, "💾  SALVA TUTTO", ARANCIO, self.salva).pack(side="left", padx=3)
        self.spunta(fondo, "salva anche i CSV", self.csv_extra).pack(side="left", padx=3)
        self.bottone(fondo, "COPIA", GRIGIO, self.copia).pack(side="left", padx=3)
        self.bottone(fondo, "PULISCI", GRIGIO, self.pulisci).pack(side="left", padx=3)
        for testo, passo in (("A−", -1), ("A+", 1)):
            self.bottone(fondo, testo, BLU, lambda v=passo: self.zoom(v), blocca=False).pack(side="left", padx=3)
        self.barra_prog = ttk.Progressbar(fondo, length=120)
        self.barra_prog.pack(side="right", padx=3)
        self.stato = tk.Label(fondo, text="Pronto", bg=BG, fg=MUTED)
        self.stato.pack(side="right", padx=6)

    # ---------- utilita' ----------
    def zoom(self, passo):
        n = min(24, max(8, self.font_testo.cget("size") + passo))
        self.font_testo.configure(size=n)
        self.font_grassetto.configure(size=n)
        return "break"

    def scrivi(self, s="", tag=None, ambo=None):
        inizio = self.testo.index("end-1c")
        self.testo.insert("end", s + "\n", tag or ())
        # evidenzia i due numeri dell'ambo dentro la colonna TERNA (GG-GG-GG)
        if ambo:
            for col in (6, 9, 12):
                if s[col:col + 2] in ambo:
                    self.testo.tag_add("ambo", f"{inizio}+{col}c", f"{inizio}+{col + 2}c")
        self.testo.see("end")

    def benvenuto(self):
        self.scrivi("Scegli data, ruote e dimensione, poi premi un pulsante.", "info")
        self.scrivi("Tutti i risultati compaiono qui; alla fine usa SALVA TUTTO.", "info")

    def ultima_data(self):
        try:
            ultima = None
            with open(self.archivio.get(), encoding="utf-8-sig") as f:
                for riga in f:
                    a = riga.split()
                    if len(a) == 7 and any(int(n) for n in a[2:]):
                        d = datetime.strptime(a[0].replace("/", "-"), "%d-%m-%Y" if len(a[0].split("-")[0]) != 4 else "%Y-%m-%d")
                        ultima = d if ultima is None or d > ultima else ultima
            return ultima.strftime("%d/%m/%Y") if ultima else None
        except (OSError, ValueError):
            return None

    def usa_ultima(self):
        d = self.ultima_data()
        if d:
            self.data.set(d)
        else:
            messagebox.showerror("Archivio", "Impossibile leggere l'ultima data dall'archivio.")

    def sfoglia(self):
        p = filedialog.askopenfilename(filetypes=[("Archivio TXT", "*.txt"), ("Tutti", "*.*")])
        if p:
            self.archivio.set(p)
            self.usa_ultima()

    def parametri(self):
        arch = Path(self.archivio.get().strip())
        if not arch.is_file():
            raise ValueError("Selezionare un archivio esistente.")
        try:
            data = datetime.strptime(self.data.get().strip().replace("-", "/"), "%d/%m/%Y")
        except ValueError:
            raise ValueError("Data non valida: usare GG/MM/AAAA.")
        ruote = [s for s, v in self.ruote.items() if v.get()]
        if not ruote:
            raise ValueError("Selezionare almeno una ruota.")
        dims = [6, 7] if self.dim.get() == "entrambe" else [int(self.dim.get())]
        return dict(arch=arch.resolve(), data=data.strftime("%d/%m/%Y"), ruote=ruote, dims=dims,
                    escludi=self.escludi.get(), ordine=self.ordine.get(), terna=self.cerca.get().strip())

    def blocca(self, si):
        self.busy = si
        for b in self.azioni:
            b.configure(state="disabled" if si else "normal")
        self.stop_btn.configure(state="normal" if si else "disabled")

    # ---------- aggiornamento archivio ----------
    def aggiorna(self):
        if self.busy:
            return
        arch = Path(self.archivio.get().strip())
        if not arch.is_file():
            messagebox.showerror("Archivio", "Selezionare un archivio esistente.")
            return
        self.blocca(True)
        self.stop_btn.configure(state="disabled")
        self.stato.configure(text="Cerco nuove estrazioni...")
        threading.Thread(target=self.lavoro_aggiorna, args=(arch,), daemon=True).start()

    def lavoro_aggiorna(self, arch):
        log = lambda s: self.q.put(("riga", s, "info"))
        try:
            log("\nAGGIORNAMENTO ARCHIVIO")
            nuove, avvisi = aggiorna_archivio.prepara(arch, log)
            self.q.put(("aggiorna", arch, nuove, avvisi))
        except Exception as e:
            self.q.put(("riga", f"ERRORE: {e}", "errore"))
            self.q.put(("fine", "Errore"))

    def concludi_aggiornamento(self, arch, nuove, avvisi):
        for a in avvisi:
            self.scrivi("ATTENZIONE: " + a, "errore")
        esito = "Nessuna modifica"
        try:
            if not nuove:
                self.scrivi("Nessuna nuova estrazione da aggiungere.", "info")
            else:
                for d, r, fonti in nuove:
                    self.scrivi(f"\n{aggiorna_archivio.blocco(d, r)}".replace("\r", ""))
                    self.scrivi("Fonti concordi: " + ", ".join(fonti), "info")
                # senza avvisi scrive subito, altrimenti decide l'utente
                if not avvisi or messagebox.askyesno(
                        "Aggiorna archivio", "\n".join(avvisi) + "\n\nAggiungere comunque all'archivio?"):
                    n = aggiorna_archivio.scrivi(arch, nuove)
                    self.usa_ultima()
                    esito = f"Estrazioni aggiunte: {n}"
                    self.scrivi(f"{esito}. Copia precedente: {arch.name}.bak", "primo")
        except (OSError, ValueError) as e:
            self.scrivi(f"ERRORE: {e}", "errore")
            esito = "Errore"
        self.stato.configure(text=esito)
        self.blocca(False)

    # ---------- calcolo ----------
    def avvia(self, modo):
        self.schede.select(1)
        if self.busy:
            return
        try:
            p = self.parametri()
            if modo == "cerca":
                nums = p["terna"].replace("-", " ").replace(".", " ").replace(",", " ").split()
                if len(nums) != 3 or not all(n.isdigit() and 1 <= int(n) <= 90 for n in nums) or len(set(map(int, nums))) != 3:
                    raise ValueError("Scrivere tre numeri diversi da 1 a 90, ad esempio 19 28 41.")
                p["terna"] = "-".join(f"{n:02}" for n in sorted(map(int, nums)))
        except ValueError as e:
            messagebox.showerror("Parametri", str(e))
            return
        self.stop.clear()
        self.blocca(True)
        self.barra_prog.configure(value=0, maximum=len(p["ruote"]) * len(p["dims"]))
        threading.Thread(target=self.lavoro, args=(modo, p), daemon=True).start()

    def avvia_audit(self):
        self.schede.select(1)
        if self.busy:
            return
        try:
            p = self.parametri()
            import audit_vs_r362
        except (ValueError, OSError, ImportError) as e:
            messagebox.showerror("AUDIT VS", str(e))
            return
        self.stop.clear()
        self.blocca(True)
        self.barra_prog.configure(value=0, maximum=len(p["ruote"])*len(p["dims"]))
        threading.Thread(target=self.lavoro_audit_vs, args=(p, audit_vs_r362), daemon=True).start()

    def avvia_validazione_r408(self):
        if self.busy: return
        self.schede.select(1)
        try: p=self.parametri()
        except (ValueError,OSError) as e:
            messagebox.showerror("Validazione R408",str(e)); return
        self.stop.clear(); self.blocca(True)
        threading.Thread(target=self.lavoro_validazione_r408,args=(p,),daemon=True).start()

    def lavoro_validazione_r408(self,p):
        from datetime import datetime
        import json
        dest=BASE/'risultati_R408'/'VALIDAZIONE'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        try:
            dest.mkdir(parents=True,exist_ok=True)
            dati=timeline_r.carica(p['arch'])[0]
            refs=[r for r in self.riferimenti() if r.get('RUOTA') in p['ruote'] and int(r.get('DIM') or 0) in p['dims']]
            def progress(i,n):
                self.q.put(('massimo',n)); self.q.put(('progresso',i))
            rows=r408.valida(dati,refs,p['escludi'],progress,self.stop)
            m=r408.metrics(rows)
            r408.scrivi(dest/'CONFRONTO_VS_ASU.csv',r408.HEAD,rows)
            r408.scrivi(dest/'METRICHE_VS.csv',r408.MET,[m])
            (dest/'RAPPORTO_VS.txt').write_text('V.S. EMULATO SPERIMENTALE — formula originale non dimostrata\n'+str(dict(zip(r408.MET,m)))+'\n',encoding='utf-8-sig')
            self.ultimo_r408=dest
            self.q.put(('riga','VALIDAZIONE R408 — '+str(dict(zip(r408.MET,m))),'titolo'))
            for r in rows: self.q.put(('riga',f"{r[0]} {r[1]} D{r[2]} {r[3]} | originale {r[4]} | emulato {r[5]} | {r[10]} {r[11]}",'info'))
            self.q.put(('riga',f'Report: {dest}','info'))
            self.q.put(('fine','Validazione interrotta' if self.stop.is_set() else 'Validazione completata'))
        except Exception as e:
            self.q.put(('riga','ERRORE VALIDAZIONE: '+str(e),'errore')); self.q.put(('fine','Errore'))

    def lavoro_audit_vs(self, p, audit):
        scrivi = lambda s="", t=None: self.q.put(("riga", s, t))
        folder = BASE / "risultati_r362"
        dest = folder / "AUDIT_VS"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            scrivi("\n════════════ AUDIT VS R3.7 ════════════", "titolo")
            scrivi(f"Data: {p['data']} | Ruote: {', '.join(p['ruote'])} | DIM: {p['dims']}", "info")
            scrivi("Estrazione: " + ("ESCLUSA" if p["escludi"] else "INCLUSA"), "info")
            def progresso(i,w,d,stato):
                self.q.put(("stato", f"Audit {w} DIM{d:02d}"))
                self.q.put(("progresso", i))
                scrivi(f"{w} DIM{d:02d}: {stato}", "info")
            risultati, errori, rapporto = audit.esegui(
                folder, dest, p["arch"], p["data"], p["ruote"], p["dims"],
                p["escludi"], self.stop, progresso,
                BASE / "casi_mattia_acquafresca.csv")
            for r in risultati:
                scrivi(f"{r['RUOTA']} DIM{r['DIM']:02d} | {r['STATO']} | "
                       f"Terne: {r['TERNE']} | V.S. min/max: {r['VS_MIN']}/{r['VS_MAX']}", "primo")
                if r.get("TERNA_RIF"):
                    scrivi(f" Riferimento: {r['TERNA_RIF']} | V.S. emulato: {r['VS_RIF_EMU']} | "
                           f"V.S. noto: {r['VS_NOTO']} | scarto assoluto: {r['SCARTO']}", "info")
            import apprendimento_vs_r364 as apprendimento
            scrivi("\n════ APPRENDIMENTO E VERIFICA FORMULA VS R3.6.4 ════", "titolo")
            for line in dict.fromkeys(apprendimento.diagnostics(folder, p["data"], p["ruote"], p["dims"])):
                scrivi(line, "info")
            for line in apprendimento.study(folder, dest, p["arch"], self.stop, progresso, BASE / "casi_mattia_acquafresca.csv", p["data"], p["dims"]):
                scrivi(line, "info")
            scrivi("INTEGRITÀ: " + ("SUPERATA" if not errori and not self.stop.is_set() else "NON COMPLETA"), "info")
            scrivi("FORMULA ORIGINALE: NON DIMOSTRATA | modello operativo invariato.", "info")
            for e in errori:
                scrivi(" ERRORE: " + e, "errore")
            self.riassunto_registro(scrivi, timeline_r.carica(p["arch"])[0])
            confermati = sum(x.get("STATO", "").strip().upper() == "CONFERMATO" for x in self.riferimenti())
            scrivi(f"V.S. originali confermati nel registro: {confermati}"
                   + ("  ►  senza riferimenti l'apprendimento della formula NON può avvenire." if not confermati else ""),
                   "errore" if not confermati else "info")
            stato = "INTERROTTO" if self.stop.is_set() else "COMPLETATO" if not errori else "PARZIALE" if risultati else "FALLITO"
            scrivi(f"ESITO {stato}: {len(risultati)} elaborazioni, {len(errori)} errori.", "sezione")
            scrivi(f"Rapporto: {rapporto}", "sezione")
            scrivi("V.S. emulato sperimentale; non originale ASU. Nessuna garanzia predittiva.", "info")
            self.q.put(("fine", "Audit " + stato.lower()))
        except Exception as e:
            scrivi(f"ERRORE AUDIT VS: {e}", "errore")
            self.q.put(("fine", "Errore audit VS"))

    # ---------- E.Q DIM ----------
    def avvia_eq(self):
        self.schede.select(1)
        if self.busy:
            return
        try:
            p = self.parametri()
            if set(p['dims']) != {6, 7}:
                raise ValueError('E.Q DIM richiede Entrambe: DIM06 e DIM07.')
        except ValueError as e:
            messagebox.showerror('E.Q DIM', str(e)); return
        self.stop.clear(); self.blocca(True)
        threading.Thread(target=self.lavoro_eq, args=(p,), daemon=True).start()

    def lavoro_eq(self, p):
        log = lambda s: self.q.put(('riga', s, 'info'))
        try:
            data = datetime.strptime(p['data'], '%d/%m/%Y').strftime('%Y%m%d')
            mode = 'ESCLUSA' if p['escludi'] else 'INCLUSA'
            dest = BASE / 'risultati_EQ_DIM' / data / mode
            log('E.Q DIM R3.9.2 — verifica completa delle ruote selezionate')
            for w in p['ruote']:
                if self.stop.is_set(): raise Interrotto()
                log(f'Calcolo {w} DIM06 + DIM07 ...')
                p6 = self.classifica(p, w, 6)
                p7 = self.classifica(p, w, 7)
                if self.stop.is_set(): raise Interrotto()
                ctx = dict(ruota=w, data=p['data'], estrazione=mode, archivio=str(p['arch']))
                report = eq_dim_avanzata.run(p6, p7, dest / w, context=ctx)
                log(report)
            log(f'Risultati: {dest}')
            self.q.put(('fine', 'E.Q DIM completata'))
        except Interrotto:
            log('E.Q DIM interrotta; eventuali risultati precedenti conservati.')
            self.q.put(('fine', 'Interrotto'))
        except Exception as e:
            import traceback
            self.q.put(('riga', 'ERRORE E.Q DIM: '+str(e)+'\n'+traceback.format_exc(), 'errore'))
            self.q.put(('fine', 'Errore E.Q DIM'))

    def avvia_eq_backtest(self):
        self.schede.select(1)
        if self.busy: return
        try:
            p = self.parametri()
            count = int(self.quante.get())
            if not 1 <= count <= 300: raise ValueError('Numero estrazioni: 1–300.')
            dati, _ = timeline_r.carica(p['arch'])
            dates = sorted({d for w in p['ruote'] for d, _ in dati[w] if d <= datetime.strptime(p['data'], '%d/%m/%Y').date()})
            if not dates: raise ValueError('Nessuna data disponibile.')
            start = dates[max(0, len(dates)-count)].strftime('%d/%m/%Y')
        except (ValueError, OSError) as e:
            messagebox.showerror('BACKTEST E.Q', str(e)); return
        self.stop.clear(); self.blocca(True)
        threading.Thread(target=self.lavoro_eq_backtest,args=(p,start),daemon=True).start()

    def lavoro_eq_backtest(self,p,start):
        try:
            import eq_dim_backtest
            mode='ESCLUSA' if p['escludi'] else 'INCLUSA'
            dest=BASE/'risultati_EQ_DIM'/'backtest'/mode
            self.ultimo_backtest=dest
            self.q.put(('riga',f'BACKTEST E.Q: {start} – {p["data"]}; {p["ruote"]}','titolo'))
            result=eq_dim_backtest.run(p['arch'],p['ruote'],start,p['data'],dest,p['escludi'],progress=lambda msg:self.q.put(('riga',msg,'info')),stop=self.stop)
            self.q.put(('riga',f'Risultati: {dest}','info'))
            self.q.put(('fine','Backtest completato' if result['completato'] else 'Backtest parziale/interrotto'))
        except Exception as e:
            self.q.put(('riga','ERRORE BACKTEST E.Q: '+str(e),'errore'))
            self.q.put(('fine','Errore backtest'))

    def avvia_congiunto(self):
        self.schede.select(1)
        if self.busy: return
        try:
            p=self.parametri(); count=int(self.quante.get())
            if not 1<=count<=300: raise ValueError('Numero estrazioni: 1–300')
            data,_=timeline_r.carica(p['arch']); end=timeline_r.data_iso(p['data'])
            dates=sorted({d for w in p['ruote'] for d,_ in data[w] if d<=end})
            if not dates: raise ValueError('Nessuna data')
            start=dates[max(0,len(dates)-count)]
        except (ValueError,OSError) as e:
            messagebox.showerror('CONVERGENZA',str(e));return
        self.stop.clear();self.blocca(True)
        threading.Thread(target=self.lavoro_congiunto,args=(p,start),daemon=True).start()

    def lavoro_congiunto(self,p,start):
        try:
            import backtest_congiunto
            dest=BASE/'risultati_CONVERGENZA'/datetime.strptime(p['data'],'%d/%m/%Y').strftime('%Y%m%d')/('ESCLUSA' if p['escludi'] else 'INCLUSA')
            self.ultimo_congiunto=dest
            self.q.put(('riga',f'CONVERGENZA STRUTTURALE {start} – {p["data"]} | {p["ruote"]} | budget 10 | AC R1.4: 405900 formule distinte','titolo'))
            last_progress=[None]
            def progresso(m):
                # I dettagli vengono salvati dal motore; la GUI mostra solo avanzamenti utili.
                import re
                if re.match(r'^\d+/\d+ \| .* \| gruppi:',m):
                    n=int(m.split('/')[0]); total=int(m.split('/')[1].split()[0])
                    if n%5==0 or n==total: self.q.put(('riga',m,'info'))
                elif 'formule AC' in m:
                    pct=int(re.search(r'\((\d+)%\)',m).group(1))
                    key=(m.split(' |')[0],pct)
                    if pct%25==0 and key!=last_progress[0]:
                        last_progress[0]=key; self.q.put(('riga',m,'info'))
                elif 'Avvio ' in m: self.q.put(('stato',m))
            result=backtest_congiunto.run(p['arch'],p['ruote'],start.isoformat(),p['data'],dest,p['escludi'],progress=progresso,stop=self.stop)
            import report_r395
            testo=report_r395.genera(dest,result)
            self.q.put(('riga',testo,'sezione'))
            self.q.put(('riga',f'Risultati: {dest}','info'))
            self.q.put(('fine','Convergenza completata' if result['completo'] else 'Convergenza parziale/interrotta'))
        except Exception as e:
            import traceback
            self.q.put(('riga','ERRORE CONVERGENZA: '+str(e)+'\n'+traceback.format_exc(),'errore'));self.q.put(('fine','Errore convergenza'))

    # ---------- esito finale ----------
    def avvia_esito(self, modo):
        if self.busy:
            return
        try:
            p = self.parametri()
            p["quante"] = int(self.quante.get())
            if not 15 <= p["quante"] <= 300:
                raise ValueError("Scegliere da 15 a 300 estrazioni.")
        except ValueError as e:
            messagebox.showerror("Parametri", str(e))
            return
        selezione_regola = self.regola.get()
        if selezione_regola == "R422 — Ensemble (punteggio previsto crescente)":
            if modo == "verifica":
                messagebox.showinfo("R422", "R422 è disponibile come classificatore operativo. La verifica storica multiregola R408 non lo include: usa CALCOLA CLASSIFICA R422 nella finestra dedicata.")
                return
            self.apri_r422_gui()
            return
        p["regola"] = next(k for k, v in esito_finale.REGOLE.items() if v == selezione_regola)
        if modo == "verifica" and p["regola"] == "R407":
            messagebox.showerror("Verifica R407", "Il backtest storico dedicato R407 non è ancora implementato. La verifica R406 resta disponibile selezionando una delle regole R406."); return
        p["dimensione"] = self.dim.get()
        if p["dimensione"] != "entrambe" and (modo == "verifica" or p["regola"] not in ("DIM06","DIM07")):
            messagebox.showerror("Dimensione", "Selezionare entrambe per la regola strutturale o per la verifica multiregola; per una sola dimensione scegliere la regola DIM06 o DIM07."); return
        self.stop.clear()
        self.blocca(True)
        self.barra_prog.configure(value=0)
        threading.Thread(target=self.lavoro_esito, args=(modo, p), daemon=True).start()

    def lavoro_esito(self, modo, p):
        scrivi = lambda s="", t=None: self.q.put(("riga", s, t))

        def progresso(fatti, totale):
            self.q.put(("massimo", totale))
            self.q.put(("progresso", fatti))
            self.q.put(("stato", f"Calcolo {fatti}/{totale}"))

        try:
            dati = timeline_r.carica(p["arch"])[0]
            data = datetime.strptime(p["data"], "%d/%m/%Y").date()
            funzione = self.mostra_finale if modo == "finale" else self.mostra_verifica
            if funzione(scrivi, dati, data, p, progresso):
                self.q.put(("fine", "Completato"))
            else:
                scrivi("\nElaborazione interrotta.", "errore")
                self.q.put(("fine", "Interrotto"))
        except Exception as e:
            scrivi(f"\nERRORE: {e}", "errore")
            self.q.put(("fine", "Errore"))

    def mostra_finale(self, scrivi, dati, data, p, progresso):
        ris = (r407_engine.finale(dati, p["ruote"], data, p["escludi"], self.stop, progresso)
               if p["regola"] in ("R407", "R408") else
               esito_finale.finale(dati, p["ruote"], data, p["escludi"], p["regola"], self.stop, progresso, p["dimensione"]))
        if ris is None:
            return False
        scrivi()
        scrivi("═" * 78, "titolo")
        scrivi(f"  🎯 ESITO FINALE  |  estrazioni fino al {p['data']}{' (esclusa)' if p['escludi'] else ''}  |  {esito_finale.REGOLE[p['regola']]}", "titolo")
        scrivi("═" * 78, "titolo")
        migliore = esito_finale.migliore_ruota(ris)
        s = ris[migliore]
        scrivi(f"RUOTA PREDOMINANTE: {NOMI[migliore].upper()}", "primo")
        scrivi(f"TERNA {s['terna']} | AMBO {s['ambo']} | AMBATA {s['estratto']}", "ambo")
        scrivi(f"Dimensioni {s['dimensioni']} | Score {s['punti']:.3f} | DIM comuni {s['comuni']}/10", "info")
        if 'vs_rango' in s:
            scrivi("V.S. EMULATO DELLA TERNA PREDOMINANTE (non originale ASU)", "sezione")
            scrivi(f"V.S. DIM06: {s['vs_emulato_terna']} | V.S. DIM07: {s['vs_emulato_dim07']}", "primo")
            scrivi(f"SCORE R406: {s['punti_base']:.4f} | SCORE R408: {s['punti']:.4f} | RANGO VS: {s['vs_rango']:.4f}", "info")
            scrivi("R408: 80% R406 + 20% rango V.S. emulato", "info")
        if 'ac' in s:
            scrivi(f"AC {'DISPONIBILE' if s['ac_disponibile'] else 'NESSUN SEGNALE'} | Consenso {s['consenso']:.3f} | AC {s['ac']:.3f} | Convergenza {s['conv']:.3f} | Accordo {s['accordo']:.3f}", "info")
        if 'ritardi' in s:
            r = s['ritardi']
            eta = lambda v: "mai uscita" if v is None else v
            scrivi("Ritardo dei numeri: " + ", ".join(f"{k:02} = {eta(v)}" for k, v in r['ind'].items()), "info")
            scrivi("Ritardo degli ambi: " + ", ".join(f"{x:02}-{y:02} = {eta(v)}" for (x, y), v in r['amb'].items()), "info")
            scrivi(f"Ritardo della terna: {eta(r['terna'])}", "info")
        if 'classifica' in s:
            scrivi("\nCOMPONENTI STRUTTURALI R406 (classifica separata; ordinamento finale R408 sotto)", "sezione")
            for nome, t, v in vista_esito.candidate(s):
                scrivi(f"  {t} {nome:<15}" + "".join(f"{100 * x:>7.1f}" for x in v[:5]) + f"  = {100 * v[5]:.1f}")
            cart = BASE / "risultati_R399" / data.strftime("%Y%m%d") / ("ESCLUSA" if p["escludi"] else "INCLUSA")
            vista_esito.salva_csv(cart, ris, migliore)
            scrivi(f"CSV ordinati: {cart}", "info")
        if not p["escludi"]:
            registro_globale(data, p["regola"], migliore, s, len(ris))
        self.q.put(("vista", ris, migliore, NOMI, p['data'] + (" (esclusa)" if p['escludi'] else ""), esito_finale.REGOLE[p['regola']]))
        out = esito_finale.salva_r396(BASE/'risultati_R406'/data.strftime('%Y%m%d')/("ESCLUSA" if p["escludi"] else "INCLUSA"),data,ris)
        from r406_export import esporta
        if p["regola"] in ("R407", "R408"):
            r407_engine.esporta(out,data,ris,p["regola"],p["escludi"])
            self.ultimo_r408 = Path(out)
            scrivi("\nTOP 10 TERNE — R408/R407 | V.S. EMULATO", "sezione")
            header = f"{'POS':>4}  {'TERNA':<10}  {'V.S. 06':>8}  {'V.S. 07':>8}  {'SCORE R406':>11}  {'SCORE R408':>11}  {'RANGO V.S.':>10}"  # PATCH R408.4
            scrivi(header, "testa")
            scrivi("─" * len(header), "info")
            for i, row in enumerate(s["classifica_r407"][:10], 1):
                scrivi(f"{i:>4}  {str(row[2]):<10}  {str(row[3]):>8}  {str(row[4]):>8}  {row[5]:>11.4f}  {row[0]:>11.4f}  {row[1]:>10.4f}", "info")
            scrivi(f"Classifica numerica completa: {len(s['classifica_r407'])} terne; esportata in {out}.", "info")
        else:
            esporta(out,data,ris,p["regola"],p["escludi"])
        scrivi(f"CSV: {out}", "info")
        scrivi("Indicatore esplorativo, non probabilità di vincita.", "info")
        if not p["escludi"]:
            esito_finale.registra(data, p["regola"], ris)
            # Registro aggiornato; riepilogo storico su richiesta.
        return True

    def mostra_verifica(self, scrivi, dati, data, p, progresso):
        scrivi(f"\nVerifica storica su {p['quante']} estrazioni per ruota: la prima volta può richiedere vari minuti.", "info")
        v = esito_finale.verifica_storica(dati, p["ruote"], data, p["quante"], self.stop, progresso, p["dimensione"])
        if v is None:
            return False
        self.q.put(("vverifica", v, esito_finale.REGOLE))
        scrivi()
        scrivi("── VERIFICA STORICA CONTRO IL CASO " + "─" * 43, "sezione")
        scrivi(f"{'REGOLA':<25}{'PERIODO':<10}{'PROVE':>6}{'NUMERI':>8}{'ATTESI':>8}{'Z':>7}{'AMBI':>6}{'ATTESI':>8}", "testa")
        for k, coppia in v["tavola"].items():
            for nome, x in zip(("scelta", "controllo"), coppia):
                scrivi(f"{esito_finale.REGOLE[k]:<25}{nome:<10}{x['n']:>6}{x['estratti']:>8}{x['attesi']:>8.1f}"
                       f"{x['z']:>7.2f}{x['ambi']:>6}{x['ambi_attesi']:>8.2f}", "primo" if k == v["migliore"] else None)
        x = v["tavola"][v["migliore"]][1]
        scrivi(f"Migliore nel periodo di scelta: {esito_finale.REGOLE[v['migliore']]}. Controllo dal {v['taglio']:%d/%m/%Y}.", "info")
        if v["batte_il_caso"]:
            self.q.put(("regola", esito_finale.REGOLE[v["migliore"]]))
            scrivi(f"Nel controllo supera il caso (z = {x['z']:.2f}): regola impostata. Ripetere più avanti,", "primo")
            scrivi("perché un risultato così può capitare anche per fortuna.", "info")
        else:
            scrivi(f"VERDETTO: nel controllo NON supera il caso (z = {x['z']:.2f}, soglia 2). La regola non cambia.", "errore")
        return True

    def riassunto_registro(self, scrivi, dati):
        x, attesa = esito_finale.controlla_registro(dati)
        scrivi()
        scrivi(f"REGISTRO ESITI: {x['n']} verificati, {attesa} in attesa dell'estrazione.", "sezione")
        if x["n"]:
            scrivi(f"  Numeri della terna usciti {x['estratti']} (attesi dal caso {x['attesi']:.1f}) | "
                   f"ambi {x['ambi']} (attesi {x['ambi_attesi']:.2f}) | estratti {x['singoli']} (attesi {x['singoli_attesi']:.1f})", "info")

    # ---------- riferimenti V.S. originali ----------
    def riferimenti(self):
        f = BASE / "conoscenza_vs" / "riferimenti_originali.csv"
        return leggi(f) if f.is_file() else []

    def aggiungi_riferimento(self):
        try:
            p = self.parametri()
            if len(p["ruote"]) != 1 or len(p["dims"]) != 1:
                raise ValueError("Selezionare una sola ruota e una sola DIM.")
            t = "-".join(f"{n:02}" for n in timeline_r.terna(p["terna"]))
        except ValueError as e:
            messagebox.showerror("V.S. originale", str(e) + "\nScrivere anche la terna nel campo Terna.")
            return
        vs = simpledialog.askfloat("V.S. originale", f"V.S. ORIGINALE di {t} ({p['ruote'][0]}, {p['data']}, DIM{p['dims'][0]:02d},\nestrazione INCLUSA):", parent=self.root)
        if vs is None:
            return
        fonte = simpledialog.askstring("Fonte", "Fonte verificata (software, discussione, pagina):", parent=self.root)
        if not fonte or not fonte.strip():
            return
        f = BASE / "conoscenza_vs" / "riferimenti_originali.csv"
        f.parent.mkdir(exist_ok=True)
        campi = ["ID", "RUOTA", "DATA", "DIM", "TERNA", "VS_ORIGINALE", "STATO", "FONTE", "ESTRAZIONE", "NOTE"]
        righe = self.riferimenti()
        righe.append(dict(ID=datetime.now().strftime("%Y%m%d%H%M%S"), RUOTA=p["ruote"][0], DATA=p["data"], DIM=p["dims"][0],
                          TERNA=t, VS_ORIGINALE=vs, STATO="CONFERMATO", FONTE=fonte.strip(), ESTRAZIONE="INCLUSA", NOTE=""))
        with f.open("w", encoding="utf-8-sig", newline="") as out:
            wr = csv.DictWriter(out, fieldnames=campi, delimiter=";", extrasaction="ignore")
            wr.writeheader()
            wr.writerows(righe)
        self.scrivi(f"\nRiferimento registrato: {p['ruote'][0]} {p['data']} {t} V.S. {vs:g}. Totale: {len(righe)}.", "primo")
        self.salvato = False

    def esegui(self, args):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen([sys.executable] + [str(a) for a in args], cwd=BASE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     encoding="utf-8", errors="replace",
                                     env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=flags)
        if self.stop.is_set():
            self.proc.kill()
        out = self.proc.communicate()[0]
        if self.stop.is_set():
            raise Interrotto
        return self.proc.returncode, out

    def classifica(self, p, ruota, dim):
        st = p["arch"].stat()
        chiave = (str(p["arch"]), st.st_mtime_ns, st.st_size, p["data"], p["escludi"], ruota, dim)
        if chiave not in self.cache:
            cartella = Path(tempfile.mkdtemp(dir=self.tmp))
            args = [BASE / "emulatore_timeline.py", "--archivio", p["arch"], "--data", p["data"],
                    "--ruote", ruota, "--dim", dim, "--output", cartella]
            if p["escludi"]:
                args.append("--escludi-data")
            codice, out = self.esegui(args)
            data = datetime.strptime(p["data"], "%d/%m/%Y").strftime("%Y%m%d")
            path = cartella / f"{ruota}_{data}_DIM{dim:02d}_classifica.csv"
            if codice or not path.is_file():
                errori = [r for r in out.splitlines() if "ERRORE" in r]
                raise RuntimeError("\n".join(errori[:3]) or out[-600:])
            self.cache[chiave] = path
        return self.cache[chiave]

    def lavoro(self, modo, p):
        q = self.q
        scrivi = lambda s="", t=None, ambo=None: q.put(("riga", s, t, ambo))
        try:
            titoli = dict(calcola="CALCOLO CLASSIFICHE", completa="CLASSIFICA COMPLETA",
                          studio="STUDIO DIM06 / DIM07", cerca="RICERCA TERNA " + p["terna"],
                          top10="TOP 10 (%s)" % ("V.S. più alti, decrescente" if p["ordine"] == "alti" else "V.S. più bassi, crescente"))
            scrivi()
            scrivi("═" * 78, "titolo")
            scrivi(f"  {titoli[modo]}  |  data {p['data']}  |  estrazione della data {'ESCLUSA' if p['escludi'] else 'INCLUSA'}", "titolo")
            scrivi(f"  Archivio: {p['arch'].name}", "info")
            scrivi("═" * 78, "titolo")
            fatte, n, migliori = [], 0, []
            for w in p["ruote"]:
                for d in p["dims"]:
                    if self.stop.is_set():
                        raise Interrotto
                    q.put(("stato", f"Elaboro {NOMI[w]} DIM{d:02d}..."))
                    try:
                        path = self.classifica(p, w, d)
                        righe = leggi(path)
                        fatte.append(path)
                        self.mostra(scrivi, modo, p, w, d, righe, migliori)
                    except (RuntimeError, OSError, ValueError, KeyError) as e:
                        scrivi(f"\n{NOMI[w]} DIM{d:02d} - ERRORE: {e}", "errore")
                    n += 1
                    q.put(("progresso", n))
            if modo == "calcola" and migliori:
                scrivi()
                scrivi(f"{'RUOTA':<11}{'DIM':<6}{'MIGLIORE TERNA':<17}{'V.S.':>6}{'EVENTI':>10}   AMBO BASE", "testa")
                top = max(numero(r["VS_EMULATO"]) for _, _, r, _ in migliori)
                for w, d, r, ambo in migliori:
                    scrivi(f"{NOMI[w]:<11}{d:<6}{r['terna']:<17}{r['VS_EMULATO']:>6}{r['EMU_EVENTI']:>10}   {'-'.join(ambo)}",
                           "primo" if numero(r["VS_EMULATO"]) == top else None)
            if modo == "studio" and fatte:
                self.studio(scrivi, fatte)
            scrivi(f"\nFine: {len(fatte)} classifiche su {n}.", "info")
            q.put(("fine", "Completato"))
        except Interrotto:
            scrivi("\nElaborazione interrotta.", "errore")
            q.put(("fine", "Interrotto"))
        except Exception as e:
            scrivi(f"\nERRORE: {e}", "errore")
            q.put(("fine", "Errore"))

    def mostra(self, scrivi, modo, p, w, d, righe, migliori):
        per_vs = sorted(righe, key=lambda r: (-numero(r["VS_EMULATO"]), r["terna"]))
        if modo == "calcola":
            migliori.append((w, d, per_vs[0], ambo_base(per_vs)[0]))
            scrivi(f"{NOMI[w]:<11} DIM{d:02d}  calcolate {len(righe)} terne", "info")
            return
        if modo == "studio":
            return
        if modo == "top10":
            if p["ordine"] == "bassi":
                scelte = sorted(righe, key=lambda r: (numero(r["VS_EMULATO"]), r["terna"]))[:10]
            else:
                scelte = per_vs[:10]
        elif modo == "completa":
            scelte = sorted(righe, key=lambda r: (numero(r["VS_EMULATO"]), r["terna"]))
        else:
            scelte = [r for r in righe if r["terna"] == p["terna"]]
        scrivi()
        scrivi(f"── {NOMI[w].upper()}  DIM{d:02d} " + "─" * 55, "sezione")
        if not scelte:
            scrivi(f"   La terna {p['terna']} non è fra le {len(righe)} terne analizzate.", "info")
            return
        # con "V.S. più BASSO" terna principale e ambo si ricavano dalle terne basse
        bassi = modo == "top10" and p["ordine"] == "bassi"
        rif = scelte if modo == "top10" else per_vs
        ambo, volte, totale = ambo_base(rif)
        scrivi(f"   TERNA PRINCIPALE {rif[0]['terna']}   ►  AMBO BASE {'-'.join(ambo)}"
               f"  (in {volte} delle {totale} terne con V.S. più {'BASSO' if bassi else 'ALTO'})", "ambo")
        tabella(scrivi, scelte, rif[0]["terna"], ambo)

    def studio(self, scrivi, fatte):
        cartella = Path(tempfile.mkdtemp(dir=self.tmp))
        for f in fatte:
            shutil.copy(f, cartella / f.name)
        codice, out = self.esegui([BASE / "studio_timeline.py", cartella])
        if codice:
            raise RuntimeError(out[-600:])
        scrivi()
        for riga in out.splitlines():
            if not riga.startswith("Studio salvato"):
                scrivi(riga)
        for nome, titolo in (("riepilogo_ruote", "RIEPILOGO PER RUOTA"), ("massimi_globali", "MASSIMI GLOBALI"),
                             ("confronto_dim", "CONFRONTO DIM06 / DIM07"), ("terne_concordanti", "TERNE CONCORDANTI")):
            f = cartella / "studio" / (nome + ".csv")
            if not f.is_file():
                continue
            righe = leggi(f)
            col = [c for c in righe[0] if c != "DATA"]
            largh = [max(len(c), *(len(r[c]) for r in righe)) + 2 for c in col]
            scrivi()
            scrivi("── " + titolo + " " + "─" * 50, "sezione")
            scrivi("".join(c.ljust(n) for c, n in zip(col, largh)), "testa")
            for r in righe:
                scrivi("".join(r[c].ljust(n) for c, n in zip(col, largh)))


    def apri_r422_gui(self):
        """Mostra R422 nella scheda integrata della finestra principale."""
        self.schede.select(self.vista_r422)
        self.vista_r422.ruota.set(next((r for r, v in self.ruote.items() if v.get()), "BA"))
        self.vista_r422.dim.set("7" if self.dim.get() == "entrambe" else self.dim.get())

    def apri_r426_gui(self):
        """Mostra l’audit incrociato R426 nella scheda integrata."""
        self.schede.select(self.vista_r426)

    def apri_lab_r3(self):
        """Apre il confronto sulle 11 ruote con archivio e data di questa finestra."""
        script = BASE / "timeline_lab_r3_grafico.py"
        if not script.exists():
            messagebox.showerror("LAB R3", f"File mancante: {script.name}\nCopialo in {BASE}")
            return
        subprocess.Popen([sys.executable, str(script), "--archivio", self.archivio.get().strip(),
                          "--data", self.data.get().strip(), "--backtest", "30"], cwd=BASE)

    def interrompi(self):
        self.stop.set()
        if self.proc and self.proc.poll() is None:
            self.proc.kill()

    def poll(self):
        try:
            for _ in range(2000):
                m = self.q.get_nowait()
                if m[0] == "riga":
                    self.scrivi(*m[1:])
                    self.salvato = False
                elif m[0] == "vista":
                    self.vista.finale(*m[1:])
                    self.schede.select(0)
                elif m[0] == "vverifica":
                    self.vista.verifica(*m[1:])
                    self.schede.select(0)
                elif m[0] == "stato":
                    self.stato.configure(text=m[1])
                elif m[0] == "aggiorna":
                    self.concludi_aggiornamento(*m[1:])
                elif m[0] == "massimo":
                    self.barra_prog.configure(maximum=m[1])
                elif m[0] == "regola":
                    self.regola.set(m[1])
                elif m[0] == "progresso":
                    self.barra_prog.configure(value=m[1])
                else:
                    self.stato.configure(text=m[1])
                    self.blocca(False)
        except queue.Empty:
            pass
        self.root.after(60, self.poll)

    # ---------- file ----------
    def apri_risultati(self):
        p=self.ultimo_congiunto
        if not p or not Path(p).is_dir():
            messagebox.showinfo('Risultati','Esegui prima BACKTEST CONVERGENZA.'); return
        if sys.platform=='win32': os.startfile(str(Path(p).resolve()))
        elif sys.platform=='darwin': subprocess.Popen(['open',str(p)])
        else: subprocess.Popen(['xdg-open',str(p)])

    def apri_csv(self):
        self.schede.select(1)
        p = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not p:
            return
        try:
            with open(p, encoding="utf-8-sig", newline="") as f:
                righe = list(csv.reader(f, delimiter=";"))
            largh = [0] * max(map(len, righe))
            for r in righe:
                for i, v in enumerate(r):
                    largh[i] = max(largh[i], len(v))
        except (OSError, ValueError, csv.Error) as e:
            messagebox.showerror("CSV", str(e))
            return
        self.scrivi(f"\n── {Path(p).name} " + "─" * 40, "sezione")
        for n, r in enumerate(righe):
            self.scrivi("  ".join(v.ljust(largh[i]) for i, v in enumerate(r)), "testa" if n == 0 else None)
        self.salvato = False

    def salva(self):
        nome = "TIMELINE_" + datetime.now().strftime("%Y%m%d_%H%M") + ".txt"
        p = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=nome, filetypes=[("Testo", "*.txt")])
        if not p:
            return False
        try:
            Path(p).write_text(self.testo.get("1.0", "end-1c"), encoding="utf-8-sig")
            extra = ""
            if self.ultimo_r408 and self.ultimo_r408.exists():
                dest_r=Path(p).with_name(Path(p).stem+"_R408")
                shutil.copytree(self.ultimo_r408,dest_r,dirs_exist_ok=True)
                extra += f"\nDati R408 copiati in: {dest_r}"
            if self.ultimo_backtest and self.ultimo_backtest.exists():
                dest_bt=Path(p).with_name(Path(p).stem+"_BACKTEST")
                dest_bt.mkdir(exist_ok=True)
                for name in ("EQ_BACKTEST.csv","EQ_BACKTEST.json","EQ_BACKTEST_ERRORI.csv"):
                    src=self.ultimo_backtest/name
                    if src.exists(): shutil.copy2(src,dest_bt/name)
                extra += f"\nBacktest copiato in: {dest_bt}"
            if self.ultimo_congiunto and self.ultimo_congiunto.exists():
                dest_cv=Path(p).with_name(Path(p).stem+"_CONVERGENZA")
                dest_cv.mkdir(exist_ok=True)
                for name in ("CONGIUNTO.csv","CONGIUNTO_AC_R14.csv","CONGIUNTO_AC_CLASSIFICHE.csv","CONGIUNTO.json","CONGIUNTO_ERRORI.csv","CONGIUNTO_SIMMETRICI.csv"):
                    src=self.ultimo_congiunto/name
                    if src.exists(): shutil.copy2(src,dest_cv/name)
                extra += f"\nConvergenza copiata in: {dest_cv}"
            if self.csv_extra.get() and self.cache:
                dest = Path(p).with_name(Path(p).stem + "_CSV")
                dest.mkdir(exist_ok=True)
                for chiave, f in self.cache.items():
                    modo = "ESCLUSA" if chiave[4] else "INCLUSA"
                    shutil.copy(f, dest / f"{f.stem}_{modo}.csv")
                extra += f"\nCSV copiati in: {dest}"
        except OSError as e:
            messagebox.showerror("Salvataggio", str(e))
            return False
        self.salvato = True
        messagebox.showinfo("Salvataggio", f"File salvato:\n{p}{extra}")
        return True

    def copia(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.testo.get("1.0", "end-1c"))
        self.stato.configure(text="Testo copiato")

    def pulisci(self):
        if self.salvato or messagebox.askyesno("Pulisci", "I risultati non sono salvati. Cancellare?"):
            self.testo.delete("1.0", "end")
            self.salvato = True

    def chiudi(self):
        if not self.salvato:
            r = messagebox.askyesnocancel("Uscita", "Salvare i risultati prima di uscire?")
            if r is None or (r and not self.salva()):
                return
        self.interrompi()
        shutil.rmtree(self.tmp, ignore_errors=True)
        self.root.destroy()


def registro_globale(data, regola, ruota, s, n_ruote):
    """Una sola scelta per data e regola: la prima registrata non viene riscritta."""
    f = BASE / "registro_esiti_globali.csv"
    righe = leggi(f) if f.is_file() else []
    if any(r["DATA"] == str(data) and r["REGOLA"] == regola for r in righe):
        return
    righe.append(dict(DATA=str(data), REGOLA=regola, RUOTA=ruota, TERNA=s["terna"], AMBO=s["ambo"],
                      AMBATA=s["estratto"], RUOTE_CONFRONTATE=n_ruote))
    with f.open("w", encoding="utf-8-sig", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(righe[-1]), delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(righe)


def numero(s):
    return float(s.replace(",", "."))


def leggi(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def ambo_base(ordinate):
    """Coppia della terna principale più ripetuta nelle prime 10 (a parità, V.S. totale)."""
    prime = ordinate[:10]

    def peso(coppia):
        con = [r for r in prime if set(coppia) <= set(r["terna"].split("-"))]
        return len(con), sum(numero(r["VS_EMULATO"]) for r in con)

    scelta = max(combinations(ordinate[0]["terna"].split("-"), 2), key=peso)
    return scelta, peso(scelta)[0], len(prime)


def tabella(scrivi, righe, migliore, ambo):
    scrivi(f"{'N.':>4}  {'TERNA':<10}{'V.S.':>6}{'RANGO':>7}{'SPAZ.':>8}{'TEMP.':>8}{'PESO':>8}{'RANGHI':>8}{'EVENTI':>8}", "testa")
    for i, r in enumerate(righe, 1):
        scrivi(f"{i:>4}  {r['terna']:<10}{r['VS_EMULATO']:>6}{r['POS_EMU']:>7}{r['EMU_SPAZIALE']:>8}{r['EMU_TEMPORALE']:>8}"
               f"{r['EMU_PESO']:>8}{r['EMU_RANGHI']:>8}{r['EMU_EVENTI']:>8}", "primo" if r["terna"] == migliore else None,
               ambo if set(ambo) <= set(r["terna"].split("-")) else None)


def avvia():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (OSError, AttributeError):
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    avvia()
