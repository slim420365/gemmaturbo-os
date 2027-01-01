@echo off
setlocal enabledelayedexpansion
title Gemma Studio v12.3.4 — Windows Installer
cd /d "%~dp0"

echo ============================================================
echo   Gemma Studio v12.3.4 — Windows One-Click Installer
echo ============================================================
echo.

set "PY_CMD="
where py >nul 2>&1 && (
    py -3 --version >nul 2>&1 && set "PY_CMD=py -3"
)
if not defined PY_CMD (
    where python >nul 2>&1 && (
        python --version >nul 2>&1 && set "PY_CMD=python"
    )
)

if not defined PY_CMD (
    echo [ERROR] Python 3.10+ was not found on this PC.
    echo Please download Python from https://www.python.org/downloads/
    echo IMPORTANT: Check "Add Python to PATH" during installation, then re-run this file.
    echo.
    echo [Doctor] Running unified gemma-doctor health check...
"%~dp0app\.venv\Scripts\python.exe" "%~dp0scripts\gemma-doctor.py"
pause
    exit /b 1
)

echo [1/4] Creating isolated Python virtual environment in app\.venv ...
%PY_CMD% -m venv "%~dp0app\.venv"
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)

echo [2/4] Installing Gemma Studio dependencies ...
"%~dp0app\.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%~dp0app\.venv\Scripts\pip.exe" install -r "%~dp0app\requirements.txt"
if errorlevel 1 (
    echo [WARN] Some optional packages failed; retrying core packages...
    "%~dp0app\.venv\Scripts\pip.exe" install fastapi uvicorn python-multipart httpx pydantic pywebview
)

echo [3/4] Creating Desktop shortcuts with Gemma Suite Crystal icons ...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desk = [Environment]::GetFolderPath('Desktop'); " ^
  "$s1 = $ws.CreateShortcut((Join-Path $desk 'Gemma Studio.lnk')); " ^
  "$s1.TargetPath = '%~dp0Launch-Gemma-Studio-Windows.bat'; " ^
  "$s1.WorkingDirectory = '%~dp0'; " ^
  "$s1.IconLocation = '%~dp0app\assets\gemma-studio.ico'; " ^
  "$s1.Description = 'Gemma Studio v12.3.4 Local AI Workstation'; " ^
  "$s1.Save(); " ^
  "$s2 = $ws.CreateShortcut((Join-Path $desk 'Gemma Studio Updater.lnk')); " ^
  "$s2.TargetPath = '%~dp0app\.venv\Scripts\pythonw.exe'; " ^
  "$s2.Arguments = '"%~dp0app\gemma_studio_updater.py"'; " ^
  "$s2.WorkingDirectory = '%~dp0app'; " ^
  "$s2.IconLocation = '%~dp0app\assets\icons\updater.ico'; " ^
  "$s2.Description = 'Gemma Studio Updater'; " ^
  "$s2.Save();"

echo [3.5/4] Opening Windows Firewall for LAN device pairing (8420/tcp, 8421/tcp, 48420/udp) ...
netsh advfirewall firewall show rule name="Gemma Studio LAN" >nul 2>&1 || (
  powershell -NoProfile -Command "Start-Process cmd -ArgumentList '/c netsh advfirewall firewall add rule name=\"Gemma Studio LAN\" dir=in action=allow protocol=TCP localport=8420,8421 ^& netsh advfirewall firewall add rule name=\"Gemma Studio Discovery\" dir=in action=allow protocol=UDP localport=48420' -Verb RunAs -Wait" >nul 2>&1
)

echo [4/4] Checking for Ollama ...
where ollama >nul 2>&1
if errorlevel 1 (
    echo [TIP] Ollama is not installed yet. Download it free at https://ollama.com/download
    echo       Then run: ollama pull gemma3:1b   (or gemma3:4b for 8GB+ RAM PCs)
) else (
    echo [OK] Ollama detected!
)

echo.
echo ============================================================
echo   Installation Complete! Desktop shortcuts created.
echo ============================================================
set /p RUNNOW="Launch Gemma Studio now? (Y/N): "
if /i "%RUNNOW%"=="Y" start "" "%~dp0Launch-Gemma-Studio-Windows.bat"
endlocal
