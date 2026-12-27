@echo off
title RoomEQ Guide - Practice Edition
echo Unabhaengig von Room EQ Wizard - Independent of Room EQ Wizard (REW)
setlocal DisableDelayedExpansion
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "GUIDE_PY="
for %%P in (python.exe) do set "GUIDE_PY=%%~$PATH:P"
if not defined GUIDE_PY (
  echo Python 3.11+ mit Tcl/Tk und venv fehlt. / Install Python 3.11+ with Tcl/Tk and venv.
  echo https://www.python.org/downloads/windows/
  pause
  exit /b 2
)
"%GUIDE_PY%" -I -B -X utf8 "%~dp0planpaket.py"
if errorlevel 1 (
  echo Bitte Python 3.11+ und README.md pruefen. / Check Python 3.11+ and README.en.md.
  echo https://www.python.org/downloads/windows/
  pause
  exit /b 2
)
exit /b 0
