@echo off
setlocal
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8

where py >nul 2>&1 && (py -3 "%~dp0build_msi.py" & pause & exit /b 0)
where python >nul 2>&1 && (python "%~dp0build_msi.py" & pause & exit /b 0)

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%~dp0build_msi.py"
    pause
    exit /b 0
)

echo Python not found to build MSI.
pause
