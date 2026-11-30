@echo off
cd /d "%~dp0"
py -3 spotlight.py
if errorlevel 1 pause
