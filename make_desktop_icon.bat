@echo off
rem Run once: puts an "FM Radio" icon on the desktop that runs start_radio.bat
set "HERE=%~dp0"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'FM Radio.lnk')); $s.TargetPath=$env:HERE+'start_radio.bat'; $s.WorkingDirectory=$env:HERE; $s.IconLocation=$env:HERE+'radio.ico'; $s.WindowStyle=7; $s.Save()"
if errorlevel 1 (echo The icon could not be made.) else (echo Done: look for "FM Radio" on your desktop.)
pause
