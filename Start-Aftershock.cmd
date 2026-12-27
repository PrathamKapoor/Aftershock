@echo off
setlocal
rem Inherit AFTERSHOCK_ACCEPT_NVIDIA_ALIAS from this terminal when explicitly set.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
".venv\Scripts\python.exe" start.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check the message above and the README. No service was started.
pause
exit /b 1
