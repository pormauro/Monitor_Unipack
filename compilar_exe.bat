@echo off
setlocal
cd /d "%~dp0"

echo =============================================
echo Compilando SyncroSnifferWaveshare.exe
echo =============================================

where py >nul 2>nul
if %errorlevel%==0 (
    set "PYTHON_CMD=py -3"
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PYTHON_CMD=python"
    ) else (
        echo ERROR: No encontre Python.
        pause
        exit /b 1
    )
)

if not exist ".venv\Scripts\python.exe" (
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo ERROR creando entorno virtual.
        pause
        exit /b 1
    )
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller

pyinstaller --clean --onefile --windowed --name SyncroSnifferWaveshare SyncroSnifferWaveshare.py

if errorlevel 1 (
    echo ERROR compilando.
    pause
    exit /b 1
)

if exist "logo.png" (
    copy /Y "logo.png" "dist\logo.png" >nul
)

echo.
echo LISTO.
echo EXE generado en:
echo %CD%\dist\SyncroSnifferWaveshare.exe
echo.
pause
