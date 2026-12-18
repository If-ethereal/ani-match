"""番遇的本地数据。读入一次，查询时只读。"""
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATABASE = ROOT / "database"
IMAGES = DATABASE / "images"
RATING_FILE = ROOT / "src/ratings.json"
RATINGS = json.loads(RATING_FILE.read_bytes()) if RATING_FILE.is_file() else {}


def load_characters():
    with (DATA / "characters.csv").open(encoding="utf8", newline="") as table:
        for row in csv.DictReader(table):
            row["id"] = int(row["id"])
            row["anime_id"] = int(row["anime_id"])
            for key in ("appearance", "traits", "aliases"):
                row[key] = row[key].split()
            yield row


def load_library():
    """进程启动时加载校验过的快照。未导入时仍可用仓库自带的数据。"""
    path = DATABASE / "animatch.db"
    if not path.exists():
        return json.loads((DATA / "anime.json").read_bytes()), list(load_characters()), {}
    with closing(sqlite3.connect(path)) as db:
        anime = [json.loads(s) for s, in db.execute("SELECT payload FROM anime ORDER BY priority")]
        roles = [json.loads(s) for s, in db.execute("SELECT payload FROM characters ORDER BY priority")]
        cast = {}
        for a, c in db.execute("SELECT anime_id,character_id FROM anime_characters ORDER BY role,position"):
            cast.setdefault(a, []).append(c)
        return anime, roles, cast


ANIME, CHARACTERS, CAST = load_library()
MEDIA = {p.name for p in IMAGES.glob("*.jpg")}
BY_ANIME = {a["id"]: a for a in ANIME}
for a in ANIME:
    if a["id"] > 0:
        a["rating"] = RATINGS.get(str(a["id"]))
        filename = f"covers/{a['id']}.jpg"
        a["cover"] = "/api/local/" + filename if (ROOT / "public" / filename).is_file() else None
    else:
        name = f"subject-{a['id']}.jpg"
        a["cover"] = f"/api/images/{name}" if name in MEDIA else None
for c in CHARACTERS:
    filename = f"character-{c['id']}.jpg"
    if c["id"] > 0:
        local = f"characters/{c['id']}.jpg"
        c["portrait"] = "/api/local/" + local if (ROOT / "public" / local).is_file() else None
    else:
        c["portrait"] = f"/api/images/{filename}" if filename in MEDIA else None
    c["anime_title"] = BY_ANIME[c["anime_id"]]["title"]
    if c["id"] > 0 and c["id"] not in CAST.get(c["anime_id"], []):
        CAST.setdefault(c["anime_id"], []).append(c["id"])
