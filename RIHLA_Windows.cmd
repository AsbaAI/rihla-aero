@echo off
cd /d "%~dp0"
py -3.12 demarrer.py
if errorlevel 1 pause
