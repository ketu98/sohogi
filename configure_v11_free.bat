@echo off
setlocal
cd /d "%~dp0"

echo.
echo ============================================
echo  Sohogi V11.5 Free Local Research Setup
echo ============================================
echo.

where ollama >nul 2>nul
if errorlevel 1 (
    echo Ollama is not installed or is not in PATH.
    echo Install Ollama first from its official website, then rerun this file.
    pause
    exit /b 1
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo Created .env.
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    python -m venv .venv
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt

echo.
echo Pulling the default local model...
ollama pull qwen3:4b

echo.
echo Setup completed.
echo Start Sohogi with run_v11_free.bat
pause
