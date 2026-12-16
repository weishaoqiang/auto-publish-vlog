@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
if not exist .venv\ready-browser-v1 (
 .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
 if errorlevel 1 goto fail
 echo ok>.venv\ready-browser-v1
)
if not exist frontend\node_modules\.bin\vite.cmd call npm.cmd --prefix frontend ci
if errorlevel 1 goto fail
if not exist frontend\dist\index.html call npm.cmd --prefix frontend run build
if errorlevel 1 goto fail
.venv\Scripts\python.exe backend\launcher.py
if not errorlevel 1 exit /b
:fail
pause

