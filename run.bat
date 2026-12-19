@echo off
REM Casino Tycoon (elle.cty) - standalone browser window
cd /d "%~dp0"
python run-standalone.py %*
if errorlevel 1 pause
