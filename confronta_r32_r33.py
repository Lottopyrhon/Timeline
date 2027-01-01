"""Audit CSV Timeline R3.2 vs R3.3 - Python standard library, Windows/Linux."""
import argparse, csv, hashlib, sys
from pathlib import Path

FILES = [f"BA_20261201_DIM{d}_{kind}.csv" for d in ("06","07") for kind in ("base","classifica")]

def locate(root, name):
    hits = [p for p in root.rglob(name) if p.is_file()]
    if len(hits) != 1:
        raise ValueError(f"{root}: {name}: trovati {len(hits)} file (atteso 1)")
    return hits[0]

def read(path):
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    dialect = csv.Sniffer().sniff(text[:16384], delimiters=";,\\t")
    rows = list(csv.reader(text.splitlines(), dialect))
    if not rows or not rows[0] or len(set(rows[0])) != len(rows[0]):
        raise ValueError(f"Intestazione assente o duplicata: {path}")
    if any(len(r) != len(rows[0]) for r in rows[1:]):
        raise ValueError(f"Numero colonne irregolare: {path}")
    return raw, rows[0], rows[1:]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("r32", type=Path)
    ap.add_argument("r33", type=Path)
    ap.add_argument("--output", type=Path, default=Path("audit_csv_r32_r33"))
    a = ap.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    summary, diffs = [], []
    overall = True
    for name in FILES:
        errors = []
        try:
            p, q = locate(a.r32, name), locate(a.r33, name)
            raw1, h1, r1 = read(p)
            raw2, h2, r2 = read(q)
            same_header = h1 == h2
            if not same_header:
                errors.append("Intestazioni diverse (nome/ordine)")
                diffs.append([name, "SCHEMA", "", "", repr(h1), repr(h2)])
            if len(r1) != 860 or len(r2) != 860:
                errors.append(f"Righe inattese: {len(r1)}/{len(r2)}")
            key = next((k for k in h1 if k.upper().replace("_","") in ("TERNA","COMBINAZIONE","CORPO")), None)
            if key and key in h2:
                for label, h, rows in (("R32",h1,r1),("R33",h2,r2)):
                    keys = [r[h.index(key)] for r in rows]
                    if len(set(keys)) != len(keys):
                        errors.append(f"Chiavi duplicate {label}")
                    if any(not k.strip() for k in keys):
                        errors.append(f"Chiavi vuote {label}")
            else:
                errors.append("Colonna terna non identificata: controllo duplicati non eseguito")
            count = 0
            for i in range(max(len(r1),len(r2))):
                x = r1[i] if i < len(r1) else None
                y = r2[i] if i < len(r2) else None
                if x is None or y is None:
                    diffs.append([name,"RIGA",i+2,"",repr(x),repr(y)])
                    count += 1
                    continue
                if same_header:
                    for col, v, w in zip(h1,x,y):
                        if v != w:
                            count += 1
                            diffs.append([name,"CELLA",i+2,col,v,w])
                elif x != y:
                    count += 1
                    diffs.append([name,"RIGA_SCHEMA_DIVERSO",i+2,"",repr(x),repr(y)])
            ok = not errors and count == 0
            overall &= ok
            summary.append([name,len(r1),len(r2),len(h1),len(h2),count,
                            hashlib.sha256(raw1).hexdigest(),hashlib.sha256(raw2).hexdigest(),
                            "PASS" if ok else "FAIL","; ".join(errors)])
        except Exception as e:
            overall = False
            summary.append([name,"","","","","","","","ERRORE",str(e)])
    for fn, header, rows in (
        ("riepilogo.csv",["file","righe_R32","righe_R33","colonne_R32","colonne_R33","differenze","sha256_R32","sha256_R33","esito","note"],summary),
        ("differenze.csv",["file","tipo","riga_csv","colonna","valore_R32","valore_R33"],diffs)):
        with (a.output/fn).open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f,delimiter=";"); w.writerow(header); w.writerows(rows)
    for r in summary:
        print(f"{r[0]}: {r[8]} | differenze={r[5]} | {r[9]}")
    print("ESITO:", "PASS - equivalenza CSV esatta" if overall else "FAIL - vedere rapporti")
    print("Report:", a.output.resolve())
    return 0 if overall else 1

if __name__ == "__main__":
    sys.exit(main())
