@echo off
echo ╔════════════════════════════════════╗
echo ║  JARVIS - Setup Script (Windows)   ║
echo ╚════════════════════════════════════╝
echo.

:: Verificar Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python no está instalado.
    echo Descárgalo desde https://www.python.org
    pause
    exit /b 1
)
echo [OK] Python encontrado

:: Crear entorno virtual
if not exist "venv" (
    python -m venv venv
    echo [OK] Entorno virtual creado
) else (
    echo [OK] Entorno virtual existente
)

:: Activar venv e instalar dependencias
call venv\Scripts\activate.bat
python -m pip install --upgrade pip --quiet
pip install -r requirements.txt

if %errorlevel% equ 0 (
    echo [OK] Dependencias instaladas
) else (
    echo [ERROR] Fallo al instalar dependencias
    pause
    exit /b 1
)

:: Crear carpetas necesarias
if not exist "data" mkdir data
if not exist "logs" mkdir logs
if not exist "models" mkdir models
echo [OK] Directorios listos

echo.
echo ╔════════════════════════════════════╗
echo ║  SETUP COMPLETADO                  ║
echo ╚════════════════════════════════════╝
echo.
echo Pasos siguientes:
echo.
echo 1. Abre otra terminal y ejecuta:
echo    ollama serve
echo.
echo 2. Descarga los modelos (solo primera vez):
echo    ollama pull qwen2.5-coder:7b
echo    ollama pull deepseek-r1:7b
echo.
echo 3. Activa el entorno y arranca JARVIS:
echo    venv\Scripts\activate
echo    python main.py
echo.
pause
