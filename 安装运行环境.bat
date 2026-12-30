@echo off
setlocal
cd /d "%~dp0"
echo Preparing the local Python environment for idiom-pixel-factory...
echo This only needs to be done once.
where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3.12"
) else (
    set "PY=python"
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating a virtual environment...
    %PY% -m venv .venv
    if errorlevel 1 goto failed
)
echo Installing dependencies. Please wait...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --retries 3 --timeout 30 -i https://mirrors.bfsu.edu.cn/pypi/web/simple -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Installation complete. You can now run the launch bat file.
pause
exit /b 0

:failed
echo.
echo Setup failed. Check your network connection and try again.
pause
exit /b 1
