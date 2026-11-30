@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist logs mkdir logs
if not exist .venv\Scripts\python.exe python -m venv .venv
call .venv\Scripts\activate
echo Инсталиране на библиотеките...
python -m pip install -q -r requirements.txt >> logs\install.log 2>&1
python -m playwright install chromium >> logs\install.log 2>&1
echo Сървърът тръгва на http://localhost:8000 (не затваряй този прозорец)
start "" http://localhost:8000
python -m fw serve >> logs\server.log 2>&1
echo.
echo Сървърът спря. Подробности: logs\server.log
pause
