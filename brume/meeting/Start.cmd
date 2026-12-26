@echo off
setlocal
where py >nul 2>&1
if errorlevel 1 (
    python "%~dp0start.py"
) else (
    py -3 "%~dp0start.py"
)
if errorlevel 1 pause
