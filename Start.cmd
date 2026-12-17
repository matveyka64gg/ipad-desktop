@echo off
cd /d "%~dp0"
start "" "%LOCALAPPDATA%\iPadDesktop\env\Scripts\pythonw.exe" "%~dp0launch.py" server
