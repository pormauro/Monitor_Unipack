@echo off
setlocal
cd /d "%~dp0"

set "TARGET=%~dp0ejecutar.bat"
set "WORKDIR=%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$startup=[Environment]::GetFolderPath('Startup'); $shortcut=Join-Path $startup 'SyncroSnifferWaveshare.lnk'; $shell=New-Object -ComObject WScript.Shell; $s=$shell.CreateShortcut($shortcut); $s.TargetPath='%TARGET%'; $s.WorkingDirectory='%WORKDIR%'; $s.WindowStyle=7; $s.Save()"

echo Listo. Syncro Sniffer Waveshare va a arrancar con Windows.
pause
