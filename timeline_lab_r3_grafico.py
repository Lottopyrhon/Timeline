"""TIMELINE LAB R3 - interfaccia grafica per il motore multi-ruota esistente.

Avvia timeline_lab_r3_multiruota.py senza modificarlo.
Python 3.10+; solo librerie standard.
Collocare questo file nella stessa cartella del motore e dell'archivio.
"""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

BASE = Path(__file__).resolve().parent
MOTORE_DEFAULT = BASE / "timeline_lab_r3_multiruota.py"
ARCHIVIO_DEFAULT = BASE / "Estrazionales lotto.txt"
RISULTATI = BASE / "RISULTATI_LAB_R3"


class TimelineLabGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TIMELINE LAB R3 - Multi-ruota")
        self.geometry("980x700")
        self.minsize(760, 540)
        self.process = None
        self.events = queue.Queue()
        self.worker = None

        self.motore = tk.StringVar(value=str(MOTORE_DEFAULT))
        self.archivio = tk.StringVar(value=str(ARCHIVIO_DEFAULT))
        self.data = tk.StringVar(value="24/12/2026")
        self.ultime = tk.StringVar(value="1")
        self.colpi = tk.StringVar(value="3")
        self.stato = tk.StringVar(value="Pronto")

        self._build()
        self.after(120, self._poll)

    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="TIMELINE LAB R3", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(root, text="Interfaccia per il motore multi-ruota esistente. Elaborazione sperimentale; non calcola il V.S. originale.",
                  wraplength=900).pack(anchor="w", pady=(2, 12))

        files = ttk.LabelFrame(root, text="File", padding=10)
        files.pack(fill="x", pady=4)
        self._file_row(files, "Archivio estrazioni", self.archivio, self._browse_archive)
        self._file_row(files, "Motore Python", self.motore, self._browse_engine)

        params = ttk.LabelFrame(root, text="Parametri di elaborazione", padding=10)
        params.pack(fill="x", pady=8)
        for col, (label, var, width) in enumerate([
            ("Data di riferimento", self.data, 16),
            ("Ultime finestre", self.ultime, 8),
            ("Colpi", self.colpi, 8),
        ]):
            cell = ttk.Frame(params)
            cell.grid(row=0, column=col, sticky="w", padx=(0, 18))
            ttk.Label(cell, text=label).pack(anchor="w")
            ttk.Entry(cell, textvariable=var, width=width).pack(anchor="w", pady=(3, 0))

        actions = ttk.Frame(root)
        actions.pack(fill="x", pady=6)
        self.start_btn = ttk.Button(actions, text="AVVIA ANALISI", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(actions, text="INTERROMPI", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=8)
        ttk.Button(actions, text="Apri risultati", command=self.open_results).pack(side="left")
        ttk.Button(actions, text="Pulisci log", command=self.clear_log).pack(side="left", padx=8)

        logframe = ttk.LabelFrame(root, text="Log e risultati del motore", padding=8)
        logframe.pack(fill="both", expand=True, pady=(6, 4))
        self.log = tk.Text(logframe, wrap="none", font=("Consolas", 9), height=20)
        ybar = ttk.Scrollbar(logframe, orient="vertical", command=self.log.yview)
        xbar = ttk.Scrollbar(logframe, orient="horizontal", command=self.log.xview)
        self.log.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        logframe.rowconfigure(0, weight=1)
        logframe.columnconfigure(0, weight=1)

        foot = ttk.Frame(root)
        foot.pack(fill="x", pady=(6, 0))
        ttk.Label(foot, textvariable=self.stato).pack(side="left")
        ttk.Label(foot, text="R3 - non modifica R408", foreground="#555").pack(side="right")

    def _file_row(self, parent, label, variable, command):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, width=20).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="Sfoglia…", command=command).pack(side="left")

    def _browse_archive(self):
        path = filedialog.askopenfilename(title="Seleziona archivio estrazioni",
            filetypes=[("File di testo", "*.txt"), ("Tutti i file", "*.*")])
        if path:
            self.archivio.set(path)

    def _browse_engine(self):
        path = filedialog.askopenfilename(title="Seleziona motore multi-ruota",
            filetypes=[("File Python", "*.py"), ("Tutti i file", "*.*")])
        if path:
            self.motore.set(path)

    def _write(self, value):
        self.log.insert("end", value)
        self.log.see("end")

    def start(self):
        if self.process and self.process.poll() is None:
            messagebox.showwarning("Analisi in corso", "È già in corso un'elaborazione.")
            return
        engine = Path(self.motore.get().strip())
        archive = Path(self.archivio.get().strip())
        if not engine.is_file():
            messagebox.showerror("Motore non trovato", f"Non trovo il file:\n{engine}")
            return
        if not archive.is_file():
            messagebox.showerror("Archivio non trovato", f"Non trovo il file:\n{archive}")
            return
        try:
            ultime = int(self.ultime.get())
            colpi = int(self.colpi.get())
            if ultime < 1 or colpi < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("Parametri non validi", "Ultime finestre e colpi devono essere interi maggiori di zero.")
            return
        if not self.data.get().strip():
            messagebox.showerror("Data mancante", "Inserisci la data nel formato GG/MM/AAAA.")
            return

        cmd = [sys.executable, str(engine), "--archivio", str(archive),
               "--data", self.data.get().strip(), "--ultime", str(ultime),
               "--colpi", str(colpi)]
        self._write("\n" + "=" * 78 + "\n")
        self._write("COMANDO: " + subprocess.list2cmdline(cmd) + "\n\n")
        self.stato.set("Analisi in corso…")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.worker = threading.Thread(target=self._run_process, args=(cmd, engine.parent), daemon=True)
        self.worker.start()

    def _run_process(self, cmd, cwd):
        try:
            self.process = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in self.process.stdout:
                self.events.put(("line", line))
            code = self.process.wait()
            self.events.put(("done", code))
        except Exception as exc:
            self.events.put(("line", f"\nERRORE AVVIO: {exc}\n"))
            self.events.put(("done", -1))

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line":
                    self._write(value)
                else:
                    self.process = None
                    self.start_btn.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
                    self.stato.set("Completato" if value == 0 else f"Terminato con codice {value}")
                    self._write(f"\n[Fine elaborazione - codice {value}]\n")
        except queue.Empty:
            pass
        self.after(120, self._poll)

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.stato.set("Interruzione richiesta…")

    def open_results(self):
        RISULTATI.mkdir(exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(RISULTATI))
            else:
                subprocess.Popen(["xdg-open", str(RISULTATI)])
        except Exception as exc:
            messagebox.showerror("Apertura cartella", str(exc))

    def clear_log(self):
        self.log.delete("1.0", "end")


if __name__ == "__main__":
    TimelineLabGUI().mainloop()
