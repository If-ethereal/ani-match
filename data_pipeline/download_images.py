"""按需缓存已核对编号的 Bangumi 海报和头像。缺图时不影响文字检索。"""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import re
import sqlite3
import time
from contextlib import closing

import httpx
from PIL import Image

from . import DATABASE, CACHE, DB

IMAGES = DATABASE / "images"
CDN = "https://cdn.jsdelivr.net/gh/czy0729/"


def cache_snapshots(subjects):
    folder = CACHE / "snapshots"
    folder.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=12, follow_redirects=True) as client:
        def fetch(subject):
            path = folder / f"{subject}.json"
            if path.exists():
                return
            try:
                time.sleep(0.5)
                result = client.get(f"{CDN}Bangumi-Subject@master/data/{subject//100}/{subject}.json")
                if result.status_code == 200 and result.json().get("id") == subject:
                    path.write_bytes(result.content)
            except (httpx.HTTPError, ValueError):
                pass
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(fetch, subjects))


def snapshot_url(kind, image):
    """按 Bangumi-OSS 的地址编码规则计算文件位置，不运行第三方脚本。"""
    match = re.search(r"/pic/(cover|crt)/[a-z]/([a-f0-9]{2}/[a-f0-9]{2}/[\w.-]+)", image)
    if not match:
        return None
    quality = "c" if kind == "subject" else "g"
    url = f"https://lain.bgm.tv/pic/{match[1]}/{quality}/{match[2]}"
    value = 5381
    for ch in reversed(url):
        value = (value * 33 + ord(ch)) & 0x7fffffff
    key = ""
    while value:
        key += "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"[value % 64]
        value >>= 6
    return f"{CDN}Bangumi-OSS@master/data/{kind}/{quality}/{key[0].lower()}/{key}.jpg"


def save_picture(client, url, path):
    response = client.get(url)
    if 'no_icon' in str(response.url) or response.status_code != 200:
        return False
    with Image.open(BytesIO(response.content), formats=("JPEG", "WEBP", "PNG")) as im:
        if min(im.size) < 32 or max(im.size) > 4096:
            return False
        im.thumbnail((450, 650))
        im.convert("RGB").save(path, "JPEG", quality=90)
    return True


def collect(ids, snapshots=False):
    """ids 是 (类型, Bangumi 原始 ID, 本地 ID, 所属番剧的 Bangumi ID) 列表。"""
    IMAGES.mkdir(parents=True, exist_ok=True)
    saved = 0
    with httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent": "AniMatch/0.2 (local viewer)"}) as client:
        def fetch(item):
            kind, bgm, local, subject = item
            path = IMAGES / f"{kind}-{local}.jpg"
            if path.exists():
                return False
            try:
                if snapshots:
                    meta = CACHE / "snapshots" / f"{subject}.json"
                    if not meta.exists():
                        return False
                    row = json.loads(meta.read_bytes())
                    if row.get("id") != subject:
                        return False
                    if kind == "character":
                        row = next((c for c in row["crt"] if c["id"] == bgm), {})
                    url = snapshot_url(kind, row.get("image") or "")
                else:
                    url = f"https://api.bgm.tv/v0/{kind}s/{bgm}/image?type=medium"
                if url:
                    time.sleep(0.5)
                    saved = save_picture(client, url, path)
                    if snapshots and not saved and kind == "subject":
                        return save_picture(client, url.replace("/subject/c/", "/subject/l/"), path)
                    return saved
            except (httpx.HTTPError, OSError, ValueError, KeyError):
                return False
            return False
        with ThreadPoolExecutor(max_workers=3) as workers:
            saved = sum(workers.map(fetch, ids))
    return saved


def fill_missing(limit, snapshots=False):
    """按库中热度顺序选未缓存图片。每类最多 limit 张，不重建数据库。"""
    jobs = []
    with closing(sqlite3.connect(DB)) as db:
        for kind, sql in [
            ("subject", "SELECT bgm,id,bgm FROM anime WHERE id<0 ORDER BY priority"),
            ("character", """SELECT c.bgm,c.id,a.bgm FROM characters c JOIN anime a
                ON a.id=json_extract(c.payload,'$.anime_id') WHERE c.id<0 ORDER BY c.priority""")
        ]:
            missing = [(kind, bgm, local, subject) for bgm, local, subject in db.execute(sql)
                       if not (IMAGES / f"{kind}-{local}.jpg").is_file()]
            jobs.extend(missing[:limit])
    if snapshots:
        cache_snapshots(set(job[-1] for job in jobs))
    return collect(jobs, snapshots)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=50, help="每类缺图候选数")
    parser.add_argument("--snapshots", action="store_true")
    args = parser.parse_args()
    if not DB.exists() or args.limit < 1:
        parser.error("请先导入归档并指定正整数数量")
    print("新增图片", fill_missing(args.limit, args.snapshots))
