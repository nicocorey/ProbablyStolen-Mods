@echo off
setlocal
set "GAME=%~1"
if not defined GAME set "GAME=D:\Steam\steamapps\common\Probably Stolen"
set "MANAGED=%GAME%\Probably Stolen_Data\Managed"
set "OUTDIR=%~dp0..\..\Mods\HopperNightReport"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo csc.exe not found.
    exit /b 1
)
if not exist "%MANAGED%\Assembly-CSharp.dll" (
    echo Game assembly not found in "%MANAGED%".
    exit /b 1
)
if not exist "%OUTDIR%" mkdir "%OUTDIR%"
"%CSC%" /nologo /noconfig /nostdlib+ /target:library /optimize+ /codepage:65001 /out:"%OUTDIR%\HopperNightReport.dll" ^
  /r:"%MANAGED%\mscorlib.dll" /r:"%MANAGED%\System.dll" /r:"%MANAGED%\System.Core.dll" ^
  /r:"%MANAGED%\netstandard.dll" /r:"%MANAGED%\Assembly-CSharp.dll" /r:"%MANAGED%\0Harmony.dll" ^
  /r:"%MANAGED%\UnityEngine.dll" /r:"%MANAGED%\UnityEngine.CoreModule.dll" ^
  "%~dp0HopperNightReport.cs"
exit /b %ERRORLEVEL%
