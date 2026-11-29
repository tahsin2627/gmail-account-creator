@echo off
setlocal
cd /d "%~dp0"
echo === gmail-factory setup ===

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found.
  echo Install Python 3.12 from https://www.python.org/downloads/windows/
  echo Tick "Add python.exe to PATH" during install, then re-run this file.
  pause & exit /b 1
)

py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,11) else 1)"
if errorlevel 1 (
  echo Python 3.11 or newer is required.
  pause & exit /b 1
)

if not exist .venv (
  py -3 -m venv .venv || ( echo venv creation failed & pause & exit /b 1 )
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip wheel --quiet
pip install -r requirements.txt || ( echo dependency install failed & pause & exit /b 1 )

echo Fetching Camoufox browser, this takes a few minutes...
python -m camoufox fetch || ( echo camoufox fetch failed & pause & exit /b 1 )
echo Fetching Chromium fallback...
python -m playwright install chromium

if not exist data mkdir data
if not exist logs mkdir logs
if not exist .env copy .env.example .env >nul

powershell -NoProfile -Command "Add-MpPreference -ExclusionPath '%CD%'" >nul 2>nul
if errorlevel 1 (
  echo.
  echo Defender exclusion not added, open an admin shell and run:
  echo   powershell -Command "Add-MpPreference -ExclusionPath '%CD%'"
)

echo.
echo Setup complete. Next: run.bat doctor
pause
