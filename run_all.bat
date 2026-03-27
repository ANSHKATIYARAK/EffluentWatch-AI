@echo off
echo Starting EffluentWatch Full Stack...
start "EffluentWatch Backend" cmd /c run_backend.bat
timeout /t 2 >nul
start "EffluentWatch Simulator" cmd /c run_simulator.bat
echo Services started!
echo Open http://localhost:5000 in your browser to view the Mission Control Dashboard.
