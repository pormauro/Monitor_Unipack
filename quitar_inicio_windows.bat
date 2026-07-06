@echo off
setlocal

powershell -NoProfile -ExecutionPolicy Bypass -Command "$shortcut=Join-Path ([Environment]::GetFolderPath('Startup')) 'SyncroSnifferWaveshare.lnk'; if (Test-Path $shortcut) { Remove-Item $shortcut -Force }"

echo Listo. Se quito el arranque automatico de Windows.
pause
