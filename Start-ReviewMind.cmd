@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHON_EXE="
if exist ".venv-v3\Scripts\python.exe" set "PYTHON_EXE=.venv-v3\Scripts\python.exe"
if not defined PYTHON_EXE if exist ".venv-v2\Scripts\python.exe" (
  ".venv-v2\Scripts\python.exe" -c "import flask, sqlalchemy" >nul 2>&1
  if not errorlevel 1 set "PYTHON_EXE=.venv-v2\Scripts\python.exe"
)
if not defined PYTHON_EXE if exist "%USERPROFILE%\anaconda3\python.exe" (
  set "PYTHON_EXE=%USERPROFILE%\anaconda3\python.exe"
  set "PATH=%USERPROFILE%\anaconda3\Library\bin;%PATH%"
)
if not defined PYTHON_EXE set "PYTHON_EXE=python"
echo ReviewMind V7 - Keep this window open. Press Ctrl+C to stop.
"%PYTHON_EXE%" server.py --open
if errorlevel 1 (
  echo Could not start. Check the V3 setup in README.md or try python server.py --port 8766 --open
  pause
)
