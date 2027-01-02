@echo off
setlocal
cd /d "%~dp0"
echo ================================================
echo INSTALLAZIONE SCHEDA INCROCIO R426 - TIMELINE
echo ================================================
echo.
for %%F in (Timeline_R35.py vista_r426.py R426_AUDIT_INCROCIO.py) do (
  if exist "%%F" copy /y "%%F" "%%F.bak" >nul
)
echo Scarico i file aggiornati da GitHub...
curl -fL "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/Timeline_R35.py" -o "Timeline_R35.py"
if errorlevel 1 goto errore
curl -fL "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/vista_r426.py" -o "vista_r426.py"
if errorlevel 1 goto errore
curl -fL "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/R426_AUDIT_INCROCIO.py" -o "R426_AUDIT_INCROCIO.py"
if errorlevel 1 goto errore
echo.
echo Installazione completata.
echo La scheda Incrocio R426 e' stata aggiunta alla GUI Timeline.
echo Avvio Timeline...
py -3 Timeline_R35.py
if errorlevel 1 pause
exit /b 0
:errore
echo.
echo ERRORE durante il download. I file .bak contengono le copie precedenti.
pause
exit /b 1
