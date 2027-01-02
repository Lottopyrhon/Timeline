# -*- coding: utf-8 -*-
"""Finestra grafica per R422; non modifica il motore R408."""
import argparse
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

BASE = Path(__file__).resolve().parent
RUOTE = ["BA", "CA", "FI", "GE", "MI", "NA", "PA", "RO", "TO", "VE", "NZ"]

class R422Window:
    def __init__(self, root, archivio, data):
        self.root = root
        root.title("TIMELINE - Classificatore R422 Ensemble")
        root.geometry("900x650")
        root.minsize(720, 500)
        self.archivio = tk.StringVar(value=archivio)
        self.data = tk.StringVar(value=data)
        self.ruota = tk.StringVar(value="BA")
        self.dim = tk.StringVar(value="7")
        self.stato = tk.StringVar(value="Pronto")
        self.proc = None
        self.build()

    def build(self):
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill="x")
        ttk.Label(top, text="Archivio estrazioni").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.archivio, width=70).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(top, text="Sfoglia", command=self.browse).grid(row=0, column=2)
        ttk.Label(top, text="Data (GG/MM/AAAA)").grid(row=1, column=0, sticky="w", pady=8)
        ttk.Entry(top, textvariable=self.data, width=16).grid(row=1, column=1, sticky="w", padx=6)
        ttk.Label(top, text="Ruota").grid(row=2, column=0, sticky="w")
        ttk.Combobox(top, textvariable=self.ruota, values=RUOTE, state="readonly", width=10).grid(row=2, column=1, sticky="w", padx=6)
        ttk.Label(top, text="Dimensione").grid(row=3, column=0, sticky="w", pady=8)
        ttk.Radiobutton(top, text="DIM 6", variable=self.dim, value="6").grid(row=3, column=1, sticky="w", padx=6)
        ttk.Radiobutton(top, text="DIM 7", variable=self.dim, value="7").grid(row=3, column=1, sticky="w", padx=90)
        ttk.Label(top, text="Ordine crescente del punteggio Ensemble: posizione 1 = punteggio previsto più basso. Non è ordinamento per contrazione né V.S. originale.", foreground="#245b42", wraplength=760).grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 2))
        top.columnconfigure(1, weight=1)

        actions = ttk.Frame(self.root, padding=(12, 0, 12, 8))
        actions.pack(fill="x")
        self.run_btn = ttk.Button(actions, text="CALCOLA CLASSIFICA R422", command=self.run)
        self.run_btn.pack(side="left")
        ttk.Button(actions, text="Apri CSV", command=self.open_csv).pack(side="left", padx=8)
        ttk.Label(actions, textvariable=self.stato).pack(side="right")

        self.output = tk.Text(self.root, wrap="none", font=("Consolas", 10))
        self.output.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.csv_path = BASE / "R422_CLASSIFICA_ENSEMBLE.csv"

    def browse(self):
        p = filedialog.askopenfilename(filetypes=[("Archivio TXT", "*.txt"), ("Tutti i file", "*.*")])
        if p:
            self.archivio.set(p)

    def write(self, text):
        self.root.after(0, lambda: (self.output.insert("end", text), self.output.see("end")))

    def run(self):
        arch = Path(self.archivio.get().strip())
        script = BASE / "R422_CLASSIFICATORE_ENSEMBLE.py"
        if not arch.is_file():
            messagebox.showerror("R422", "Seleziona un archivio esistente.")
            return
        if not script.is_file():
            messagebox.showerror("R422", "Manca R422_CLASSIFICATORE_ENSEMBLE.py nella cartella.")
            return
        try:
            from datetime import datetime
            datetime.strptime(self.data.get().strip(), "%d/%m/%Y")
        except ValueError:
            messagebox.showerror("R422", "Data non valida. Usa GG/MM/AAAA.")
            return
        self.output.delete("1.0", "end")
        self.run_btn.configure(state="disabled")
        self.stato.set("Elaborazione in corso...")
        self.csv_path = BASE / f"R422_{self.ruota.get()}_DIM{self.dim.get()}_{self.data.get().replace('/', '-')}.csv"
        cmd = [sys.executable, str(script), str(arch), "--ruota", self.ruota.get(),
               "--data", self.data.get(), "--dim", self.dim.get(), "--output", str(self.csv_path)]
        threading.Thread(target=self.worker, args=(cmd,), daemon=True).start()

    def worker(self, cmd):
        try:
            p = subprocess.run(cmd, cwd=BASE, capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.write(p.stdout)
            if p.stderr:
                self.write("\nMESSAGGI / ERRORI:\n" + p.stderr)
            status = "Completato" if p.returncode == 0 else f"Errore (codice {p.returncode})"
        except Exception as e:
            status = "Errore"
            self.write(str(e) + "\n")
        self.root.after(0, lambda: (self.run_btn.configure(state="normal"), self.stato.set(status)))

    def open_csv(self):
        if not self.csv_path.is_file():
            messagebox.showinfo("R422", "Prima esegui una classifica.")
            return
        try:
            import os
            os.startfile(str(self.csv_path))
        except Exception as e:
            messagebox.showerror("R422", str(e))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archivio", default=str(BASE / "Estrazionales lotto.txt"))
    ap.add_argument("--data", default="24/12/2026")
    args = ap.parse_args()
    root = tk.Tk()
    R422Window(root, args.archivio, args.data)
    root.mainloop()

if __name__ == "__main__":
    main()
