#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
mkdir -p imports
[ -f ../saved_posts.html ] && [ ! -f imports/saved_posts.html ] && cp ../saved_posts.html imports/saved_posts.html || true
[ -f ../saved_collections.html ] && [ ! -f imports/saved_collections.html ] && cp ../saved_collections.html imports/saved_collections.html || true
python -c "from app.database import init_db; init_db()"
python -c "from app.importer import import_exports; from pathlib import Path; p=Path('imports/saved_posts.html'); c=Path('imports/saved_collections.html'); print(import_exports(str(p),str(c) if c.exists() else None) if p.exists() else 'No exports found. Put your HTML files in imports/.')"
python -m webbrowser http://127.0.0.1:8000 >/dev/null 2>&1 &
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
