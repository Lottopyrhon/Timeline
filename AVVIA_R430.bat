@echo off
cd /d "%~dp0"
echo ==========================================
echo R430 - ANALISI UNIVERSO COMPLETO
echo ==========================================
curl -L https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/R430_ANALISI_UNIVERSO_COMPLETO.py -o R430_ANALISI_UNIVERSO_COMPLETO.py
if errorlevel 1 goto errore
curl -L https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/R421_CLASSIFICHE_26112026.csv -o R421_CLASSIFICHE_26112026.csv
if errorlevel 1 goto errore
curl -L https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/R427_CANDIDATI_RIBALTAMENTO_31122026.csv -o R427_CANDIDATI_RIBALTAMENTO_31122026.csv
if errorlevel 1 goto errore
py -3 R430_ANALISI_UNIVERSO_COMPLETO.py
if errorlevel 1 goto errore
echo.
echo ANALISI COMPLETATA.
echo File creati:
echo R430_RAPPORTO_UNIVERSO_COMPLETO_26112026.txt
echo R430_RANK_RETROSPETTIVO_CANDIDATI.csv
pause
exit /b 0
:errore
echo.
echo ERRORE DURANTE IL DOWNLOAD O L'ESECUZIONE.
pause
exit /b 1
