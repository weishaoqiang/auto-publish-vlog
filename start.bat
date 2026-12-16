@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto check_python
where uv.exe >nul 2>&1
if errorlevel 1 (
 python -m venv .venv
) else (
 uv venv --python 3.12 --seed .venv
)
if errorlevel 1 goto fail
:check_python
.venv\Scripts\python.exe -c "import sys; sys.exit(sys.version_info < (3, 11))"
if errorlevel 1 (
 echo Incompatible .venv. Rename it and run start.bat again with Python 3.12.
 goto fail
)
if not exist .venv\ready-video-v1 (
 .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
 if errorlevel 1 goto fail
 echo ok>.venv\ready-video-v1
)
if not exist frontend\node_modules\.bin\vite.cmd call npm.cmd --prefix frontend ci
if errorlevel 1 goto fail
if not exist frontend\dist\index.html call npm.cmd --prefix frontend run build
if errorlevel 1 goto fail
.venv\Scripts\python.exe backend\launcher.py
if not errorlevel 1 exit /b
:fail
pause
exit /b 1


