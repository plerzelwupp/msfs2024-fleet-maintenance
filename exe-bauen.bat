@echo off
rem Baut MSFS-Flottenwartung.exe (eine Datei, ohne Konsolenfenster) fuer Tester ohne Python.
rem Voraussetzung: Python mit dem Launcher "py". Ergebnis: dist\MSFS-Flottenwartung.exe
cd /d "%~dp0"
py -m pip install --upgrade pyinstaller
py -m PyInstaller --noconfirm --onefile --windowed --name MSFS-Flottenwartung MSFS-Flottenwartung.pyw
echo.
echo Fertig: dist\MSFS-Flottenwartung.exe
echo Hinweis: Manche Virenscanner melden selbst gebaute .exe-Dateien faelschlich. Im Zweifel die .pyw verwenden.
pause
