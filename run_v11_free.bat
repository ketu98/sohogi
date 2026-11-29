@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

if not exist ".env" (
    copy ".env.example" ".env" >nul
)

for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    set "line=%%A"
    if not "!line!"=="" if not "!line:~0,1!"=="#" (
        set "%%A=%%B"
    )
)

where ollama >nul 2>nul
if errorlevel 1 (
    echo Ollama is not installed or not available in PATH.
    pause
    exit /b 1
)

curl -s http://127.0.0.1:11434/api/tags >nul 2>nul
if errorlevel 1 (
    echo Starting Ollama...
    start "" /min ollama serve
    timeout /t 4 >nul
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating project virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo Failed to create the virtual environment.
        pause
        exit /b 1
    )
)

echo Checking project dependencies...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, bs4" >nul 2>nul
if errorlevel 1 (
    echo Installing project dependencies...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Dependency installation failed.
        pause
        exit /b 1
    )
)

echo Starting Sohogi V11.5...
".venv\Scripts\python.exe" -m uvicorn app.main:app --reload
