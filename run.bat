@echo off
REM EffluentWatch AI - one-command start (Windows). Creates .venv on first run.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Creating virtual environment...
    py -3.11 -m venv .venv 2>nul || python -m venv .venv
    .venv\Scripts\python -m pip install --upgrade pip >nul
    .venv\Scripts\python -m pip install -r requirements.txt || goto :error
)
if not exist backend\models\trained_models\rf_cod.joblib (
    echo Training models on the UCI plant data...
    .venv\Scripts\python -m experiments.soft_sensor.train_real || goto :error
)
echo.
echo  EffluentWatch AI is starting at http://127.0.0.1:5000
echo  Press Ctrl+C to stop.
echo.
start "" http://127.0.0.1:5000
.venv\Scripts\python -m backend.api.main
goto :eof
:error
echo Setup failed. See the messages above.
exit /b 1
