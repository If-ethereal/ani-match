"""运行 python -m data_pipeline.update 拉取官方快照，并重建本地推荐库。"""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from . import ROOT, DB
from .clean import anime_record, character_record, normalized
from .database import publish
from .download import download, verify
from .download_images import fill_missing

try:
    from orjson import loads
except ImportError:
    from json import loads

DATA = ROOT / "data"


def read_table(archive, name):
    with archive.open(name + ".jsonlines") as stream:
        for line in stream:
            if line.strip():
                yield loads(line)


def seeds():
    anime = json.loads((DATA / "anime.json").read_bytes())
    mapping = json.loads((DATA / "bangumi_ids.json").read_bytes())
    for a in anime:
        a["bgm"] = mapping[str(a["id"])]
    with (DATA / "characters.csv").open(encoding="utf8", newline="") as stream:
        roles = list(csv.DictReader(stream))
    for role in roles:
        for key in ("id", "anime_id"):
            role[key] = int(role[key])
        for key in ("aliases", "appearance", "traits"):
            role[key] = role[key].split()
    return anime, roles


def build(path, limit=2000, target=DB):
    anime, roles = seeds()
    ids = {a["bgm"]: a["id"] for a in anime}
    with ZipFile(path) as archive:
        # 先过滤动画和成人标记，再按看过人数选取。各季保留不同条目 ID。
        records = [row for row in read_table(archive, "subject")
                   if row["type"] == 2 and not row.get("nsfw") and row.get("name_cn")
                   and row["id"] not in ids and (row.get("favorite") or {}).get("done", 0) > 0]
        records.sort(key=lambda r: -r["favorite"]["done"])
        anime.extend(anime_record(r) for r in records[:limit])
        ids = {a["bgm"]: a["id"] for a in anime}
        order = {a["id"]: i for i, a in enumerate(anime)}
        print(f"选入 {len(anime)} 部动画", flush=True)

        appearances = defaultdict(list)
        for link in read_table(archive, "subject-characters"):
            bgm = link["subject_id"]
            if bgm in ids and link["type"] in (1, 2):
                appearances[link["character_id"]].append((ids[bgm], link["type"], link["order"]))

        # 角色只能在同一部作品内通过全名或人工核对的映射合并，避免跨番同名误合并。
        fixed = DATA / "character_ids.json"
        verified = json.loads(fixed.read_bytes()) if fixed.exists() else {}
        by_bgm = {bgm: role for role in roles if (bgm := verified.get(str(role["id"])))}
        names = {(c["anime_id"], normalized(c["name"])): c for c in roles}
        visual = sorted({s for c in roles for s in c["appearance"]})
        traits = sorted({s for c in roles for s in c["traits"]} | set(
            "害羞 胆小 勇敢 坦率 天真 认真 责任感 正直 温和 毒舌 沉默 严肃 固执 坚定 体贴 "
            "善解人意 善于照顾人 单纯 强势 热情 正义感 可靠 冷酷 坚毅 "
            "学生会长 社长 青梅竹马 大学生 高中生 中学生 小学生 忍者 骑士 贵族 王子 公主 "
            "警察 医生 侦探 妖怪 巫女 魔女 魔王 勇者 精灵 机器人 吸血鬼 运动员".split()))
        pairs = {(c["anime_id"], c["id"]): (0, 0) for c in roles}
        added = []
        for row in read_table(archive, "character"):
            links = appearances.get(row["id"])
            if not links or row["role"] != 1:
                continue
            links.sort(key=lambda x: (x[1], order[x[0]], x[2]))
            role = character_record(row, links[0][0], visual, traits)
            old = by_bgm.get(row["id"])
            if not old:
                old = next((names[a, normalized(role["name"])] for a, _, _ in links
                            if (a, normalized(role["name"])) in names), None)
            if old and old.get("bgm", row["id"]) == row["id"]:
                old["bgm"] = row["id"]
                old["aliases"] = list(dict.fromkeys(old["aliases"] + [role["name"]] + role["aliases"]))
                role = old
            else:
                added.append((links[0][1], order[links[0][0]], links[0][2], row["id"], role))
            for a, kind, index in links:
                pairs[a, role["id"]] = (kind, index)
        roles.extend(entry[-1] for entry in sorted(added))
    if len(records) < limit or not added:
        raise ValueError("归档未包含足量动画或关联数据，保留原库")
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    publish(anime, roles, [(a,c,*v) for (a,c),v in pairs.items()], path.name, digest, target)
    print(f"写入 {len(roles)} 个角色、{len(pairs)} 条关联，原角色匹配 {sum('bgm' in r for r in roles if r['id']>0)} 个")
    return anime, roles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="离线导入已有的 ZIP")
    parser.add_argument("--manifest", type=Path, help="本地官方校验清单")
    parser.add_argument("--limit", type=int, default=2000, help="在原片库基础上导入的动画数量")
    parser.add_argument("--mirror", action="store_true", help="用 ghfast.top 加速，仍按官方 SHA-256 校验")
    parser.add_argument("--pictures", type=int, default=0, help="每类图片最多补齐的候选数")
    parser.add_argument("--snapshots", action="store_true", help="从 Bangumi-Subject 与 Bangumi-OSS 取图")
    args = parser.parse_args()
    if args.limit < 1 or args.pictures < 0:
        parser.error("请检查导入数量")
    info = json.loads(args.manifest.read_bytes()) if args.manifest else None
    path = args.archive or download(info, args.mirror)
    if args.archive and info:
        verify(path, info)
    build(path, args.limit)
    if args.pictures:
        print("新增图片", fill_missing(args.pictures, args.snapshots))


if __name__ == "__main__":
    main()
