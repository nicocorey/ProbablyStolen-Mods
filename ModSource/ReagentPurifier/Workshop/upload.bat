@echo off
setlocal EnableDelayedExpansion
rem ============================================================
rem  Reagent Purifier - upload to Steam Workshop (ASCII only)
rem ============================================================
set "HERE=%~dp0"
set "MODDIR=%HERE%..\..\..\Mods\ReagentPurifier"
set "CONTENT=%HERE%content"
set "STEAMCMD=C:\steamcmd\steamcmd.exe"

if not exist "%STEAMCMD%" (
  echo steamcmd.exe was not found at C:\steamcmd\steamcmd.exe
  set /p "STEAMCMD=Enter the full path of steamcmd.exe (no quotes): "
)
if not exist "!STEAMCMD!" (
  echo steamcmd.exe still not found: !STEAMCMD!
  pause
  exit /b 1
)

rem ---- 1. copy the files the game needs into the upload folder ----
if exist "%CONTENT%" rmdir /s /q "%CONTENT%"
mkdir "%CONTENT%"
for %%F in (manifest.xml ReagentPurifier.dll preview.png README.txt) do (
  if not exist "%MODDIR%\%%F" (
    echo Missing file: %MODDIR%\%%F
    pause
    exit /b 1
  )
  copy /y "%MODDIR%\%%F" "%CONTENT%\" >nul
)
echo Upload content prepared: %CONTENT%
echo.

rem ---- 2. existing item id (0 = first upload) ----
set "PFID=0"
if exist "%HERE%publishedfileid.txt" set /p PFID=<"%HERE%publishedfileid.txt"

rem ---- 3. change note ----
set "NOTE="
set /p "NOTE=Change note (press Enter for 'Initial release'): "
if "!NOTE!"=="" set "NOTE=Initial release"

rem ---- 4. write workshop_item.vdf ----
rem visibility: 0=public 1=friends 2=private 3=unlisted. First upload is private.
set "VDF=%HERE%workshop_item.vdf"
> "%VDF%" (
  echo "workshopitem"
  echo {
  echo   "appid" "4348910"
  echo   "publishedfileid" "!PFID!"
  echo   "contentfolder" "%CONTENT%"
  echo   "previewfile" "%MODDIR%\preview.png"
  if "!PFID!"=="0" echo   "visibility" "2"
  if "!PFID!"=="0" echo   "title" "Reagent Purifier"
  echo   "changenote" "!NOTE!"
  echo }
)

rem ---- 5. upload ----
echo.
set /p "STEAMUSER=Steam account name (login name, not nickname): "
"!STEAMCMD!" +login !STEAMUSER! +workshop_build_item "%VDF%" +quit
if errorlevel 1 (
  echo.
  echo Upload FAILED. Send the output above to Claude.
  pause
  exit /b 1
)

rem ---- 6. save the item id (steamcmd writes it back into the vdf) ----
set "NEWID="
for /f "tokens=2 delims=	 " %%A in ('findstr /c:"publishedfileid" "%VDF%"') do set "NEWID=%%~A"
if defined NEWID if not "!NEWID!"=="0" > "%HERE%publishedfileid.txt" echo !NEWID!
echo.
echo Done. Workshop item id: !NEWID!
echo Open https://steamcommunity.com/sharedfiles/filedetails/?id=!NEWID!
echo Paste description.txt into the description, then set visibility to Public.
pause
