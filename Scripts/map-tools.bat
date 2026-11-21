@echo off
setlocal
python "%~dp0map-tools.py" %*
exit /b %errorlevel%
