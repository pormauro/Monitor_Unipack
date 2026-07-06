@echo off
cd /d "%~dp0"

if exist "syncro_sniffer_config.json" (
    del "syncro_sniffer_config.json"
    echo Configuracion borrada.
) else (
    echo No habia configuracion guardada.
)

pause
