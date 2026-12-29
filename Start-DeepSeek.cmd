@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHON_EXE=%USERPROFILE%\anaconda3\python.exe"
set "PATH=%USERPROFILE%\anaconda3\Library\bin;%PATH%"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"
if exist ".venv-deepseek\Scripts\python.exe" set "PYTHON_EXE=.venv-deepseek\Scripts\python.exe"
"%PYTHON_EXE%" -c "import win32crypt, flask, sqlalchemy, requests, sklearn"
if errorlevel 1 goto fail
if not exist "private\deepseek.dpapi" goto setup
if /i "%~1"=="--setup" goto setup
goto run
:setup
"%PYTHON_EXE%" -m ml.deepseek --setup
if errorlevel 1 goto fail
:run
echo ReviewMind / DeepSeek - keep this window open. Press Ctrl+C to stop.
"%PYTHON_EXE%" server.py --deepseek --open --port 8766
if not errorlevel 1 exit /b 0
:fail
echo Check the Python environment and the DeepSeek credential. Run Start-DeepSeek.cmd --setup to change the key.
pause
exit /b 1
