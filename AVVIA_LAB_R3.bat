@echo off
cd /d "%~dp0"
if not exist "Estrazionales lotto.txt" (
 echo ERRORE: copiare questo BAT e i due file PY nella cartella del progetto, accanto all'archivio.
 pause
 exit /b 1
)
py timeline_lab_r3_multiruota.py --archivio "Estrazionales lotto.txt" --data 24/12/2026 --ultime 1 --colpi 3
pause
