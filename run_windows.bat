@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist imports mkdir imports
if exist ..\saved_posts.html if not exist imports\saved_posts.html copy ..\saved_posts.html imports\saved_posts.html >nul
if exist ..\saved_collections.html if not exist imports\saved_collections.html copy ..\saved_collections.html imports\saved_collections.html >nul
python -c "from app.database import init_db; init_db()"
python -c "from app.importer import import_exports; from pathlib import Path; p=Path('imports/saved_posts.html'); c=Path('imports/saved_collections.html'); print(import_exports(str(p),str(c) if c.exists() else None) if p.exists() else 'No exports found. Put your HTML files in the imports folder.')"
start http://127.0.0.1:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
pause
