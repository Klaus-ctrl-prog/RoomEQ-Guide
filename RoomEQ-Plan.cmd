@echo off
title RoomEQ Plan - Practice Edition
echo Unabhaengig von Room EQ Wizard - Independent of Room EQ Wizard (REW)
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Die eigene Umgebung fehlt. Bitte ANLEITUNG.md lesen. / Setup missing. Read QUICKSTART.md.
  pause
  exit /b 2
)
"%PY%" -I -B -X utf8 "%~dp0planprobe.py" %*
if errorlevel 1 (
  echo RoomEQ Plan konnte nicht starten. / Could not start RoomEQ Plan.
  pause
  exit /b 2
)
exit /b 0
