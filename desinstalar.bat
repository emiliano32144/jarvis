@echo off
echo.
echo  Desinstalando ZORRO del inicio...

schtasks /delete /tn "ZORRO_IA" /f >nul 2>&1
if %errorlevel%==0 (echo  [OK] Tarea de arranque eliminada) else (echo  [--] No habia tarea registrada)

del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\ZORRO.lnk" >nul 2>&1
if %errorlevel%==0 (echo  [OK] Acceso directo del Menu Inicio eliminado) else (echo  [--] No habia acceso directo)

echo.
echo  ZORRO ya no arrancara al iniciar Windows.
pause
