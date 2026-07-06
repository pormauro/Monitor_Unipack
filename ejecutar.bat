@echo off
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" SyncroSnifferWaveshare.py
) else (
    python SyncroSnifferWaveshare.py
)

pause
