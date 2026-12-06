@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>&1 && (set PY=py) || (set PY=python)
%PY% -m pip install -r requirements.txt
echo.
echo Pult ishga tushmoqda. Tray (soat yonida) ikonkasini va QR sahifani qidiring.
%PY% server.py
pause
