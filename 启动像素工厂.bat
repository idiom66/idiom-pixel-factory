@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
if not exist ".venv\Scripts\pythonw.exe" goto missing
start "" ".venv\Scripts\pythonw.exe" -m idiom_pixel_factory
exit /b 0

:missing
echo The local Python environment was not found.
echo Please run the install script first, then try again.
pause
exit /b 1
