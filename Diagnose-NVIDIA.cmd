@echo off
setlocal
rem Inherit AFTERSHOCK_ACCEPT_NVIDIA_ALIAS from this terminal when explicitly set.
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m qa.diagnose_nvidia %*
) else (
  python -m qa.diagnose_nvidia %*
)
exit /b %errorlevel%
