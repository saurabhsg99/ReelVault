# ReelVault

**A private, local-first library for your Instagram saves.** Search, sort, and organize saved Reels and posts from one clean dashboard, with your library stored in a local SQLite database.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Storage](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white)

## Screenshots

![ReelVault library showing saved Reels and collections](docs/images/homepage.png)

## Features

- **Search your saves** by caption, creator, hashtag, note, or Instagram shortcode.
- **Filter and sort** by Reel or post, category, favourite, collection, recently or oldest saved, date added, or creator name. The library opens with recently saved items first.
- **Browse collections** imported from Instagram and see each item's collection names on its card.
- **View post thumbnails** when Instagram makes the image available.
- **Organize your library** with category suggestions, editable categories, personal notes, favourites, and an archive.
- **Import Instagram exports** without duplicating saved URLs. Re-imports preserve your notes, favourites, archived state, and manually chosen categories.
- **Export your library** to CSV.
- **Keep your data local** in SQLite; ReelVault does not need your Instagram password.

## Quick start

### Windows

1. Install [Python 3.10 or newer](https://www.python.org/downloads/). On Windows, enable **Add Python to PATH** during installation.
2. Download or clone this repository.
3. Put your Instagram export files in `imports/`:
   - `saved_posts.html`
   - `saved_collections.html` (optional)
4. Run `run_windows.bat`.
5. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) if it does not open automatically.

The first run creates a virtual environment, installs dependencies, initializes the database, imports any export files it finds, and starts the local server. Keep the terminal window open while using ReelVault.

### macOS and Linux

1. Install Python 3.10 or newer.
2. Put your export files in `imports/` as described above.
3. From the project folder, run:

   ```bash
   chmod +x run_mac_linux.sh
   ./run_mac_linux.sh
   ```
4. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

### Get your Instagram export

Request a download of your Instagram information through Instagram's **Accounts Center**. Include saved posts and collections, then copy `saved_posts.html` and, if available, `saved_collections.html` into ReelVault's `imports/` folder. Export options and labels may vary by Instagram version.

You can also put the files in the directory one level above the project folder; the run scripts copy them into `imports/` if they are not already there.

## Re-importing updated exports

After downloading a newer export, replace the files in `imports/`, then click **Re-import export** in ReelVault. The importer matches posts by their canonical Instagram URL, so re-importing does not create duplicate entries.

Imported collection membership follows the latest export. ReelVault keeps local notes, favourites, archive state, and manually selected categories when refreshing imported records. To remove old membership data or refresh collection membership, re-import `saved_collections.html` too.

## How categories work

ReelVault suggests categories using caption text, hashtags, creator information, and imported collection names. Suggestions are local keyword-based rules, not AI analysis of the Reel. You can change a category from **Edit notes** on a card.

## Privacy and limitations

- The server binds to `127.0.0.1`, so it is available only on your own computer by default.
- Your ReelVault database is `data/reelvault.db`. Back it up by stopping the app and copying this file.
- Instagram exports contain saved-post links and metadata, not the Reel video itself. ReelVault does not download or host videos.
- Thumbnail images are loaded from Instagram when available; unavailable, private, or removed posts may have no thumbnail.
- ReelVault displays imported Instagram collections, but changing collection membership in ReelVault does not update Instagram. Manage those saves in Instagram, then import a fresh export to reflect the changes here.
- ReelVault does not ask for your Instagram password or use private Instagram APIs.

## Troubleshooting

- **`python` is not recognized (Windows):** reinstall Python with **Add Python to PATH** enabled, then open a new terminal.
- **The library is empty:** check that `saved_posts.html` is in `imports/`, then click **Re-import export**.
- **Collections are missing:** include `saved_collections.html` in `imports/` and re-import.
- **The page will not load:** make sure the run script's terminal is still open and visit `http://127.0.0.1:8000`.
- **Port 8000 is already in use:** stop the other local server or change the port in the run script and use the matching address.

## Tech stack

- Python 3.10+
- FastAPI and Uvicorn
- SQLite
- HTML, CSS, and vanilla JavaScript
- Beautiful Soup and lxml for parsing Instagram's exported HTML

## Project structure

```text
ReelVault/
├── app/
│   ├── main.py              FastAPI app and API routes
│   ├── importer.py          Instagram export parser and category suggestions
│   ├── database.py          SQLite schema and connection setup
│   └── static/
│       ├── index.html       App interface
│       ├── app.js           Search, cards, filters, and interactions
│       └── style.css        Layout and styling
├── data/                    Local SQLite database (created on first run)
├── imports/                 Instagram export HTML files
├── requirements.txt
├── run_windows.bat
└── run_mac_linux.sh
```

## Run manually

```bash
python -m venv .venv
# Activate the virtual environment, then:
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The app initializes the database when the server starts. To import exports manually, use the **Re-import export** button in the app.

## Contributing

Bug reports and pull requests are welcome. When reporting a problem, include your operating system, Python version, and the steps needed to reproduce it. Do not attach your Instagram export or `data/reelvault.db`; those files may contain private information.
