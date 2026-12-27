@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m qa.diagnose_nvidia %*
) else (
  python -m qa.diagnose_nvidia %*
)
exit /b %errorlevel%
