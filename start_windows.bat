@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3.11 -m venv .venv
  if errorlevel 1 py -3 -m venv .venv
)
call ".venv\Scripts\activate.bat"
python -m pip install -r requirements.txt
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo Created .env. Open it and add your Gemini API key.
  echo Then run start_windows.bat again.
  pause
  exit /b 0
)
python app.py
pause
