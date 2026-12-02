@echo off
rem Check all mods in ..\..\Mods against the current game DLL. Keep this file ASCII only.
setlocal
set "PY=python"
where python >NUL 2>&1
if errorlevel 1 set "PY=%USERPROFILE%\miniconda3\python.exe"
if not "%PY%"=="python" if not exist "%PY%" set "PY=%USERPROFILE%\anaconda3\python.exe"
set "PYTHONIOENCODING=utf-8"
chcp 65001 >NUL
"%PY%" "%~dp0pstool.py" --dll "%~dp0..\..\Probably Stolen_Data\Managed\Assembly-CSharp.dll" check-mod "%~dp0..\..\Mods" > "%~dp0check_result.txt" 2>&1
type "%~dp0check_result.txt"
echo.
echo Result saved to check_result.txt
pause
