@echo off
setlocal
set "VBS=%~dp0ZORRO.vbs"
set "LINK=%USERPROFILE%\Desktop\ZORRO.lnk"

powershell -NoProfile -Command ^
  "$s = (New-Object -COM WScript.Shell).CreateShortcut('%LINK%');" ^
  "$s.TargetPath = '%VBS%';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.Description = 'ZORRO - Sistema de IA';" ^
  "$s.IconLocation = 'C:\Windows\System32\imageres.dll,1';" ^
  "$s.Save()"

echo.
echo Acceso directo creado en el escritorio.
echo Doble click en ZORRO.lnk para arrancar.
pause
