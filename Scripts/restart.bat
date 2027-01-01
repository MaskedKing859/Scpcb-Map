@echo off
setlocal
set "TASK_NAME=MapToolsServer"

schtasks /End /TN "%TASK_NAME%" >nul 2>&1
powershell.exe -NoProfile -NonInteractive -Command "Start-Sleep -Seconds 2"
if errorlevel 1 exit /b 1
schtasks /Run /TN "%TASK_NAME%"
if errorlevel 1 (
    echo Failed to start scheduled task "%TASK_NAME%".
    exit /b 1
)

echo Restart requested for scheduled task "%TASK_NAME%".
exit /b 0
