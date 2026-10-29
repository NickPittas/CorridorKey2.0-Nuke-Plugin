@echo off
setlocal
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8

where py >nul 2>&1 && (py "%~dp0check_env.py" & pause & exit /b 0)
where python >nul 2>&1 && (python "%~dp0check_env.py" & pause & exit /b 0)

echo Python not found on system.
pause
