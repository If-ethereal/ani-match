@echo off
cd /d "%~dp0"
if not exist dist\index.html (
    call npm run build
    if errorlevel 1 goto failed
)
python app.py
if not errorlevel 1 exit /b 0
:failed
pause
