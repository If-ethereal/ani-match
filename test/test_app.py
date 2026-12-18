import io
import json
import os
import unittest
from unittest.mock import patch

import httpx
from PIL import Image

from app import app
from animatch import ANIME, CHARACTERS, ROOT, IMAGES, deepseek, vision
from animatch.anime import recommend
from animatch.characters import BY_ID, match

ANIMES = {a["id"]: a for a in ANIME}


class AnimeTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(ANIMES), len(ANIME))
        for a in ANIME:
            if a["id"] < 0:
                self.assertEqual(a["bgm"], -a["id"])
                self.assertTrue(a["title"])
                if a["cover"]:
                    with Image.open(IMAGES / a["cover"].split("/")[-1]) as image:
                        image.verify()
                continue
            if a["rating"] is not None:
                self.assertGreater(float(a["rating"]), 0)
            path = ROOT / "public/covers" / f"{a['id']}.jpg"
            self.assertEqual(bool(a["cover"]), path.is_file())
            if a["cover"]:
                with app.test_client().get(a["cover"]) as response:
                    self.assertEqual(response.status_code, 200)
                    with Image.open(io.BytesIO(response.data)) as image:
                        image.verify()

    def test_mood_and_exclusion(self):
        for query, tag in [("最近有点累了，想放松", "治愈"), ("悬疑烧脑", "烧脑")]:
            self.assertIn(tag, ANIMES[recommend(query)[0]["id"]]["tags"])
        results = recommend("甜甜的校园恋爱，不要催泪")
        self.assertIn("恋爱", ANIMES[results[0]["id"]]["tags"])
        self.assertFalse(any("催泪" in ANIMES[a["id"]]["tags"] for a in results))
        self.assertEqual(recommend("不想看战斗，来点音乐")[0]["id"], 47917)
        self.assertFalse(recommend("找不到这种题材"))

    def test_year_and_format(self):
        self.assertEqual(recommend("2016年恋爱电影")[0]["id"], 32281)
        self.assertFalse(recommend("1995年的校园电影"))
        for query in ["不想看太长的番", "13集以内的日常"]:
            self.assertTrue(recommend(query))
            self.assertTrue(all(ANIMES[a["id"]]["episodes"] <= 13 for a in recommend(query)))
        self.assertTrue(all(ANIMES[a["id"]]["length"] != "剧场版" for a in recommend("不要电影")))

    def test_similar_anime(self):
        for a in ANIME:
            if a["id"] < 0 and a["bgm"] not in (1424, 9717, 10639):
                continue
            results = recommend(f"想看类似《{a['title']}》的番")
            self.assertNotIn(a["id"], [r["id"] for r in results])
            self.assertTrue(set(a["tags"]) & set(ANIMES[results[0]["id"]]["tags"]))

    def test_profile(self):
        self.assertEqual(recommend()[0]["id"], 52991)
        self.assertEqual(recommend(preferences=["运动"])[0]["id"], 20583)
        first = recommend(favorites=[9253])[0]
        self.assertNotEqual(first["id"], 9253)
        self.assertIn("烧脑", ANIMES[first["id"]]["tags"])


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.api = app.test_client()
        self.path = "/api/characters/match"
        # 在内存中生成简单的几何测试图，不依赖任何下载的角色图片。
        image = Image.new("RGB", (224, 256), "#c9dcfe")
        image.paste("#4828bb", (20, 35, 156, 170))
        image.paste("#ffbf75", (100, 60, 200, 138))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        self.photo = buffer.getvalue()

    def send(self, **data):
        return self.api.post(self.path, headers={"X-AniMatch": "1"}, data=data)

    def test_every_reference(self):
        self.assertEqual(len(CHARACTERS), len(BY_ID))
        for c in CHARACTERS:
            self.assertIn(c["anime_id"], ANIMES)
            if c["id"] < 0:
                self.assertEqual(c["bgm"], -c["id"])
                continue
            result = match(c["name"])
            self.assertEqual(c["name"], result["reference"])
            self.assertTrue(result["items"])
            self.assertNotIn(c["id"], [row["id"] for row in result["items"]])

    def test_descriptions(self):
        for text, name in [("白发蓝眼的最强老师", "五条悟"), ("粉色头发的社恐吉他手", "后藤一里"),
                           ("三无少女", "绫波丽"), ("银发精灵魔法师", "芙莉莲")]:
            self.assertEqual(BY_ID[match(text)["items"][0]["id"]]["name"], name)
        self.assertEqual(match("波奇酱")["reference"], "后藤一里")
        self.assertEqual(match("L")["items"][0]["id"], 80)
        self.assertIn("剑士", match("不要黑发的剑士")["tags"])
        self.assertFalse(match("未知词汇")["items"])
        for r in match("温柔的少女，不要黑发")["items"]:
            self.assertNotIn("黑发", BY_ID[r["id"]]["appearance"])
            self.assertIn("女性", BY_ID[r["id"]]["appearance"])

    def test_images_and_optional_text(self):
        image = vision.decode_image(self.photo)
        index = {184947: vision.descriptor(image), 188176: vision.descriptor(image.rotate(180))}
        with patch("animatch.deepseek.httpx.post") as call, patch.object(vision, "portrait_index", return_value=index):
            data = self.send(image=(io.BytesIO(self.photo), "unrelated.jpg")).get_json()
            self.assertEqual(data["reference"], "芙莉莲")
            self.assertFalse(data["cloud"])
            self.assertNotIn(184947, [item["id"] for item in data["items"]])
            sample = vision.decode_image(self.photo).crop((0, 0, 200, 210))
            self.assertTrue(match(image=sample)["items"])
            purple = match("紫发", sample)["items"]
            self.assertTrue(purple)
            self.assertTrue(all("紫发" in BY_ID[r["id"]]["appearance"] for r in purple))
            self.assertEqual(match("紫发魔法师", sample)["items"][0]["id"], 188176)
            call.assert_not_called()

    def test_empty_portrait_library(self):
        with patch.object(vision, "portrait_index", return_value={}):
            result = self.send(image=(io.BytesIO(self.photo), "image.png"))
            self.assertEqual(result.status_code, 400)
            self.assertIn("头像", result.get_json()["error"])
            mixed = self.send(text="紫发魔法师", image=(io.BytesIO(self.photo), "image.png"))
            self.assertFalse(mixed.get_json()["image"])
            self.assertEqual(mixed.get_json()["items"][0]["id"], 188176)

    def test_invalid_input(self):
        self.assertEqual(self.send().status_code, 400)
        self.assertEqual(self.send(image=(io.BytesIO(b"invalid"), "no.jpg")).status_code, 400)
        self.assertEqual(self.api.post(self.path, data={"text": "L"}).status_code, 403)
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
            self.assertEqual(self.send(text="白发", cloud="true").status_code, 400)

    @patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key-never-sent"})
    @patch("animatch.deepseek.httpx.post")
    def test_cloud_contract(self, post):
        output = json.dumps({"tags": ["银发", "虚构属性"], "name": "芙莉莲", "exclude": ["黑发"]})
        post.return_value = httpx.Response(200, request=httpx.Request("POST", deepseek.URL),
            json={"choices": [{"message": {"content": output}}]})
        data = self.send(text="想找相似的角色", cloud="true", image=(io.BytesIO(self.photo), "a.png")).get_json()
        self.assertEqual(data["tags"], ["银发"])
        self.assertTrue(data["cloud"])
        self.assertEqual(data["exclude"], ["黑发"])
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "deepseek-flash")
        self.assertTrue(payload["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.send(text="五条悟")
        post.assert_called_once()
        post.side_effect = httpx.ReadTimeout("test")
        self.assertEqual(self.send(text="短发", cloud="true").status_code, 502)
