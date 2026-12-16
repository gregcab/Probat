@echo off
rem Build a portable Probat.exe - no administrator rights needed, neither to build nor to run.
rem Requires Python 3.10+ installed "for current user" (python.org installer, untick "for all users").
setlocal
cd /d "%~dp0"
if not exist .venv (
    python -m venv .venv || goto :error
)
call .venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller || goto :error
pyinstaller --noconfirm --clean --onefile --windowed --name Probat ^
    --collect-data docx run_probat.py || goto :error
echo.
echo Done: dist\Probat.exe  (copy it anywhere, e.g. %%LOCALAPPDATA%%\Probat, and run it)
exit /b 0
:error
echo Build failed.
exit /b 1
