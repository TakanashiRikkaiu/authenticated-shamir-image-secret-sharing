@echo off
chcp 65001 > nul
cd /d "%~dp0.."
python -m pip install -r requirements.txt
python src\make_dataset.py
python src\experiment.py --mode all --t 3 --n 5 --block-size 16 --repeats 5
pause
