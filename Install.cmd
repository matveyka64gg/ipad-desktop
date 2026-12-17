@echo off
cd /d "%~dp0"
set "envdir=%LOCALAPPDATA%\iPadDesktop\env"
python -c "import sys;assert sys.version_info[:2]==(3,14)" || goto fail
python -m venv "%envdir%" || goto fail
"%envdir%\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
"%envdir%\Scripts\python.exe" configure.py || goto fail
call Start.cmd
call Pair.cmd
exit /b
:fail
pause
exit /b 1
