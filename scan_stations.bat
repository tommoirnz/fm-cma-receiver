@echo off
rem Compares the signal quality of the stations in stations.txt. Close the radio first.
title FM station scan
cd /d "%~dp0"

rem Look for radioconda in the usual places. If yours is elsewhere, put its folder here:
set "RC="
if not defined RC if exist "%USERPROFILE%\radioconda\Scripts\activate.bat" set "RC=%USERPROFILE%\radioconda"
if not defined RC if exist "%LOCALAPPDATA%\radioconda\Scripts\activate.bat" set "RC=%LOCALAPPDATA%\radioconda"
if not defined RC if exist "%ProgramData%\radioconda\Scripts\activate.bat" set "RC=%ProgramData%\radioconda"
if not defined RC if exist "C:\radioconda\Scripts\activate.bat" set "RC=C:\radioconda"
if not defined RC goto notfound

echo Scanning the stations in stations.txt. This takes a few minutes...
call "%RC%\Scripts\activate.bat" "%RC%"
python scan_stations.py
echo.
pause
exit /b 0

:notfound
echo radioconda was not found. Open scan_stations.bat in Notepad and put its folder after RC=
pause
exit /b 1
