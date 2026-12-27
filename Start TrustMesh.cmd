@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
"%PYTHON%" -c "import aiohttp, cryptography" >nul 2>&1
if errorlevel 1 (
  echo Please follow the Python setup instructions in README.md first.
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8765 in your browser. Press Ctrl+C here to stop.
"%PYTHON%" server.py
if errorlevel 1 pause

