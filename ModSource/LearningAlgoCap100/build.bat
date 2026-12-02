@echo off
chcp 65001 >nul
setlocal
rem 源码放在 游戏目录\ModSource\LearningAlgoCap100，编译结果输出到 游戏目录\Mods\LearningAlgoCap100
rem （.bat 不能放进 Mods 文件夹，否则游戏的模组扫描会拒绝加载）
set "GAME=%~dp0..\.."
set "MANAGED=%GAME%\Probably Stolen_Data\Managed"
set "OUTDIR=%GAME%\Mods\LearningAlgoCap100"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" ( echo 找不到 csc.exe & pause & exit /b 1 )
if not exist "%MANAGED%\Assembly-CSharp.dll" ( echo 找不到游戏 DLL：%MANAGED% & pause & exit /b 1 )
if not exist "%OUTDIR%" mkdir "%OUTDIR%"
"%CSC%" /nologo /noconfig /nostdlib+ /target:library /optimize+ /codepage:65001 /out:"%OUTDIR%\LearningAlgoCap100.dll" ^
  /r:"%MANAGED%\mscorlib.dll" /r:"%MANAGED%\System.dll" /r:"%MANAGED%\System.Core.dll" ^
  /r:"%MANAGED%\netstandard.dll" /r:"%MANAGED%\Assembly-CSharp.dll" /r:"%MANAGED%\0Harmony.dll" ^
  /r:"%MANAGED%\UnityEngine.dll" /r:"%MANAGED%\UnityEngine.CoreModule.dll" ^
  "%~dp0LearningAlgoCap100.cs"
if errorlevel 1 ( echo. & echo 编译失败，请把上面的报错发给 Claude。 ) else ( echo. & echo 编译成功：已生成 Mods\LearningAlgoCap100\LearningAlgoCap100.dll )
pause
