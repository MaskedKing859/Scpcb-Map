@echo off
setlocal

if not "%~1"=="" goto run_arguments

set /p "Save_File=Save name or path (example: 1111): "
if not defined Save_File (
    echo A save name or path is required.
    exit /b 2
)

set /p "PrintAll=Print all room coordinates? (y or n): "
if /I "%PrintAll%"=="y" goto run_verbose
if /I "%PrintAll%"=="n" goto run_concise

echo Please answer y or n.
exit /b 2

:run_arguments
call "%~dp0Scripts\map-tools.bat" parity %*
goto finish

:run_verbose
call "%~dp0Scripts\map-tools.bat" parity --output "%Save_File%"
goto finish

:run_concise
call "%~dp0Scripts\map-tools.bat" parity "%Save_File%"
goto finish

:finish
exit /b %errorlevel%
