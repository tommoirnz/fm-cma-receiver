@echo off
rem Starts the FM receiver without opening the radioconda prompt or GNU Radio Companion.
title FM receiver - closing this window stops the radio
cd /d "%~dp0"

rem Look for radioconda in the usual places. If yours is elsewhere, put its folder here:
set "RC="
if not defined RC if exist "%USERPROFILE%\radioconda\Scripts\activate.bat" set "RC=%USERPROFILE%\radioconda"
if not defined RC if exist "%LOCALAPPDATA%\radioconda\Scripts\activate.bat" set "RC=%LOCALAPPDATA%\radioconda"
if not defined RC if exist "%ProgramData%\radioconda\Scripts\activate.bat" set "RC=%ProgramData%\radioconda"
if not defined RC if exist "C:\radioconda\Scripts\activate.bat" set "RC=C:\radioconda"
if not defined RC goto notfound

echo Starting the radio. This takes several seconds...
call "%RC%\Scripts\activate.bat" "%RC%"

rem Turn the flowgraph into a program, then run it
python -c "from gnuradio.grc.compiler import main; main()" fm_cma_receiver.grc
if not exist fm_cma_receiver.py goto failed
python fm_cma_receiver.py
if errorlevel 1 goto failed
exit /b 0

:notfound
echo radioconda was not found. Open start_radio.bat in Notepad and put its folder after RC=
pause
exit /b 1

:failed
echo.
echo The radio stopped with an error. The message above says why.
echo Check that the dongle is plugged in and that GNU Radio is not already using it.
pause
exit /b 1
