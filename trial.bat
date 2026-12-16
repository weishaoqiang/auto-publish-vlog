@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe goto missing
if not exist frontend\dist\index.html goto missing
.venv\Scripts\python.exe backend\trial.py
exit /b
:missing
echo Run start.bat once before starting the preview.
pause
