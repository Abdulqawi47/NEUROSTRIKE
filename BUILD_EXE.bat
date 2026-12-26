@echo off
setlocal
cd /d "%~dp0"
echo Creating standalone PyInstaller executable in dist...
py -3 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --onefile --name NEUROSTRIKE --add-data "assets;assets" main.py
if errorlevel 1 goto failed
echo Done. Run dist\NEUROSTRIKE.exe.
pause
exit /b 0
:failed
echo Build failed. Install Python 3.12 for Windows and ensure internet access for dependencies.
pause
exit /b 1
