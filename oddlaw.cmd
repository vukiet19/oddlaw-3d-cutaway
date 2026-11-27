@echo off
setlocal
if defined ODDLAW_PYTHON (
  "%ODDLAW_PYTHON%" "%~dp0playbook.py" %*
) else if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0playbook.py" %*
) else (
  py -3.12 "%~dp0playbook.py" %*
)
exit /b %errorlevel%
