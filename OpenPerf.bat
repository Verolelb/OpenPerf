@echo off
setlocal
set "DIR=%~dp0"
set "PYW="
for /f "delims=" %%I in ('where pythonw.exe 2^>nul') do if not defined PYW set "PYW=%%I"
if not defined PYW (
  for /f "delims=" %%I in ('where python.exe 2^>nul') do if not defined PYW set "PYW=%%~dpIpythonw.exe"
)
if not defined PYW (
  echo Python introuvable. Installez Python 3 avec psutil.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%PYW%' -ArgumentList '\"%DIR%openperf.py\"' -Verb RunAs -WindowStyle Hidden"
