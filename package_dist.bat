@echo off
setlocal
where py >nul 2>&1 && (py -3 "%~dp0package_dist.py" & pause & exit /b 0)
where python >nul 2>&1 && (python "%~dp0package_dist.py" & pause & exit /b 0)
echo Python not found.
pause
