@echo off
chcp 65001 >nul
cd /d "%~dp0"
title SweepDesk - Gerador de Executavel
echo ==========================================
echo   Gerando SweepDesk.exe (modo rapido)...
echo ==========================================
echo.
set PYTHON_CMD=
where python >nul 2>&1 && set PYTHON_CMD=python
if not defined PYTHON_CMD (
    where py >nul 2>&1 && set PYTHON_CMD=py
)
if not defined PYTHON_CMD (
    echo [ERRO] Python nao encontrado no Windows.
    echo Instale o Python em https://www.python.org/downloads/ marcando 'Add Python to PATH'.
    pause
    exit /b 1
)
if not exist "venv\Scripts\python.exe" (
    echo [1/3] Criando ambiente virtual...
    %PYTHON_CMD% -m venv venv
    if errorlevel 1 (
        echo [ERRO] Falha ao criar o ambiente virtual.
        pause
        exit /b 1
    )
)
echo [2/3] Instalando CustomTkinter e PyInstaller...
"venv\Scripts\python.exe" -m pip install --upgrade pip
"venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [ERRO] Falha ao instalar dependencias. Verifique sua conexao com a internet.
    pause
    exit /b 1
)
echo [3/3] Compilando SweepDesk.exe...
"venv\Scripts\pyinstaller.exe" --noconfirm --onedir --windowed --name SweepDesk --collect-all customtkinter main.py
if errorlevel 1 (
    echo [ERRO] Falha ao gerar o executavel.
    pause
    exit /b 1
)
echo.
echo ==========================================
echo   PRONTO! Executavel criado em:
echo   %~dp0dist\SweepDesk\SweepDesk.exe
echo ==========================================
echo.
start "" "%~dp0dist\SweepDesk\SweepDesk.exe"
explorer "%~dp0dist\SweepDesk"
pause
