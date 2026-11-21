@echo off
set /p "Save_File=: "
set /p "Output=Output all? (y or n) "
set "Save_File=whatpumpkin"
cls

if not "%s%" == "C:\Users\Seans\Downloads\Code\Map\Scripts\map-tools.py" (
	set "s=Scripts\map-tools.py"
)

if "%Output%" == "y" (
	%s% parity --output %Save_File%
)
if "%Output%" == "n" (
	%s% parity %Save_File%
)
pause
cls
call Seed_check.bat

