@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 claude_safe_check.py --gui
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo 没有找到 Python。请先安装官方 Python 3，并勾选 Add python.exe to PATH。
    pause
    exit /b 1
  )
  python claude_safe_check.py --gui
)
if errorlevel 1 pause
