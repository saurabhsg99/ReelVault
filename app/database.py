from pathlib import Path
import sqlite3
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / 'data' / 'reelvault.db'

def saved_order(value):
    if not value: return None
    value=str(value).strip()
    for fmt in ('%b %d, %Y %I:%M %p','%B %d, %Y %I:%M %p','%b %d, %Y','%B %d, %Y'):
        try: return datetime.strptime(value,fmt).timestamp()
        except ValueError: pass
    try: return datetime.fromisoformat(value).timestamp()
    except ValueError: return None

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.create_function('saved_order',1,saved_order,deterministic=True)
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA journal_mode=WAL')
    return db

def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS media (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          url TEXT NOT NULL UNIQUE, shortcode TEXT, media_type TEXT NOT NULL DEFAULT 'reel',
          caption TEXT DEFAULT '', hashtags TEXT DEFAULT '', creator_name TEXT DEFAULT '', creator_username TEXT DEFAULT '',
          saved_at TEXT DEFAULT '', category TEXT DEFAULT 'Uncategorised', category_source TEXT DEFAULT 'pending',
          category_confidence REAL DEFAULT 0, notes TEXT DEFAULT '', is_favorite INTEGER DEFAULT 0,
          is_archived INTEGER DEFAULT 0, raw_json TEXT DEFAULT '{}', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS collections (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, collection_type TEXT DEFAULT '',
          privacy TEXT DEFAULT '', updated_at TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS media_collections (
          media_id INTEGER NOT NULL REFERENCES media(id) ON DELETE CASCADE,
          collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
          PRIMARY KEY(media_id, collection_id)
        );
        CREATE INDEX IF NOT EXISTS idx_media_category ON media(category);
        CREATE INDEX IF NOT EXISTS idx_media_creator ON media(creator_username);
        CREATE INDEX IF NOT EXISTS idx_media_saved ON media(saved_at);
        CREATE INDEX IF NOT EXISTS idx_media_shortcode ON media(shortcode);
        CREATE INDEX IF NOT EXISTS idx_media_favorite ON media(is_favorite);
        ''')
        # Lightweight migrations for an earlier ReelVault database.
        cols = {r['name'] for r in db.execute('PRAGMA table_info(media)')}
        if 'raw_json' not in cols:
            db.execute("ALTER TABLE media ADD COLUMN raw_json TEXT DEFAULT '{}' ")
