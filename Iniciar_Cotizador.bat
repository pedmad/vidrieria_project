@echo off
title Vidrieria Central - Presupuestos
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" escritorio.py
    exit /b 0
)

if exist ".venv\Scripts\python.exe" (
    start "" ".venv\Scripts\python.exe" escritorio.py
    exit /b 0
)

if exist "dist\VidrieriaCentral_Portable\VidrieriaCentral.exe" (
    start "" "dist\VidrieriaCentral_Portable\VidrieriaCentral.exe"
    exit /b 0
)

echo No se encontro el entorno virtual .venv ni el ejecutable portable.
pause
exit /b 1
