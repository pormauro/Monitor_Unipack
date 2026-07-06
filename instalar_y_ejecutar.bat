@echo off
setlocal
cd /d "%~dp0"

echo =============================================
echo Instalando y ejecutando Syncro Sniffer Waveshare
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
        echo Instala Python 3.12 o superior y marca "Add Python to PATH".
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

if errorlevel 1 (
    echo ERROR instalando dependencias.
    pause
    exit /b 1
)

python SyncroSnifferWaveshare.py
