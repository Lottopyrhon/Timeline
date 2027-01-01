AUDIT 37 - MODULO ESPLORATIVO
Copiare AUDIT_EVENTI_37.py nella radice del repository.
La matrice deve contenere valori originali documentati, non stime.
R01...R28 sono identificatori provvisori: compilare solo dopo aver definito
la popolazione, il verso e il trattamento dei pari merito per ciascun rango.
Non inserire righe inventate. Usare un caso indipendente con --holdout ID.
Esempio: py AUDIT_EVENTI_37.py matrice37.csv risultati37 --holdout caso2
La ricerca usa una o due componenti, coefficienti interi -3..3 e intercetta
mediana training. Non testa ancora interazioni né vincoli +128/+1719.
Non certifica il V.S. originale. La matrice vuota è solo un modello.
