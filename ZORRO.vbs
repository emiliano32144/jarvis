Set oShell = CreateObject("WScript.Shell")
oShell.Run """" & Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName,"\")) & "arrancar.bat""", 0, False
