@echo off
setlocal
cd /d "%~dp0"
set "PY=C:\Users\Lenovo\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" main.py --serve --csv-path output\dynamic_2026_h1.csv --demo-stream --interval 5
pause
