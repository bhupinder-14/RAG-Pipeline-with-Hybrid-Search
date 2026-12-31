@echo off
setlocal
cd /d "%~dp0"
title NovaCloud Knowledge Assistant
set "PY=.venv-rag\Scripts\python.exe"
if exist "%PY%" goto deps
py -3.12 -V >nul 2>&1
if not errorlevel 1 (
  py -3.12 -m venv .venv-rag
) else (
  py -3.11 -V >nul 2>&1
  if errorlevel 1 goto missing
  py -3.11 -m venv .venv-rag
)
if not exist "%PY%" goto fail
:deps
if exist ".venv-rag\ready-0.2.0" goto serve
echo Installing CPU PyTorch and the project in a local virtual environment...
"%PY%" -m pip install --disable-pip-version-check --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
if errorlevel 1 goto fail
"%PY%" -m pip install --disable-pip-version-check -e ".[dev]"
if errorlevel 1 goto fail
"%PY%" -m pip check
if errorlevel 1 goto fail
echo ready> ".venv-rag\ready-0.2.0"
:serve
echo.
echo Allow time for the first model download. When Uvicorn is ready,
echo open http://127.0.0.1:8000 and select Index documents.
echo Press Ctrl+C in this window to stop.
set "TOKENIZERS_PARALLELISM=false"
"%PY%" -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto fail
exit /b 0
:missing
echo Install 64-bit Python 3.12 or 3.11 with the Windows py launcher and try again.
pause
exit /b 1
:fail
echo Setup or startup failed. Check the message above and the README.
pause
exit /b 1
