import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from flask import Flask, abort, redirect, render_template, request, url_for

app = Flask(__name__, instance_relative_config=True)
key_file = Path(app.instance_path) / "omdb-key.txt"
omdb_key = os.environ.get("OMDB_API_KEY", "").strip()
if not omdb_key and key_file.is_file():
    omdb_key = key_file.read_text(encoding="utf-8-sig").strip()

app.config.from_mapping(
    DATABASE=os.environ.get("SCREENWISH_DATABASE", str(Path(app.instance_path) / "requests.sqlite3")),
    OMDB_API_KEY=omdb_key,
    MAX_CONTENT_LENGTH=16 * 1024,
)
KINDS = {"movie": "Movie", "series": "TV show"}
OMDB_ID = re.compile(r"tt[0-9]{7,}")


def connect():
    path = Path(app.config["DATABASE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL,
            requester TEXT NOT NULL, requested_at TEXT NOT NULL,
            year TEXT, imdb_id TEXT, rating TEXT, poster TEXT,
            completed INTEGER NOT NULL DEFAULT 0
        )
    """)
    columns = "PRAGMA table_info(requests)"
    if not any(column["name"] == "completed" for column in db.execute(columns)):
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not any(column["name"] == "completed" for column in db.execute(columns)):
                db.execute("ALTER TABLE requests ADD COLUMN completed INTEGER NOT NULL DEFAULT 0")
    return db


def omdb(**params):
    query = urlencode({"apikey": app.config["OMDB_API_KEY"], **params})
    try:
        with urlopen(f"https://www.omdbapi.com/?{query}", timeout=4) as response:
            return json.load(response)
    except (OSError, ValueError):
        return {"Response": "False", "Error": "Lookup is temporarily unavailable."}


def poster_url(item):
    poster = item.get("Poster", "")
    try:
        url = urlsplit(poster)
        if url.scheme == "https" and url.hostname:
            return poster
    except ValueError:
        pass
    return None


@app.get("/")
def home():
    return render_template("index.html", page="new", kinds=KINDS)


@app.get("/search")
def search():
    title = request.args.get("title", "").strip()
    kind = request.args.get("kind", "movie")
    error = None
    results = []
    if not title or len(title) > 200 or kind not in KINDS:
        error = "Enter a title up to 200 characters and choose a media type."
    elif not app.config["OMDB_API_KEY"]:
        error = "Title lookup is unavailable. You can still add a request manually."
    else:
        data = omdb(s=title, type=kind)
        if data.get("Response") == "True":
            results = [
                {**item, "poster": poster_url(item)}
                for item in data.get("Search", [])
                if OMDB_ID.fullmatch(item.get("imdbID", ""))
            ]
        if not results:
            if data.get("Error") in {"Movie not found!", "Series not found!"}:
                error = "No matches found. Try another title or add it manually."
            else:
                error = "Lookup could not return matches. Try a more specific title or add it manually."
    return render_template("index.html", page="new", kinds=KINDS, title=title,
                           kind=kind, results=results, search_error=error)


@app.post("/requests")
def add_request():
    title = request.form.get("title", "").strip()
    kind = request.form.get("kind", "")
    requester = request.form.get("requester", "").strip()
    imdb_id = request.form.get("imdb_id", "")
    error = None
    year = rating = poster = None

    if not title or len(title) > 200 or not requester or len(requester) > 80 or kind not in KINDS:
        error = "Enter a title up to 200 characters, your name up to 80 characters, and a media type."
    elif imdb_id:
        if app.config["OMDB_API_KEY"] and OMDB_ID.fullmatch(imdb_id):
            item = omdb(i=imdb_id)
            if item.get("Response") == "True" and item.get("Type") == kind:
                title = item["Title"]
                year = item.get("Year")
                rating = item.get("imdbRating")
                poster = poster_url(item)
                if rating == "N/A":
                    rating = None
            else:
                error = "Could not load that title. Search again or submit it manually below."
        else:
            error = "Title lookup is unavailable. Submit the title manually below."

    if error:
        return render_template("index.html", page="new", kinds=KINDS, title=title,
                               kind=kind, requester=requester, form_error=error), 400

    with closing(connect()) as db, db:
        db.execute("""
            INSERT INTO requests (title, kind, requester, requested_at, year, imdb_id, rating, poster)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (title, kind, requester, datetime.now(timezone.utc).isoformat(),
              year, imdb_id or None, rating, poster))
    return redirect(url_for("requests_list", added=1), code=303)


@app.get("/requests")
def requests_list():
    with closing(connect()) as db:
        items = db.execute("SELECT * FROM requests ORDER BY id DESC").fetchall()
    return render_template("index.html", page="list", kinds=KINDS, items=items,
                           added=request.args.get("added") == "1")


@app.post("/requests/<int:item_id>/completion")
def update_completion(item_id):
    completed = request.form.get("completed")
    requested_at = request.form.get("requested_at")
    if completed not in {"0", "1"}:
        abort(400)
    with closing(connect()) as db, db:
        result = db.execute("UPDATE requests SET completed = ? WHERE id = ? AND requested_at = ?",
                            (int(completed), item_id, requested_at))
        if not result.rowcount:
            abort(404)
    return redirect(url_for("requests_list"), code=303)


@app.post("/requests/<int:item_id>/delete")
def delete_request(item_id):
    with closing(connect()) as db, db:
        db.execute("DELETE FROM requests WHERE id = ? AND requested_at = ?",
                   (item_id, request.form.get("requested_at")))
    return redirect(url_for("requests_list"), code=303)
