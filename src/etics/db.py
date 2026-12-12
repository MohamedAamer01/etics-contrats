"""Accès à la base SQLite."""
import sqlite3
from contextlib import contextmanager

from .config import DB_PATH, SCHEMA_PATH
from .criteria import CRITERIA


@contextmanager
def connect(db_path=DB_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db(db_path=DB_PATH):
    with connect(db_path) as con:
        con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        con.executemany(
            "INSERT OR IGNORE INTO categories(id, code, name, description) VALUES (?,?,?,?)",
            [(c.id, c.code, c.name, c.definition) for c in CRITERIA],
        )


def category_ids(con) -> dict[str, int]:
    return {r["code"]: r["id"] for r in con.execute("SELECT id, code FROM categories")}
