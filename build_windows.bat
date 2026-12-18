@echo off
rem Genera dist\Orochimaru.exe (necesita Python 3.10+ instalado en Windows)
py -m pip install --upgrade pygame-ce pyinstaller
py -m PyInstaller --onefile --windowed --name Orochimaru main.py
echo.
echo Listo: dist\Orochimaru.exe
pause
