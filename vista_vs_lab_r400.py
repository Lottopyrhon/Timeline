
"""Finestra separata: conserva grafica e logica R399."""
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from threading import Thread
from datetime import datetime
import vs_lab_r400 as lab

def apri(app):
    win=tk.Toplevel(app.root)
    win.title("Laboratorio V.S. | DIM06–07 | R404 UI")
    win.geometry("1050x820")
    win.minsize(850, 700)
    win.configure(bg="#eef1ff")
    head=tk.Label(win,text="LABORATORIO V.S. ORIGINALE • R404 UI",
                  bg="#6c4cf1",fg="white",font=("Segoe UI",18,"bold"),padx=15,pady=14)
    head.pack(fill="x")
    tk.Label(win,text="Formula candidata, non certificata. Inserire componenti originali verificate.",
             bg="#eef1ff",fg="#1f2344").pack(anchor="w",padx=16,pady=8)
    panel=tk.Frame(win,bg="#ffffff",padx=12,pady=10); panel.pack(fill="x",padx=16)
    dim=tk.StringVar(value=app.dim.get() if app.dim.get() in ("6","7") else "7")
    sincronizza={"attiva":True}
    stato_dim=tk.StringVar(value="DIM06: inserire dati verificati oppure caricare un caso.")
    fields={}
    specs=[("S","Spaziali S1–S6","4 11 18 26 33 141"),
           ("T","Temporali T1–T6","8 19 29 40 50 235"),
           ("E","Eventi N1 N2 N3 (somme)","76 62 69"),
           ("PR","Peso ruota","720"),("PT","Peso tutte","82"),
           ("ref1","V.S. riferimento dettaglio","2136"),("ref2","V.S. riferimento classifica","199")]
    ttk.Label(panel,text="Dimensione").grid(row=0,column=0,sticky="w")
    ttk.Combobox(panel,textvariable=dim,values=("6","7"),state="readonly",width=8).grid(row=0,column=1,sticky="w")
    for i,(k,label,default) in enumerate(specs,1):
        ttk.Label(panel,text=label).grid(row=i,column=0,sticky="w",pady=3)
        v=tk.StringVar(value="");fields[k]=v
        ttk.Entry(panel,textvariable=v,width=42).grid(row=i,column=1,sticky="ew",pady=3)
    ttk.Label(panel,textvariable=stato_dim,foreground="#6c4cf1").grid(row=8,column=0,columnspan=2,sticky="w",pady=4)
    panel.columnconfigure(1,weight=1)
    # Azione principale separata: non può essere tagliata dalla riga orizzontale.
    action_bar=tk.Frame(win,bg="#eef1ff")
    action_bar.pack(fill="x",padx=16,pady=(8,2))
    general_button=tk.Button(action_bar,text="DIAGNOSTICA GENERALE ASU — MULTIRUOTA",bg="#6c4cf1",fg="white",font=("Segoe UI",11,"bold"),relief="flat",padx=10,pady=9)
    general_button.pack(fill="x")
    out=tk.Text(win,height=18,bg="#171a33",fg="#e8eaff",font=("Consolas",11),wrap="word")
    out.pack(fill="both",expand=True,padx=16,pady=10)
    def show(s):
        out.delete("1.0","end");out.insert("end",s)
    def cambio_dim(*_):
        for v in fields.values(): v.set("")
        stato_dim.set(f"DIM{int(dim.get()):02d}: campi azzerati. Inserire dati verificati; nessun caso caricato automaticamente.")
        show(f"Dimensione selezionata: DIM{int(dim.get()):02d}\\nCampi azzerati per evitare il riuso dei valori della dimensione precedente.\\nPer Roma DIM07 usare CASO ROMA; per dati archivio usare le funzioni dedicate.")
    def aggiorna_principale(*_):
        if not sincronizza["attiva"]: return
        scelta=app.dim.get()
        if scelta in ("6","7") and scelta!=dim.get(): dim.set(scelta)
        elif scelta=="entrambe":
            stato_dim.set("Selezione principale: entrambe. Il laboratorio manuale usa una dimensione per volta; diagnostica generale usa entrambe.")
    def aggiorna_laboratorio(*_):
        if sincronizza["attiva"] and app.dim.get() in ("6","7") and app.dim.get()!=dim.get(): app.dim.set(dim.get())
    dim.trace_add("write",cambio_dim)
    dim.trace_add("write",aggiorna_laboratorio)
    trace_id=app.dim.trace_add("write",aggiorna_principale)
    win.bind("<Destroy>",lambda e: app.dim.trace_remove("write",trace_id) if e.widget is win else None)
    aggiorna_principale()
    def seq(k):
        return tuple(map(int,fields[k].get().replace(","," ").split()))
    def opt(k):
        v=fields[k].get().strip()
        return int(v) if v else None
    def run():
        try:
            c=lab.Components(int(dim.get()),seq("S"),seq("T"),seq("E"),opt("PR"),opt("PT"))
            targets=[(k,opt(k)) for k in ("ref1","ref2") if opt(k) is not None]
            show(lab.report(c,targets))
        except Exception as e: messagebox.showerror("V.S.",str(e),parent=win)
    def fixture():
        dim.set("7")
        for k,v in zip(("S","T","E","PR","PT","ref1","ref2"),
                       ("4 11 18 26 33 141","8 19 29 40 50 235","76 62 69","720","82","2136","199")):
            fields[k].set(v)
        run()
    def benchmark():
        path=app.archivio.get().strip()
        if not Path(path).is_file():
            messagebox.showerror("Archivio","Selezionare un archivio locale valido.",parent=win);return
        for b in buttons:b.configure(state="disabled")
        show("Benchmark archivio in corso…")
        def job():
            try: result=lab.benchmark_archive(path)
            except Exception as e: result="Errore: "+str(e)
            def done():
                if win.winfo_exists():
                    show(result)
                    for b in buttons:b.configure(state="normal")
            app.root.after(0,done)
        Thread(target=job,daemon=True).start()
    def confronto_mattia():
        from laboratorio_mattia_r403 import run
        path=app.archivio.get().strip()
        dimensione=int(dim.get())
        if app.dim.get() in ("6","7") and app.dim.get()!=dim.get():
            messagebox.showerror("Dimensione", "Il laboratorio e la selezione principale devono coincidere.", parent=win);return
        for b in buttons:b.configure(state="disabled")
        show(f"Confronto Mattia 40 terne — DIM{dimensione:02d} in corso…")
        def job():
            try: result=run(path, dimensione=dimensione)
            except Exception as e: result="Errore R404 UI: "+str(e)
            def done():
                if win.winfo_exists():
                    show(result)
                    for b in buttons:b.configure(state="normal")
            app.root.after(0,done)
        Thread(target=job,daemon=True).start()
    def generale():
        from diagnostica_asu_r402 import esegui, salva
        from tkinter import filedialog
        path=app.archivio.get().strip(); day=app.data.get().strip()
        wheels=[k for k,v in app.ruote.items() if v.get()]
        dims=[6,7] if app.dim.get()=="entrambe" else [int(app.dim.get())]
        if not wheels:
            messagebox.showerror("R402","Selezionare almeno una ruota.",parent=win);return
        for b in buttons:b.configure(state="disabled")
        show("Diagnostica multiruota in corso…")
        def job():
            try: result=esegui(path,day,wheels,dims)
            except Exception as e:
                def fail(err=str(e)):
                    if win.winfo_exists():
                        show("Errore: "+err)
                        for b in buttons:b.configure(state="normal")
                app.root.after(0,fail);return
            def done():
                if not win.winfo_exists():return
                show(result[0])
                for b in buttons:b.configure(state="normal")
                dest=filedialog.asksaveasfilename(parent=win,defaultextension=".csv",filetypes=[("CSV","*.csv")])
                if dest:
                    try: salva(dest,result[1])
                    except Exception as e: messagebox.showerror("CSV",str(e),parent=win)
            app.root.after(0,done)
        Thread(target=job,daemon=True).start()
    bar=tk.Frame(win,bg="#eef1ff");bar.pack(fill="x",padx=16,pady=8)
    general_button.configure(command=generale)
    buttons=[general_button]
    for label,cmd in (("CALCOLA FORMULE",run),("CASO ROMA",fixture),("VERIFICA ARCHIVIO",benchmark),("CONFRONTO MATTIA 40",confronto_mattia)):
        b=tk.Button(bar,text=label,command=cmd,bg="#6c4cf1",fg="white",relief="flat",padx=10,pady=7)
        b.pack(side="left",padx=4);buttons.append(b)
    cambio_dim()
