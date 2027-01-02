@echo off
cd /d "%~dp0"
py -3 Timeline_R35.py
if errorlevel 1 pause
