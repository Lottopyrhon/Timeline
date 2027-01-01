@echo off
cd /d "%~dp0"
if not exist "Timeline_R35.py" (
  echo ERRORE: mettere questi file nella stessa cartella di Timeline_R35.py
  pause
  exit /b 1
)
py -3 "%~dp0applica_patch.py" "%~dp0Timeline_R35.py"
if errorlevel 1 (
  echo Installazione non completata. Leggere il messaggio sopra.
  pause
  exit /b 1
)
echo Installazione completata.
pause
