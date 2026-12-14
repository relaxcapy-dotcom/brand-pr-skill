@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 local\start.py
goto done
:python
python local\start.py
:done
pause
