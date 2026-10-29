@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8

title CorridorKey 2.0 - Nuke Plugin Installer

echo ================================================================================
echo           CORRIDORKEY 2.0 - FOUNDRY NUKE PLUGIN INSTALLER
echo       Native-Resolution AI Matting ^& Keying Studio for VFX Artists
echo ================================================================================
echo.

:: 1. Search for 64-bit Python 3.12 via the py launcher
set "PYTHON_CMD="

where py >nul 2>&1
if %ERRORLEVEL% equ 0 (
    for %%V in (3.12) do (
        if not defined PYTHON_CMD (
            py -%%V-64 -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)" >nul 2>&1
            if !ERRORLEVEL! equ 0 (
                set "PYTHON_CMD=py -%%V-64"
                goto :python_found
            )
        )
    )
)

:: 2. Look for 'python' in system PATH (must be Python 3.12, 64-bit)
where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)" >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        set "PYTHON_CMD=python"
        goto :python_found
    )
)

:: 3. Check common 64-bit Windows installation paths
for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "C:\Program Files\Python312\python.exe"
    "C:\Python312\python.exe"
) do (
    if exist %%P (
        %%P -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)" >nul 2>&1
        if !ERRORLEVEL! equ 0 (
            set "PYTHON_CMD=%%~P"
            goto :python_found
        )
    )
)

:: 4. Check if local portable python already exists
if exist "%~dp0python_portable\python.exe" (
    "%~dp0python_portable\python.exe" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)" >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        set "PYTHON_CMD=%~dp0python_portable\python.exe"
        goto :python_found
    )
)

:: 5. No supported 64-bit Python found — automatically download portable Python 3.12!
echo ================================================================================
echo [*] No compatible 64-bit Python 3.12 found in system PATH.
echo [*] Automatically downloading portable 64-bit Python 3.12 (approx. 40 MB)...
echo ================================================================================
echo.

set "PY_URL=https://github.com/astral-sh/python-build-standalone/releases/download/20250115/cpython-3.12.8+20250115-x86_64-pc-windows-msvc-install_only.tar.gz"
set "PORTABLE_DIR=%~dp0python_portable"
set "TAR_FILE=%TEMP%\cpython-3.12.8-amd64.tar.gz"

if not exist "!PORTABLE_DIR!" mkdir "!PORTABLE_DIR!"

where curl >nul 2>&1
if !ERRORLEVEL! equ 0 (
    curl -L --retry 3 --connect-timeout 15 -o "!TAR_FILE!" "!PY_URL!"
) else (
    echo [*] Downloading with PowerShell...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; (New-Object Net.WebClient).DownloadFile('!PY_URL!', '!TAR_FILE!')"
)

if exist "!TAR_FILE!" (
    echo [*] Extracting portable Python...
    tar -xzf "!TAR_FILE!" -C "!PORTABLE_DIR!" --strip-components=1
    del /f /q "!TAR_FILE!" >nul 2>&1

    if exist "!PORTABLE_DIR!\python.exe" (
        set "PYTHON_CMD=!PORTABLE_DIR!\python.exe"
        echo [OK] Portable 64-bit Python 3.12 successfully installed!
        echo.
        goto :python_found
    )
)

echo [ERROR] Failed to automatically download portable Python.
echo Please check your internet connection or install 64-bit Python from https://www.python.org/downloads/
echo.
pause
exit /b 1

:python_found
echo [OK] Using Python: %PYTHON_CMD%
echo.

:: Launch install.py passing any arguments
:: PYTHON_CMD is either a py launcher command (for example, "py -3.12-64")
:: or a full path to python.exe.  The latter can contain spaces when installed
:: under LocalAppData, so invoke it as a quoted executable path.
if exist "%PYTHON_CMD%" (
    "%PYTHON_CMD%" "%~dp0install.py" %*
) else (
    %PYTHON_CMD% "%~dp0install.py" %*
)
set "INSTALL_STATUS=%ERRORLEVEL%"

echo.
if %INSTALL_STATUS% equ 0 (
    echo [DONE] CorridorKey 2.0 installation finished successfully.
) else (
    echo [WARNING] Installation ended with error code %INSTALL_STATUS%.
)
echo.
pause
exit /b %INSTALL_STATUS%
