"""增量数据回归测试。可在没有外网和正式归档的环境中运行。"""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest
from zipfile import ZipFile

from app import app
from animatch import ANIME, CHARACTERS, CAST, DATABASE, vision
from animatch.characters import find_name
from data_pipeline.download import verify
from data_pipeline.update import build


class PipelineTests(unittest.TestCase):
    def test_local_archive_import(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example.zip"
            db = Path(folder) / "test.db"
            base = dict(type=2, name="example", name_cn="测试", favorite={"done": 5})
            with ZipFile(path, "w") as archive:
                def table(name, rows):
                    archive.writestr(name+".jsonlines", "\n".join(json.dumps(row) for row in rows))
                table("subject", [dict(base, id=1), dict(base, id=2, name_cn="第二季"),
                                  dict(base, id=3, nsfw=True), dict(base, id=4, type=1)])
                table("character", [dict(id=1, role=1, name="テスト", infobox="|简体中文名= 小明\n|性别= 男",
                                         summary="热血、温柔的少年。")])
                table("subject-characters", [dict(subject_id=i, character_id=1, type=1, order=1)
                                             for i in [1, 2, 3, 4]])
            info = dict(size=path.stat().st_size, digest="sha256:" + sha256(path.read_bytes()).hexdigest())
            verify(path, info)
            with self.assertRaises(ValueError):
                verify(path, {**info, "digest": "invalid"})
            for _ in range(2):
                build(path, 2, db)
            with self.assertRaises(ValueError):
                build(path, 3, db)
            with closing(sqlite3.connect(db)) as con:
                self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(con.execute("SELECT id FROM anime WHERE id<0 ORDER BY id").fetchall(),
                                 [(-2,), (-1,)])
                self.assertEqual(con.execute("SELECT name FROM characters WHERE id=-1").fetchone()[0], "小明")
                self.assertEqual(con.execute("SELECT count(*) FROM anime_characters WHERE character_id=-1").fetchone()[0], 2)

    def test_api_limits(self):
        client = app.test_client()
        first = client.get("/api/anime?limit=4").get_json()
        second = client.get("/api/anime?limit=4&offset=4").get_json()
        self.assertEqual(first["total"], len(ANIME))
        self.assertFalse({a["id"] for a in first["items"]} & {a["id"] for a in second["items"]})
        self.assertEqual(client.get("/api/characters").get_json()["total"], len(CHARACTERS))
        self.assertEqual(client.get("/api/anime?ids=52991,notAnID").get_json()["total"], 1)
        self.assertIsNone(find_name(""))
        self.assertIsNone(find_name("？"))
        pictured = {c["id"] for c in CHARACTERS if c["portrait"]}
        self.assertEqual(set(vision.portrait_index()), pictured)
        self.assertEqual(client.get("/api/characters?pictured=1").get_json()["total"], len(pictured))
        self.assertEqual(client.get("/api/local/other/123.jpg").status_code, 404)
        self.assertEqual(client.get("/api/anime?pictured=1").get_json()["total"],
                         sum(bool(a["cover"]) for a in ANIME))

    @unittest.skipUnless((DATABASE / "animatch.db").exists(), "尚未导入归档")
    def test_expanded_library(self):
        client = app.test_client()
        self.assertTrue(any(a["id"] < 0 for a in ANIME))
        self.assertTrue(any(c["id"] < 0 for c in CHARACTERS))
        if -9717 in CAST:
            rows = client.get("/api/characters?anime=-9717").get_json()["characters"]
            self.assertTrue(all(r["anime_id"] == -9717 for r in rows))
            self.assertIn("鹿目圆", {r["name"] for r in rows})
        for c in CHARACTERS:
            if c["portrait"] and c["id"] < 0:
                with client.get(c["portrait"]) as response:
                    self.assertEqual(response.status_code, 200)
                break
