@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 goto fail
python -m PyInstaller --noconfirm --clean --onefile --windowed --icon companion.ico --add-data "companion.png:." --hidden-import pystray._win32 --hidden-import webview.platforms.edgechromium --name "VATSIM Stream Companion" --collect-all certifi spotlight.py
if errorlevel 1 goto fail
xcopy "web\*" "dist\web\" /E /I /Y >nul
if errorlevel 1 goto fail
for %%F in (settings.json appearance.json) do if exist "%%F" if not exist "dist\%%F" copy "%%F" "dist\%%F" >nul
 echo Build complete. Keep the entire dist folder together.
explorer "%~dp0dist"
pause
exit /b 0
:fail
echo Build failed. See the messages above.
pause
exit /b 1
