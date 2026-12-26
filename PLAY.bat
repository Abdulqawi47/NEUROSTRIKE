@echo off
cd /d "%~dp0"
if exist "runtime\python.exe" (
  "runtime\python.exe" main.py
) else (
  py -3 main.py
)
if errorlevel 1 (
  echo.
  echo NEUROSTRIKE did not start. Extract the entire ZIP before running.
  pause
)
