@echo off
setlocal
cd /d "%~dp0"

if not exist "%~dp0app\.venv\Scripts\python.exe" (
    echo Gemma Studio is not installed yet. Running Windows Installer...
    call "%~dp0Install-Gemma-Studio-Windows.bat"
    exit /b %errorlevel%
)

if exist "%~dp0app\.venv\Scripts\pythonw.exe" (
    start "" "%~dp0app\.venv\Scripts\pythonw.exe" "%~dp0app\gemma_studio_app.py"
) else (
    "%~dp0app\.venv\Scripts\python.exe" "%~dp0app\gemma_studio_app.py"
)
endlocal
