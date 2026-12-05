@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "NO_PAUSE=0"
if /i "%~1"=="--scheduled" set "NO_PAUSE=1"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" event_learning.py
) else if exist ".runtime\Scripts\python.exe" (
    ".runtime\Scripts\python.exe" event_learning.py
) else (
    echo 専用Pythonが見つかりません。先に database\setup_python.cmd を実行してください。
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)
set "RC=%ERRORLEVEL%"
rem 手で押したときは、結果（PCアプリに任せた案内を含む）を読めるよう最後に止まる（2026-12-05）。
if "%NO_PAUSE%"=="0" pause
exit /b %RC%
