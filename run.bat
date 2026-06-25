@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if not exist data mkdir data
python main.py >> data\collect.log 2>&1
python upcoming.py 30 >> data\collect.log 2>&1
python generate.py >> data\collect.log 2>&1
python build_site.py >> data\collect.log 2>&1
