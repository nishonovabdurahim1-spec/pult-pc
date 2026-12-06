@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>&1 && (set PY=py) || (set PY=python)

echo [1/5] Kutubxonalar o'rnatilmoqda...
%PY% -m pip install -r requirements.txt pyinstaller || goto :err

echo [2/5] Ikonka yaratilmoqda...
%PY% make_icon.py || goto :err

echo [3/5] ADB (platform-tools) tekshirilmoqda...
if not exist platform-tools\adb.exe (
  powershell -NoProfile -Command "Invoke-WebRequest https://dl.google.com/android/repository/platform-tools-latest-windows.zip -OutFile pt.zip; Expand-Archive pt.zip -DestinationPath . -Force; Remove-Item pt.zip" || goto :err
)

echo [4/5] Pult.exe yig'ilmoqda (1-3 daqiqa)...
%PY% -m PyInstaller --noconfirm --clean --onefile --noconsole --name Pult --icon pult.ico ^
  --add-data "index.html;." ^
  --add-data "jsQR.js;." ^
  --hidden-import pystray._win32 ^
  --collect-submodules comtypes --collect-submodules pycaw --collect-all segno ^
  server.py || goto :err

echo [5/5] O'rnatuvchi (Inno Setup) tekshirilmoqda...
set ISCC=
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set ISCC=%%P
if defined ISCC (
  %ISCC% pult.iss && echo Tayyor: Output\Pult-Setup.exe
) else (
  echo Inno Setup topilmadi - faqat dist\Pult.exe tayyor. O'rnatuvchi kerak bo'lsa: https://jrsoftware.org/isdl.php
)
echo.
echo Tayyor: dist\Pult.exe
pause
exit /b 0
:err
echo.
echo XATO yuz berdi - yuqoridagi xabarni o'qing.
pause
exit /b 1
