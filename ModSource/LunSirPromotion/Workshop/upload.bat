@echo off
setlocal EnableDelayedExpansion
rem ============================================================
rem  LunSir's Promotion - upload to Steam Workshop (ASCII only)
rem ============================================================
set "HERE=%~dp0"
set "MODDIR=%HERE%..\..\..\Mods\LunSirPromotion"
set "CONTENT=%HERE%content"
set "STEAMCMD=D:\steamcmd\steamcmd.exe"

if not exist "%STEAMCMD%" (
  echo steamcmd.exe was not found at D:\steamcmd\steamcmd.exe
  set /p "STEAMCMD=Enter the full path of steamcmd.exe (no quotes): "
)
if not exist "!STEAMCMD!" (
  echo steamcmd.exe still not found: !STEAMCMD!
  pause
  exit /b 1
)

rem ---- 1. check the files the game needs ----
for %%F in (manifest.xml LunSirPromotion.dll preview.png Localization\zh.csv Localization\en.csv) do (
  if not exist "%MODDIR%\%%F" (
    echo Missing file: %MODDIR%\%%F
    echo Run build.bat first.
    pause
    exit /b 1
  )
)
for %%A in ("%MODDIR%\preview.png") do if %%~zA GTR 1000000 (
  echo preview.png is larger than 1 MB. Steam will reject it.
  pause
  exit /b 1
)

rem ---- 2. copy the whole mod folder into the upload folder ----
if exist "%CONTENT%" rmdir /s /q "%CONTENT%"
xcopy "%MODDIR%\*" "%CONTENT%\" /e /i /y /q >nul
if errorlevel 1 (
  echo Copy failed.
  pause
  exit /b 1
)
echo Upload content prepared: %CONTENT%
dir /b /s "%CONTENT%"
echo.

rem ---- 3. existing item id (0 = first upload) ----
set "PFID=0"
if exist "%HERE%publishedfileid.txt" set /p PFID=<"%HERE%publishedfileid.txt"
if "!PFID!"=="0" (echo This is the FIRST upload. A new private Workshop item will be created.) else (echo Updating Workshop item !PFID!)
echo.

rem ---- 4. change note (English only; edit Chinese notes on the web page) ----
set "NOTE="
set /p "NOTE=Change note in English (press Enter for 'Initial release'): "
if "!NOTE!"=="" set "NOTE=Initial release"

rem ---- 5. write workshop_item.vdf ----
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
  if "!PFID!"=="0" echo   "title" "LunSir's Promotion"
  echo   "changenote" "!NOTE!"
  echo }
)

rem ---- 6. upload ----
echo.
set /p "STEAMUSER=Steam account name (login name, not nickname): "
"!STEAMCMD!" +login !STEAMUSER! +workshop_build_item "%VDF%" +quit
if errorlevel 1 (
  echo.
  echo Upload FAILED. Send the output above to Claude.
  pause
  exit /b 1
)

rem ---- 7. save the item id (steamcmd writes it back into the vdf) ----
set "NEWID="
for /f "tokens=2 delims=	 " %%A in ('findstr /c:"publishedfileid" "%VDF%"') do set "NEWID=%%~A"
if defined NEWID if not "!NEWID!"=="0" > "%HERE%publishedfileid.txt" echo !NEWID!
echo.
echo Done. Workshop item id: !NEWID!
echo Open https://steamcommunity.com/sharedfiles/filedetails/?id=!NEWID!
echo Paste description.txt into the description, then set visibility to Public.
pause
