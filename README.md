# TIMELINE R 3.5 — pacchetto operativo

La versione da avviare è **R3.5** tramite `AVVIA_TIMELINE_R.bat`.

## Avvio rapido

1. Estrarre integralmente lo ZIP.
2. Tenere `Estrazionales lotto.txt` nella cartella principale (è incluso).
3. Installare Python 3.10+ su Windows.
4. Avviare `AVVIA_TIMELINE_R.bat`.
5. Scegliere data, ruote, dimensione e cartella di output; quindi calcolare.
6. Usare **Studio DIM06 / DIM07** per i riepiloghi comparativi.

È possibile specificare `TUTTE` oppure sigle come `BA CA FI`; le dimensioni disponibili sono `6`, `7`, `entrambe`. Il motore supporta popolazione 860 o completa da riga di comando; la GUI usa la popolazione 860 predefinita del motore.

## Riga di comando

```bat
py emulatore_timeline.py --archivio "Estrazionales lotto.txt" --ruote BA NA --data 01/12/2026 --dim entrambe --output risultati_r35
py studio_timeline.py risultati_r35 --top 10
py -m unittest -v test_timeline_r test_integrazione test_audit35 test_audit36
```

## Output

Il motore genera classifiche e file di dettaglio CSV per ruota/dimensione, metadati JSON e riepiloghi. Lo studio crea `riepilogo_ruote.csv`, `top_ruote.csv`, `massimi_globali.csv`, `confronto_dim.csv`, `terne_concordanti.csv` e `LEGGIMI_STUDIO.txt`.

Non riutilizzare la stessa cartella per risultati di date, archivi, popolazioni o modalità di inclusione differenti. Lo studio separa i gruppi per data e dimensione, ma il nome dei file non certifica la provenienza.

## Verifiche e limiti

- Suite automatica: **16 test superati** nel collaudo eseguito.
- Collaudo comparativo documentato: BA 01/12/2026, DIM06 e DIM07, 860 terne; i CSV confrontati risultavano identici alla versione precedente.
- L'interfaccia è predisposta per Windows ma non è stata eseguita direttamente su Windows in questa sessione.
- **Il V.S. è emulato e sperimentale. La formula originale ASU non è stata ricostruita né certificata.** Non interpretare il punteggio come V.S. originale o come previsione.
- La pista Mattia 6,13,73 è stata accantonata e non è richiamata dal flusso operativo.


### Visualizzare le 10 terne con V.S. crescente
Dopo il calcolo, premi **TOP 10 - VS CRESCENTE**, seleziona il file `*_classifica.csv` della ruota e della dimensione desiderate: la finestra mostra le 10 terne con il valore numerico più basso di `VS_EMULATO`, ordinate in senso crescente. Il valore è emulato, non il V.S. originale ASU.
