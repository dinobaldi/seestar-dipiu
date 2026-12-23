@echo off
rem Windows: doppio clic / double click   (la prima volta prepara l'ambiente / sets everything up on first run)
cd /d "%~dp0"
if exist .venv\pronto goto via
set P=py -3
py -3 --version >nul 2>&1 || set P=python
%P% -c "import sys; sys.exit(sys.version_info < (3, 10))" || (echo Python 3.10+ : https://www.python.org/downloads/ & pause & exit /b 1)
%P% -m venv .venv && .venv\Scripts\python -m pip install -q --disable-pip-version-check -r requisiti.txt || (pause & exit /b 1)
echo ok> .venv\pronto
:via
.venv\Scripts\python dipiu.py %*
if "%~1"=="" pause
