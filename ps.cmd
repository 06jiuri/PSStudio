@echo off
setlocal
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" -B -X utf8 "%~dp0ps.py" %*
) else (
  python -B -X utf8 "%~dp0ps.py" %*
)
exit /b %errorlevel%
