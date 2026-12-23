@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYCMD=python"
where py >nul 2>nul
if not errorlevel 1 set "PYCMD=py -3"
%PYCMD% -c "import sys;assert sys.version_info>=(3,10)" >nul 2>nul
if errorlevel 1 (
  echo Please install Python 3.10 or newer and add it to PATH.
  pause
  exit /b 1
)
%PYCMD% experiment.py && %PYCMD% validate.py && %PYCMD% stress.py && %PYCMD% -m unittest -v
pause
