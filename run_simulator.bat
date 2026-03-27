@echo off
echo Starting EffluentWatch Sensor Simulator...
call d:\IHDT\venv\Scripts\activate
python data\effluent_sensor_simulator.py --nodes 3 --interval 2
pause
