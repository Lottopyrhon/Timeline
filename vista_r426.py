# -*- coding: utf-8 -*-
"""Scheda GUI per l'audit incrociato R426."""
import json
import subprocess
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

BASE = Path(__file__).resolve().parent


class VistaR426(ttk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.input_path = tk.StringVar(value=str(BASE / "R425_DATI_RIBALTAMENTO_31122026.csv"))
        self.status = tk.StringVar(value="Pronto")
        self._build()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="File dati incrocio").pack(side="left")
        ttk.Entry(top, textvariable=self.input_path, width=62).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(top, text="SFOGLIA", command=self.browse).pack(side="left", padx=3)
        ttk.Button(top, text="ESEGUI R426", command=self.run).pack(side="left", padx=3)
        ttk.Label(self, textvariable=self.status).pack(anchor="w", padx=12, pady=(0, 6))

        self.summary = tk.Text(self, height=10, wrap="word", font=("Segoe UI", 10), relief="solid", bd=1)
        self.summary.pack(fill="x", padx=10, pady=(0, 8))
        self.summary.insert("1.0", "R426 confronta V.S. di ruota e V.S. tutte con la preferenza finale.\n"
                                  "I campi mancanti restano mancanti: non vengono stimati.\n"
                                  "Il risultato è diagnostico e non modifica il classificatore R422.")
        self.summary.configure(state="disabled")

        cols = ("preferita", "preferenza", "ruota_vs_minore", "vs_minore", "vs_altra")
        self.table = ttk.Treeview(self, columns=cols, show="headings", height=12)
        labels = {"preferita": "Ruota preferita", "preferenza": "Posizione", "ruota_vs_minore": "Ruota con V.S. minore",
                  "vs_minore": "V.S. minore", "vs_altra": "V.S. ruota preferita"}
        widths = {"preferita": 140, "preferenza": 100, "ruota_vs_minore": 190, "vs_minore": 140, "vs_altra": 170}
        for col in cols:
            self.table.heading(col, text=labels[col])
            self.table.column(col, width=widths[col], anchor="center")
        self.table.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def browse(self):
        path = filedialog.askopenfilename(
            title="Seleziona dati R425",
            filetypes=[("CSV", "*.csv"), ("Tutti i file", "*.*")]
        )
        if path:
            self.input_path.set(path)

    def run(self):
        source = Path(self.input_path.get().strip())
        script = BASE / "R426_AUDIT_INCROCIO.py"
        if not source.is_file():
            messagebox.showerror("R426", f"File dati non trovato:\n{source}")
            return
        if not script.is_file():
            messagebox.showerror("R426", "Manca R426_AUDIT_INCROCIO.py nella cartella Timeline.")
            return
        self.status.set("Audit in corso...")
        for item in self.table.get_children():
            self.table.delete(item)
        threading.Thread(target=self._worker, args=(script, source), daemon=True).start()

    def _worker(self, script, source):
        try:
            proc = subprocess.run(
                [sys.executable, str(script), str(source)],
                cwd=BASE, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            if proc.returncode:
                raise RuntimeError((proc.stderr or proc.stdout or "Errore R426")[-4000:])
            report_path = BASE / "R426_RAPPORTO_INCROCIO.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.after(0, lambda: self._show(report))
        except Exception as exc:
            self.after(0, lambda msg=str(exc): self._error(msg))

    @staticmethod
    def _fmt(value):
        return "n.d." if value is None else f"{value:.1%}"

    def _show(self, report):
        lines = [
            f"Data file: {report.get('file_input', '')}",
            f"Righe: {report.get('righe', 0)} | Ruote duplicate: {len(report.get('ruote_duplicate', []))}",
        ]
        for key, title in (("vs_ruota_preferenza", "V.S. DI RUOTA vs PREFERENZA"),
                           ("vs_tutte_preferenza", "V.S. TUTTE vs PREFERENZA")):
            item = report.get("confronti", {}).get(key, {})
            lines.append(
                f"{title}: ruote utilizzabili {item.get('ruote_utilizzabili', 0)} | "
                f"coppie {item.get('coppie_decisive', 0)} | concordanti {item.get('concordanti', 0)} | "
                f"discordanti {item.get('discordanti', 0)} | accordo {self._fmt(item.get('accordo'))}"
            )
        missing = report.get("campi_mancanti", {})
        lines.append("Valori mancanti — V.S. ruota: " + (", ".join(missing.get("vs_ruota", [])) or "nessuno"))
        lines.append("Valutazione: " + report.get("valutazione", ""))
        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", "\n".join(lines))
        self.summary.configure(state="disabled")

        details = report.get("confronti", {}).get("vs_tutte_preferenza", {}).get("discordanze", [])
        details += report.get("confronti", {}).get("vs_ruota_preferenza", {}).get("discordanze", [])
        for d in details:
            self.table.insert("", "end", values=(
                d.get("preferita", ""), d.get("preferenza", ""),
                d.get("ruota_con_vs_minore", ""), d.get("vs_minore", ""), d.get("vs_altra", "")
            ))
        self.status.set("Completato — rapporto R426 aggiornato")

    def _error(self, message):
        self.status.set("Errore")
        messagebox.showerror("R426", message)
