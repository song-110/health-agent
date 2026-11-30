@echo off
setlocal
cd /d "%~dp0"

set "PY=C:\Users\Lenovo\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"

set "CSV=%~1"
if "%CSV%"=="" set "CSV=tests\fixtures\smoke.csv"

echo Starting health backend...
"%PY%" main.py --serve --csv-path "%CSV%" --interval 60
pause
