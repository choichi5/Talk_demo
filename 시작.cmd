@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Talk Demo - 8765
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 goto run_python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 goto run_py
echo Python 3.10 이상이 필요합니다. https://www.python.org/downloads/
pause
exit /b 1
:run_python
python launch.py
goto done
:run_py
py -3 launch.py
:done
if errorlevel 1 pause
