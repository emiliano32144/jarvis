@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "DIR=%~dp0"
set "VBS=%~dp0ZORRO.vbs"
set "STARTMENU=%APPDATA%\Microsoft\Windows\Start Menu\Programs"

echo.
echo  Instalando ZORRO...
echo  ───────────────────────────────────────

:: ── 1. Acceso directo en Menú Inicio ────────────────────────────────────────
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -Com WScript.Shell; ^
   $s  = $ws.CreateShortcut('%STARTMENU%\ZORRO.lnk'); ^
   $s.TargetPath       = 'wscript.exe'; ^
   $s.Arguments        = '\"%VBS%\"'; ^
   $s.WorkingDirectory = '%DIR%'; ^
   $s.Description      = 'ZORRO - Sistema de Inteligencia Artificial'; ^
   $s.IconLocation     = '%SystemRoot%\System32\imageres.dll,109'; ^
   $s.Save()"

if %errorlevel%==0 (
    echo  [OK] Acceso directo creado en el Menu Inicio
) else (
    echo  [!!] Error al crear acceso directo
)

:: ── 2. Tarea programada: arranque automático al iniciar sesión ───────────────
schtasks /delete /tn "ZORRO_IA" /f >nul 2>&1

schtasks /create ^
  /tn "ZORRO_IA" ^
  /tr "wscript.exe \"%VBS%\"" ^
  /sc ONLOGON ^
  /delay 0000:20 ^
  /f ^
  /rl HIGHEST >nul 2>&1

if %errorlevel%==0 (
    echo  [OK] ZORRO arrancara automaticamente al iniciar sesion (20s de retraso)
) else (
    echo  [!!] Error al crear tarea. Intentando sin privilegios elevados...
    schtasks /create /tn "ZORRO_IA" /tr "wscript.exe \"%VBS%\"" /sc ONLOGON /delay 0000:20 /f >nul 2>&1
    if !errorlevel!==0 (echo  [OK] Tarea creada) else (echo  [!!] No se pudo crear la tarea)
)

:: ── 3. Instrucciones para anclar ─────────────────────────────────────────────
echo.
echo  ───────────────────────────────────────
echo  Para anclar al inicio:
echo    1. Abre el Menu Inicio (tecla Windows)
echo    2. Busca  ZORRO
echo    3. Click derecho → Anclar al inicio
echo  ───────────────────────────────────────
echo.
pause
