"""SQLite 记录来源、条目、角色与多对多关系。写入新版本后再整体切换。"""
import json
import sqlite3
from pathlib import Path
from contextlib import closing
from tempfile import NamedTemporaryFile

from . import DB

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE sources (name TEXT PRIMARY KEY, version TEXT, sha256 TEXT);
CREATE TABLE anime (id INTEGER PRIMARY KEY, bgm INTEGER UNIQUE, title TEXT NOT NULL,
                    priority INTEGER, payload TEXT NOT NULL);
CREATE TABLE characters (id INTEGER PRIMARY KEY, bgm INTEGER UNIQUE, name TEXT NOT NULL,
                         priority INTEGER, payload TEXT NOT NULL);
CREATE TABLE anime_characters (
    anime_id INTEGER REFERENCES anime(id), character_id INTEGER REFERENCES characters(id),
    role INTEGER, position INTEGER, PRIMARY KEY(anime_id, character_id)
);
CREATE INDEX by_character ON anime_characters(character_id);
CREATE INDEX anime_title ON anime(title);
CREATE INDEX character_name ON characters(name);
"""


def encode(row):
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def publish(anime, roles, relations, version, digest, target=DB):
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, suffix=".building", delete=False) as tmp:
        draft = Path(tmp.name)
    try:
        with closing(sqlite3.connect(draft)) as db, db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO sources VALUES ('bangumi',?,?)", (version, digest))
            db.execute("INSERT INTO sources VALUES ('mal','local',NULL)")
            for table, rows, name in [("anime", anime, "title"), ("characters", roles, "name")]:
                db.executemany(f"INSERT INTO {table} VALUES (?,?,?,?,?)", (
                    (r["id"], r.get("bgm"), r[name], i, encode(r)) for i, r in enumerate(rows)))
            db.executemany("INSERT INTO anime_characters VALUES (?,?,?,?)", relations)
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("新库完整性校验失败")
            if db.execute("""SELECT 1 FROM characters c WHERE NOT EXISTS
                (SELECT 1 FROM anime_characters a WHERE a.character_id=c.id) LIMIT 1""").fetchone():
                raise ValueError("存在无归属角色")
        if target.exists():
            # Windows 下其他只读进程可能仍持有文件句柄，使用 SQLite 的事务式备份。
            with closing(sqlite3.connect(draft)) as source, closing(sqlite3.connect(target)) as dest:
                source.backup(dest)
        else:
            draft.replace(target)
    finally:
        draft.unlink(missing_ok=True)
