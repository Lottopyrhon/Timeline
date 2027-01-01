"""TIMELINE LAB R3 GRAFICO - confronto di terne e ambi sulle 11 ruote.

Python 3.10+, solo libreria standard. Non modifica R408, R1, R2, R3: li importa.
V.S. EMULATO (non ASU). Analisi descrittiva, non previsione.

Finestra:   py timeline_lab_r3_grafico.py
Senza GUI:  py timeline_lab_r3_grafico.py --testo --data 31/12/2026
Backtest:   py timeline_lab_r3_grafico.py --testo --data 31/12/2026 --backtest 30
"""
import argparse, bisect, contextlib, csv, hashlib, io, itertools, json, math, os, queue, sys, threading
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import timeline_r as TR
import timeline_lab_r3_multiruota as M
import timeline_lab_r3_ridotto as R

RUOTE = M.RUOTE
PROFILI = tuple(M.L.PROFILI)
CACHE = BASE / 'cache_r3_grafico'
OUTPUT = BASE / 'RISULTATI_LAB_R3_GRAFICO'
CATEGORIE = ('CONVERGENZA', 'ASIMMETRICA', 'INTERNA', 'ALTRI')
P_AMBO = math.comb(5, 2) / math.comb(90, 2)
MOTORI = ('timeline_r.py', 'timeline_lab_r1.py', 'timeline_lab_r3_multiruota.py',
          'vs_emulatore_v12.py', 'eventi.py', 'eventi_fast_r34.py',
          'integrazione.py', 'dim06_verificata.py')


def fmt(c):
    return '-'.join(f'{n:02d}' for n in c)


def ita(d):
    return d.strftime('%d/%m/%Y')


# ---------------------------------------------------------------- calcolo
def chiave(rows, popolazione):
    """La cache dipende solo da storico usato e codice dei motori."""
    h = hashlib.sha256(popolazione.encode())
    for d, nums in rows:
        h.update(f'{d}{nums}'.encode())
    for nome in MOTORI:
        p = BASE / nome
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:24]


def _lavoro(args):
    rows, popolazione, path = args
    with contextlib.redirect_stdout(io.StringIO()):
        segnali, tops = M.generate(rows, popolazione)
    res = {'P': segnali['PREDOMINANZA'], 'C': segnali['CONSENSO'],
           'profili': [[M.parse(r['TERNA']) for r in tops[n]] for n in PROFILI]}
    tmp = Path(path).with_suffix('.tmp')
    tmp.write_text(json.dumps(res), encoding='utf-8')
    tmp.replace(path)


def _leggi_cache(path):
    j = json.loads(path.read_text(encoding='utf-8'))
    return {'P': [tuple(t) for t in j['P']], 'C': [tuple(t) for t in j['C']],
            'profili': [[tuple(t) for t in top] for top in j['profili']]}


def calcola_date(data, dates, popolazione='860', processi=None, avanzamento=None):
    """Ritorna {data: {ruota: risultato}} usando solo estrazioni fino alla data."""
    CACHE.mkdir(exist_ok=True)
    lavori, dove = [], {}
    for d in dates:
        for w in RUOTE:
            rows = [r for r in data[w] if r[0] <= d]
            if not rows or rows[-1][0] != d:
                raise ValueError(f'{w}: nessuna estrazione il {ita(d)}')
            path = CACHE / f'{d}_{w}_{chiave(rows, popolazione)}.json'
            dove[d, w] = path
            if not path.exists():
                lavori.append((rows, popolazione, str(path)))
    totale = len(dove)
    fatti = totale - len(lavori)
    if avanzamento:
        avanzamento(fatti, totale)
    if lavori:
        n = processi or max(1, min(8, (os.cpu_count() or 2) - 1))
        with ProcessPoolExecutor(max_workers=n) as pool:
            for f in as_completed([pool.submit(_lavoro, x) for x in lavori]):
                f.result()
                fatti += 1
                if avanzamento:
                    avanzamento(fatti, totale)
    return {d: {w: _leggi_cache(dove[d, w]) for w in RUOTE} for d in dates}


# ---------------------------------------------------------------- analisi
def presenze_profili(ris):
    """ambo -> (profili che lo contengono, terne TOP10 che lo contengono)."""
    prof, occ = defaultdict(set), Counter()
    for i, top in enumerate(ris['profili']):
        for t in top:
            for a in itertools.combinations(t, 2):
                prof[a].add(i)
                occ[a] += 1
    return {a: (len(prof[a]), occ[a]) for a in occ}


def analizza(giorno):
    pres = {w: presenze_profili(giorno[w]) for w in RUOTE}
    per_ambo = defaultdict(dict)
    for w in RUOTE:
        for a, v in pres[w].items():
            per_ambo[a][w] = v
    dominante = {w: min(pres[w], key=lambda a: (-pres[w][a][1], -pres[w][a][0], a))
                 for w in RUOTE}
    unita = {k: [] for k in CATEGORIE}   # (ambo, ruote di origine)
    for a, ws in sorted(per_ambo.items()):
        forti = [w for w in ws if ws[w][0] >= 3]
        if len(forti) >= 2:
            unita['CONVERGENZA'].append((a, tuple(forti)))
        elif len(ws) >= 2 and max(v[0] for v in ws.values()) >= 5:
            unita['ASIMMETRICA'].append((a, tuple(ws)))
        else:
            for w in ws:
                unita['INTERNA' if dominante[w] == a else 'ALTRI'].append((a, (w,)))
    comuni = [(a, ws) for a, ws in per_ambo.items() if len(ws) >= 2]
    comuni.sort(key=lambda x: (-sum(v[0] for v in x[1].values()), -len(x[1]), x[0]))
    terne = defaultdict(set)
    for w in RUOTE:
        for top in giorno[w]['profili']:
            for t in top:
                terne[t].add(w)
    return {'pres': pres, 'dominante': dominante, 'unita': unita, 'comuni': comuni,
            'terne_comuni': sorted((t, sorted(ws)) for t, ws in terne.items() if len(ws) > 1)}


def riduzione(d, giorno):
    """Stessa regola di timeline_lab_r3_ridotto.py (pesi scelti a mano, non validati)."""
    g = {(str(d), w): giorno[w]['profili'] for w in RUOTE}
    return R.calcola(g, str(d))


def successive(data, w, d, colpi):
    i = bisect.bisect_right(data[w], (d, (91,)))    # archivio ordinato per data
    return data[w][i:i + colpi]


def esito(data, ambo, ruote, d, colpi):
    """(primo colpo o None, ruote colpite, estrazioni disponibili, completo)."""
    colpite, primo, prove, completo = [], None, 0, True
    for w in ruote:
        futuro = successive(data, w, d, colpi)
        prove += len(futuro)
        completo &= len(futuro) == colpi
        for i, (_, nums) in enumerate(futuro, 1):
            if set(ambo) <= set(nums):
                colpite.append(w)
                primo = i if primo is None else min(primo, i)
                break
    return primo, colpite, prove, completo


def coda_binomiale(attese_singole, h):
    """P(almeno h successi) con probabilita' diverse per prova (unita' indipendenti)."""
    if h <= 0:
        return 1.0
    dist = [1.0] + [0.0] * h          # l'ultima cella raccoglie ">= h"
    for p in attese_singole:
        nuovo = [0.0] * (h + 1)
        for k, v in enumerate(dist):
            nuovo[k] += v * (1 - p)
            nuovo[min(h, k + 1)] += v * p
        dist = nuovo
    return dist[h]


def backtest(data, segnali, colpi):
    stat = defaultdict(list)                 # (gruppo, dove) -> [(riuscito, p)]
    matrice = defaultdict(lambda: [0, 0])    # (origine, destinazione) -> [esiti, prove]
    dettaglio = []
    usate = 0
    for d in sorted(segnali):
        if any(len(successive(data, w, d, colpi)) < colpi for w in RUOTE):
            continue
        usate += 1
        an = analizza(segnali[d])
        gruppi = dict(an['unita'])
        gruppi['RIDUZIONE 2 RUOTE'] = [(M_ambo(x['ambo']), (x['ruota'],))
                                       for x in riduzione(d, segnali[d])[:2]]
        for g, lista in gruppi.items():
            for a, ws in lista:
                for dove, dest in (('ORIGINE', ws), ('TUTTE', RUOTE)):
                    primo, colpite, prove, _ = esito(data, a, dest, d, colpi)
                    stat[g, dove].append((primo is not None, 1 - (1 - P_AMBO) ** prove))
                    if g == 'RIDUZIONE 2 RUOTE' and primo:
                        dettaglio.append((d, a, ws[0], dove, primo, colpite))
        for o in RUOTE:
            ambi = {a for k in ('P', 'C') for t in segnali[d][o][k]
                    for a in itertools.combinations(t, 2)}
            for x in RUOTE:
                for a in ambi:
                    primo, _, _, _ = esito(data, a, (x,), d, colpi)
                    matrice[o, x][0] += primo is not None
                    matrice[o, x][1] += 1
    righe = []
    for g in (*CATEGORIE, 'RIDUZIONE 2 RUOTE'):
        for dove in ('ORIGINE', 'TUTTE'):
            v = stat[g, dove]
            if not v:
                continue
            h = sum(ok for ok, _ in v)
            att = sum(p for _, p in v)
            righe.append(dict(GRUPPO=g, ESITO_SU=dove, CASI=len(v), ESITI=h,
                              ATTESI=round(att, 2),
                              RAPPORTO=round(h / att, 2) if att else 0,
                              P_CASO=round(coda_binomiale([p for _, p in v], h), 3)))
    return {'righe': righe, 'matrice': dict(matrice), 'date': usate,
            'dettaglio': dettaglio, 'colpi': colpi}


def M_ambo(s):
    return tuple(map(int, s.split('-')))


# ---------------------------------------------------------------- testi ed export
def testo_riepilogo(data, segnali, d, colpi):
    giorno = segnali[d]
    an, rid = analizza(giorno), riduzione(d, giorno)
    precedenti = sorted((x for x in segnali if x < d), reverse=True)
    L = ['=' * 66, f'TIMELINE LAB R3 - DATA {ita(d)} | 11 ruote | 6 profili',
         'V.S. EMULATO | descrittivo, non e\' una previsione', '=' * 66,
         '', 'QUADRO RIDOTTO (2 ruote)']
    for x in rid[:2]:
        a = M_ambo(x['ambo'])
        pers = 0
        for p in precedenti:
            if a not in presenze_profili(segnali[p][x['ruota']]):
                break
            pers += 1
        L.append(f"  {x['ruota']}  ambo {x['ambo']}  indice {x['indice']:.1f}/90  "
                 f"profili {x['profili']}/6  classifiche {x['classifiche']}/2")
        L.append(f"      motivo: {x['ricorrenze']} terne P+C, presente anche in "
                 f"{x['altre_ruote']} altre ruote, gia' presente nelle {pers} date precedenti calcolate")
        primo, colpite, prove, completo = esito(data, a, (x['ruota'],), d, colpi)
        _, ovunque, _, _ = esito(data, a, RUOTE, d, colpi)
        if not prove:
            stato = 'nessuna estrazione successiva in archivio'
        else:
            stato = (f'uscito al colpo {primo}' if primo else 'non uscito') + \
                    (f"; altre ruote: {', '.join(ovunque)}" if ovunque else '; su nessuna ruota') + \
                    ('' if completo else ' (verifica ancora aperta)')
        L.append(f'      esito: {stato}')
    L += ['', 'AMBI CONVERGENTI (almeno 3/6 profili su 2+ ruote)']
    conv = an['unita']['CONVERGENZA']
    for a, ws in sorted(conv, key=lambda x: -sum(an['pres'][w][x[0]][0] for w in x[1])):
        L.append(f"  {fmt(a)}  " + '  '.join(f"{w} {an['pres'][w][a][0]}/6" for w in ws))
    if not conv:
        L.append('  nessuno')
    L += ['', 'TERNE COMUNI TRA RUOTE']
    L += [f"  {fmt(t)}  {', '.join(ws)}" for t, ws in an['terne_comuni']] or ['  nessuna']
    L += ['', 'AMBO DOMINANTE PER RUOTA (terne su 60 che lo contengono)']
    for w in RUOTE:
        a = an['dominante'][w]
        L.append(f"  {w}  {fmt(a)}  {an['pres'][w][a][1]}/60  profili {an['pres'][w][a][0]}/6")
    return '\n'.join(L) + '\n'


def testo_backtest(bt):
    if not bt or not bt['date']:
        return 'Nessun backtest: servono date con tutti i colpi gia\' estratti.\n'
    L = [f"BACKTEST: {bt['date']} date, entro {bt['colpi']} colpi, solo ambo",
         'ATTESI = esiti previsti dal puro caso. RAPPORTO 1,00 = come il caso.',
         'P_CASO = probabilita\' che il caso dia almeno altrettanti esiti.', '',
         f"{'GRUPPO':<18} {'SU':<8} {'CASI':>6} {'ESITI':>6} {'ATTESI':>8} {'RAPP.':>6} {'P_CASO':>7}"]
    for r in bt['righe']:
        L.append(f"{r['GRUPPO']:<18} {r['ESITO_SU']:<8} {r['CASI']:>6} {r['ESITI']:>6} "
                 f"{r['ATTESI']:>8.2f} {r['RAPPORTO']:>6.2f} {r['P_CASO']:>7.3f}")
    L += ['', "Con tanti confronti un P_CASO sotto 0,05 puo' capitare da solo.",
          "Le date vicine condividono segnali ed estrazioni: P_CASO e' solo indicativo.",
          '', 'ESITI DELLA RIDUZIONE']
    for d, a, w, dove, colpo, colpite in bt['dettaglio']:
        L.append(f"  {ita(d)}  {fmt(a)} scelto su {w}: colpo {colpo} su {', '.join(colpite)} ({dove})")
    if not bt['dettaglio']:
        L.append('  nessuno')
    return '\n'.join(L) + '\n'


def _csv(path, campi, righe):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(campi)
        w.writerows(righe)


def _xl(c):
    return f'="{fmt(c)}"'    # evita che Excel trasformi 01-19 in "gen-19"


def esporta(data, segnali, d, colpi, bt):
    OUTPUT.mkdir(exist_ok=True)
    an = analizza(segnali[d])
    (OUTPUT / 'RIEPILOGO.txt').write_text(testo_riepilogo(data, segnali, d, colpi), encoding='utf-8')
    _csv(OUTPUT / 'AMBI_COMUNI.csv', ['DATA', 'AMBO', 'N_RUOTE', 'RUOTE_PROFILI'],
         [[ita(d), _xl(a), len(ws), ' | '.join(f'{w} {v[0]}/6' for w, v in ws.items())]
          for a, ws in an['comuni']])
    _csv(OUTPUT / 'CLASSIFICHE.csv', ['DATA', 'RUOTA', 'CLASSIFICA', 'RANGO', 'TERNA'],
         [[ita(d), w, nome, i, _xl(t)] for w in RUOTE
          for nome, top in (*zip(PROFILI, segnali[d][w]['profili']),
                            ('CONSENSO', segnali[d][w]['C']))
          for i, t in enumerate(top, 1)])
    if bt and bt['date']:
        (OUTPUT / 'BACKTEST.txt').write_text(testo_backtest(bt), encoding='utf-8')
        _csv(OUTPUT / 'MATRICE.csv', ['ORIGINE', 'DESTINAZIONE', 'ESITI', 'PROVE'],
             [[o, x, h, n] for (o, x), (h, n) in sorted(bt['matrice'].items())])
    return OUTPUT


def esegui(archivio, data_txt, n_backtest, colpi, popolazione, processi=None, avanzamento=None):
    data, _ = TR.carica(archivio)
    comuni = sorted(set.intersection(*(set(r[0] for r in data[w]) for w in RUOTE)))
    d = TR.data_iso(data_txt) if data_txt else comuni[-1]
    if d not in comuni:
        raise ValueError(f'{ita(d)} non e\' presente su tutte le 11 ruote')
    i = comuni.index(d)
    scelte = set(comuni[max(0, i - 2): i + 1])          # data + 2 per la persistenza
    if n_backtest:
        chiuse = [x for x in comuni[: i + 1]
                  if all(len(successive(data, w, x, colpi)) == colpi for w in RUOTE)]
        scelte |= set(chiuse[-n_backtest:])
    segnali = calcola_date(data, sorted(scelte), popolazione, processi, avanzamento)
    bt = backtest(data, segnali, colpi) if n_backtest else None
    return data, segnali, d, bt


# ---------------------------------------------------------------- interfaccia
def gui(args):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox

    root = tk.Tk()
    root.title('TIMELINE LAB R3 - Confronto 11 ruote (V.S. emulato)')
    root.geometry('1150x760')
    stato, coda = {}, queue.Queue()

    barra = ttk.Frame(root, padding=8)
    barra.pack(fill='x')
    v_arch = tk.StringVar(value=args.archivio)
    v_data = tk.StringVar(value=args.data or '')
    v_bt = tk.IntVar(value=args.backtest)
    v_colpi = tk.IntVar(value=args.colpi)
    ttk.Label(barra, text='Archivio').pack(side='left')
    ttk.Entry(barra, textvariable=v_arch, width=34).pack(side='left', padx=4)
    ttk.Button(barra, text='...', width=3, command=lambda: v_arch.set(
        filedialog.askopenfilename() or v_arch.get())).pack(side='left')
    for testo, var, largo in (('Data (vuota = ultima)', v_data, 11),
                              ('Date backtest (0 = no)', v_bt, 5), ('Colpi', v_colpi, 4)):
        ttk.Label(barra, text=testo).pack(side='left', padx=(10, 3))
        ttk.Entry(barra, textvariable=var, width=largo).pack(side='left')
    bottone = ttk.Button(barra, text='CALCOLA')
    bottone.pack(side='left', padx=10)
    prog = ttk.Progressbar(root)
    prog.pack(fill='x', padx=8)
    info = ttk.Label(root, text='Premi CALCOLA. La prima volta richiede alcuni minuti, poi usa la cache.')
    info.pack(anchor='w', padx=8)
    nb = ttk.Notebook(root)
    nb.pack(fill='both', expand=True, padx=8, pady=8)

    def pagina(nome):
        f = ttk.Frame(nb)
        nb.add(f, text=nome)
        return f

    def area_testo(padre):
        t = tk.Text(padre, font=('Courier New', 10), wrap='none')
        s = ttk.Scrollbar(padre, command=t.yview)
        t.configure(yscrollcommand=s.set)
        s.pack(side='right', fill='y')
        t.pack(fill='both', expand=True)
        return t

    def tabella(padre, colonne):
        t = ttk.Treeview(padre, columns=colonne, show='headings')
        s = ttk.Scrollbar(padre, command=t.yview)
        t.configure(yscrollcommand=s.set)
        s.pack(side='right', fill='y')
        t.pack(fill='both', expand=True)
        for c in colonne:
            t.heading(c, text=c)
            t.column(c, width=130, anchor='center')
        return t

    t_rie = area_testo(pagina('Riepilogo'))
    c_rete = tk.Canvas(pagina('Rete 11 ruote'), bg='white')
    c_rete.pack(fill='both', expand=True)
    t_ruote = tabella(pagina('Ruote e profili'), ('Ruota', 'Ambo dominante', *PROFILI))
    t_ambi = tabella(pagina('Ambi comuni'), ('Ambo', 'Ruote', 'Profili per ruota', 'Categoria'))
    t_ambi.column('Profili per ruota', width=400)
    c_mat = tk.Canvas(pagina('Matrice esiti'), bg='white')
    c_mat.pack(fill='both', expand=True)
    t_bt = area_testo(pagina('Backtest'))

    def disegna_rete(_=None):
        c = c_rete
        c.delete('all')
        if 'an' not in stato:
            return
        an = stato['an']
        cx, cy = c.winfo_width() / 2, c.winfo_height() / 2
        r = max(80, min(cx, cy) - 55)
        pos = {w: (cx + r * math.sin(2 * math.pi * i / 11), cy - r * math.cos(2 * math.pi * i / 11))
               for i, w in enumerate(RUOTE)}
        archi = defaultdict(list)
        for a, ws in an['unita']['CONVERGENZA']:
            for x, y in itertools.combinations(ws, 2):
                archi[x, y].append(a)
        for (x, y), ambi in archi.items():
            (x1, y1), (x2, y2) = pos[x], pos[y]
            c.create_line(x1, y1, x2, y2, width=2 * len(ambi), fill='#3a6ea5')
        for (x, y), ambi in archi.items():
            # etichetta a 2/5 della linea per ridurre le sovrapposizioni al centro
            mx = pos[x][0] * 0.6 + pos[y][0] * 0.4
            my = pos[x][1] * 0.6 + pos[y][1] * 0.4
            i = c.create_text(mx, my, text=' '.join(map(fmt, ambi)), font=('Arial', 10, 'bold'))
            c.tag_lower(c.create_rectangle(c.bbox(i), fill='#fff3c4', outline=''), i)
        scelte = {x['ruota'] for x in stato['rid'][:2]}
        for w, (x, y) in pos.items():
            c.create_oval(x - 32, y - 32, x + 32, y + 32, width=2,
                          fill='#ffb347' if w in scelte else '#e8eef5')
            c.create_text(x, y - 9, text=w, fill='black', font=('Arial', 12, 'bold'))
            c.create_text(x, y + 10, text=fmt(an['dominante'][w]), fill='black')
        c.create_text(10, 10, anchor='nw', fill='black',
                      text='Linee = ambi convergenti | numero nel cerchio = ambo dominante | arancio = riduzione')

    def disegna_matrice(_=None):
        c = c_mat
        c.delete('all')
        bt = stato.get('bt')
        if not bt or not bt['date']:
            c.create_text(20, 20, anchor='nw', fill='black',
                          text='Imposta "Date backtest" maggiore di 0 per riempire la matrice.')
            return
        cw = max(48, (c.winfo_width() - 70) // 11)
        ch = max(28, (c.winfo_height() - 70) // 11)
        tassi = {k: h / n for k, (h, n) in bt['matrice'].items() if n}
        massimo = max(tassi.values(), default=0) or 1
        c.create_text(10, 8, anchor='nw', fill='black',
                      text=f"Riga = origine, colonna = destinazione. % ambi usciti entro {bt['colpi']} colpi, "
                           f"{bt['date']} date. Caso: {100 * (1 - (1 - P_AMBO) ** bt['colpi']):.2f}%")
        for i, w in enumerate(RUOTE):
            c.create_text(60 + i * cw + cw / 2, 35, text=w, fill='black')
            c.create_text(30, 50 + i * ch + ch / 2, text=w, fill='black')
            for j, x in enumerate(RUOTE):
                h, n = bt['matrice'].get((w, x), (0, 0))
                v = int(255 - 150 * tassi.get((w, x), 0) / massimo)
                c.create_rectangle(60 + j * cw, 50 + i * ch, 60 + (j + 1) * cw, 50 + (i + 1) * ch,
                                   fill=f'#{v:02x}{v:02x}ff', outline='#888',
                                   width=3 if i == j else 1)
                c.create_text(60 + j * cw + cw / 2, 50 + i * ch + ch / 2, fill='black',
                              text=f'{100 * h / n:.1f}%' if n else '-')

    c_rete.bind('<Configure>', disegna_rete)
    c_mat.bind('<Configure>', disegna_matrice)

    def mostra(data, segnali, d, bt, colpi):
        an = analizza(segnali[d])
        stato.update(an=an, bt=bt, rid=riduzione(d, segnali[d]))
        for t, s in ((t_rie, testo_riepilogo(data, segnali, d, colpi)), (t_bt, testo_backtest(bt))):
            t.delete('1.0', 'end')
            t.insert('1.0', s)
        for t in (t_ruote, t_ambi):
            t.delete(*t.get_children())
        for w in RUOTE:
            t_ruote.insert('', 'end', values=(w, fmt(an['dominante'][w]),
                                              *[fmt(top[0]) for top in segnali[d][w]['profili']]))
        cat = {a: k for k in ('CONVERGENZA', 'ASIMMETRICA') for a, _ in an['unita'][k]}
        for a, ws in an['comuni']:
            t_ambi.insert('', 'end', values=(fmt(a), len(ws), '  '.join(
                f'{w} {v[0]}/6' for w, v in ws.items()), cat.get(a, 'debole')))
        disegna_rete()
        disegna_matrice()

    def controlla():
        try:
            while True:
                tipo, val = coda.get_nowait()
                if tipo == 'avanza':
                    prog.configure(maximum=val[1], value=val[0])
                    info.configure(text=f'Calcolo ruota/data {val[0]} di {val[1]}' if val[0] < val[1]
                                   else 'Analisi degli esiti in corso...')
                else:
                    bottone.configure(state='normal')
                    if tipo == 'errore':
                        info.configure(text='Errore')
                        messagebox.showerror('LAB R3', val)
                    else:
                        data, segnali, d, bt, colpi = val
                        mostra(data, segnali, d, bt, colpi)
                        out = esporta(data, segnali, d, colpi, bt)
                        info.configure(text=f'Completato {ita(d)}. File salvati in {out}')
        except queue.Empty:
            pass
        except Exception as e:
            bottone.configure(state='normal')
            messagebox.showerror('LAB R3', str(e))
        root.after(200, controlla)

    def avvia():
        try:
            par = (v_arch.get(), v_data.get().strip(), v_bt.get(), v_colpi.get())
            if par[2] < 0 or par[3] < 1:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror('LAB R3', 'Backtest e colpi devono essere numeri interi (colpi almeno 1).')
            return
        bottone.configure(state='disabled')

        def lavoro():
            try:
                res = esegui(*par, args.popolazione,
                             avanzamento=lambda a, b: coda.put(('avanza', (a, b))))
                coda.put(('fine', (*res, par[3])))
            except Exception as e:
                coda.put(('errore', f'{type(e).__name__}: {e}'))

        threading.Thread(target=lavoro, daemon=True).start()

    bottone.configure(command=avvia)
    controlla()
    if args.auto:
        avvia()
    root.mainloop()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--archivio', default=str(BASE / 'Estrazionales lotto.txt'))
    p.add_argument('--data', help='gg/mm/aaaa; predefinita: ultima comune')
    p.add_argument('--backtest', type=int, default=0, help='numero di date gia\' verificabili')
    p.add_argument('--colpi', type=int, default=3)
    p.add_argument('--popolazione', choices=['860', 'completa'], default='860')
    p.add_argument('--processi', type=int)
    p.add_argument('--testo', action='store_true', help='senza finestra')
    p.add_argument('--auto', action='store_true', help='apre la finestra e calcola subito')
    a = p.parse_args()
    if a.colpi < 1 or a.backtest < 0:
        p.error('colpi >= 1, backtest >= 0')
    if not a.testo:
        return gui(a)
    data, segnali, d, bt = esegui(
        a.archivio, a.data, a.backtest, a.colpi, a.popolazione, a.processi,
        lambda x, y: print(f'\r{x}/{y}', end='', file=sys.stderr, flush=True))
    print(file=sys.stderr)
    print(testo_riepilogo(data, segnali, d, a.colpi))
    if bt:
        print(testo_backtest(bt))
    print('File salvati in:', esporta(data, segnali, d, a.colpi, bt))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as e:
        sys.exit(f'ERRORE LAB R3 GRAFICO: {e}')
