@echo off
cd /d "%~dp0"
echo Pawfect Match - checking Python...
py -3 -c "import sqlite3,sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
  py -3 server.py --open
  goto end
)
python -c "import sqlite3,sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
  python server.py --open
  goto end
)
echo Python 3.10 or newer is needed.
echo Install Python 3 from https://www.python.org/downloads/windows/
echo Then reopen START.bat.
:end
pause
