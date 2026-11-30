@echo off
setlocal
cd /d "%~dp0"

set "PY=C:\Users\Lenovo\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"

echo Running one-off health analysis...
"%PY%" main.py --slow-brain-mode mock --chart
pause
