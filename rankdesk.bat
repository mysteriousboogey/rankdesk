@echo off
title RankDesk
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul && goto run
echo.
echo   First start: installing what RankDesk needs. This happens only once.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
where uv >nul 2>nul && goto run
echo.
echo   The setup did not finish. Check your internet connection and start again.
if "%~1"=="" pause
exit /b 1
:run
echo   Starting RankDesk
uv run --script "app\app.py" %*
if errorlevel 1 (
  echo.
  echo   RankDesk stopped because of the problem above.
  if "%~1"=="" pause
  exit /b 1
)
