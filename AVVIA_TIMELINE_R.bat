@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 Timeline_R35.py) else (python Timeline_R35.py)
if errorlevel 1 pause
