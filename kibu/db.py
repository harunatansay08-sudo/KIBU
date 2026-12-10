"""Database helpers (SQLite + Python's built-in sqlite3 module).

How it works:
* get_db() opens ONE connection per HTTP request and stores it on Flask's
  `g` object. close_db() closes it automatically when the request ends.
* All queries in the project use "?" placeholders (parameterized queries),
  so user input is never concatenated into SQL. This prevents SQL injection.
"""

from datetime import datetime
from pathlib import Path
import sqlite3

import click
from flask import current_app, g

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "database" / "schema.sql"


def now_str():
    """Current local time as text, e.g. '2026-11-28 14:05:00'."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def tr_lower(value):
    """Turkish-aware lower-case (I -> ı, İ -> i).

    SQLite's own LOWER()/LIKE only understand ASCII letters, so searching
    for 'girne' would not find 'GİRNE'. We register this Python function
    inside SQLite (see get_db) and use it in the job search query.
    """
    if value is None:
        return ""
    return str(value).replace("I", "ı").replace("İ", "i").lower()


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row          # rows behave like dicts: row["title"]
        conn.execute("PRAGMA foreign_keys = ON")  # SQLite needs this per connection
        conn.create_function("tr_lower", 1, tr_lower)
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


# --- Small query helpers so route code stays short and readable -------------

def query_one(sql, params=()):
    return get_db().execute(sql, params).fetchone()


def query_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()


def query_value(sql, params=()):
    row = get_db().execute(sql, params).fetchone()
    return row[0] if row else None


def execute(sql, params=()):
    """Run INSERT/UPDATE/DELETE, commit, and return the new row id."""
    conn = get_db()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.lastrowid


# --- Schema management --------------------------------------------------------

TABLES_IN_DROP_ORDER = [
    "notifications", "interview_video_peers", "interviews", "messages", "applications",
    "jobs", "employer_profiles", "seeker_profiles", "users",
]


def init_db(reset=False):
    """Create all tables. With reset=True existing tables are dropped first."""
    conn = get_db()
    if reset:
        for table in TABLES_IN_DROP_ORDER:
            # Table names come from our own fixed list, never from user input.
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


def is_empty():
    return query_value("SELECT COUNT(*) FROM users") == 0


@click.command("init-db")
@click.option("--reset", is_flag=True, help="Delete ALL data and recreate the tables.")
def init_db_command(reset):
    """flask --app app init-db [--reset]"""
    if reset and not click.confirm("Bu işlem TÜM verileri silecek. Emin misiniz?"):
        click.echo("İptal edildi.")
        return
    init_db(reset=reset)
    click.echo("Veritabanı hazır: " + current_app.config["DATABASE"])


@click.command("seed-db")
def seed_db_command():
    """flask --app app seed-db  (adds demo data only if the database is empty)"""
    from .seed import seed_demo_data

    init_db()
    if not is_empty():
        click.echo("Veritabanında zaten kullanıcı var; demo verisi eklenmedi.")
        return
    seed_demo_data()
    click.echo("Demo verileri eklendi.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_db_command)
