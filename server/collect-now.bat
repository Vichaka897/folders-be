@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist logs mkdir logs
call .venv\Scripts\activate
echo Събирам офертите сега (няколко минути)...
python -m fw collect >> logs\collect.log 2>&1
python -m fw status
echo.
echo Готово. Обнови страницата http://localhost:8000
pause
