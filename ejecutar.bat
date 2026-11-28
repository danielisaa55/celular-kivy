@echo off
rem Doble clic: abre la app de prueba. Arrastra tu .py encima para abrirlo en el celular.
setlocal
set "APP=%~f1"
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto sin_python

".venv\Scripts\python.exe" -c "import kivy" >nul 2>&1
if errorlevel 1 ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error

if "%~1"=="" set "APP=%~dp0demo_celular.py"
".venv\Scripts\python.exe" celular.py "%APP%"
if errorlevel 1 goto error
exit /b 0

:sin_python
echo No se encontro Python. Instalalo desde https://www.python.org/downloads/
:error
pause
exit /b 1
