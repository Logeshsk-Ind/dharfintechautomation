@echo off
cd /d "%~dp0"
py -3 -m venv venv
if errorlevel 1 (
    echo Python 3 was not found. Install Python 3 from python.org first.
    pause
    exit /b 1
)
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install -r requirements.txt
echo Setup complete.
pause
