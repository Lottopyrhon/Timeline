@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo INSTALLAZIONE R422 INTEGRATA NELLA FINESTRA TIMELINE
echo ============================================
echo.
where curl.exe >nul 2>nul
if errorlevel 1 (
  echo ERRORE: curl.exe non trovato. Windows 10/11 normalmente lo include.
  pause
  exit /b 1
)
echo Scarico i due file aggiornati...
curl.exe -fL --retry 2 "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/Timeline_R35.py" -o "Timeline_R35.py.new"
if errorlevel 1 goto errore
curl.exe -fL --retry 2 "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/vista_r422.py" -o "vista_r422.py.new"
if errorlevel 1 goto errore
if exist "Timeline_R35.py" copy /Y "Timeline_R35.py" "Timeline_R35.py.pre_R422.bak" >nul
if exist "vista_r422.py" copy /Y "vista_r422.py" "vista_r422.py.pre_R422.bak" >nul
move /Y "Timeline_R35.py.new" "Timeline_R35.py" >nul
if errorlevel 1 goto errore
move /Y "vista_r422.py.new" "vista_r422.py" >nul
if errorlevel 1 goto errore
echo.
echo Aggiornamento completato.
echo R422 e' integrato come scheda nella finestra principale.
echo Avvio Timeline...
py -3 Timeline_R35.py
if errorlevel 1 pause
exit /b 0

:errore
echo.
echo ERRORE durante il download o l'installazione.
echo I file originali sono stati lasciati intatti se il download non e' terminato.
del /Q "Timeline_R35.py.new" "vista_r422.py.new" 2>nul
pause
exit /b 1
