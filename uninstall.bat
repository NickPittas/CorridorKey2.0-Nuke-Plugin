@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8

title CorridorKey 2.0 - Nuke Plugin Uninstaller

echo ================================================================================
echo           CORRIDORKEY 2.0 - PLUGIN UNINSTALLER
echo ================================================================================
echo.

set "PYTHON_CMD="
where py >nul 2>&1
if %ERRORLEVEL% equ 0 (
    set "PYTHON_CMD=py -3"
    goto :run_uninstall
)

where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    set "PYTHON_CMD=python"
    goto :run_uninstall
)

for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "C:\Program Files\Python312\python.exe"
    "C:\Program Files\Python311\python.exe"
    "C:\Program Files\Python310\python.exe"
) do (
    if exist %%P (
        set "PYTHON_CMD=%%~P"
        goto :run_uninstall
    )
)

echo [ERROR] Python not found to run uninstaller.
pause
exit /b 1

:run_uninstall
%PYTHON_CMD% "%~dp0uninstall.py" %*
echo.
pause
