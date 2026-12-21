@echo off
rem Appelé par NSIS (!finalize / !uninstfinalize) pour signer l'installateur et le désinstallateur.
powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0sign.ps1" "%~1"
exit /b %ERRORLEVEL%
