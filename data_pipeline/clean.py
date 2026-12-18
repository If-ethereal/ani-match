"""清理归档 Wiki 字段。只抽取明确记录的标签，缺失信息保留为空。"""
import html
import re
import unicodedata


def plain(value):
    return " ".join(html.unescape(value or "").split())


def normalized(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value)).casefold()


def field(box, key):
    m = re.search(r"^\|\s*" + key + r"[ \t]*=([^\r\n]*)", box, re.M)
    return plain(m[1]) if m else ""


def aliases(box):
    m = re.search(r"^\|别名\s*=\s*\{([^}]*)\}", box, re.M)
    if not m:
        return []
    names = (plain(v.split("|")[-1]) for v in re.findall(r"\[([^\]]*)\]", m[1]))
    return list(dict.fromkeys(n for n in names if 1 < len(n) < 80))[:10]


GENRES = set("治愈 热血 恋爱 奇幻 悬疑 搞笑 日常 科幻 校园 冒险 音乐 战斗 青春 推理 运动 催泪 剧情 动作 机甲 成长 魔法 战争 时空 旅行 美食 家庭 妖怪 温馨 喜剧 历史 竞技 异世界 百合 后宫 偶像 恐怖 犯罪 心理 友情 神话 武侠 古风 少儿 魔法少女 励志 搞笑 泡面番 萌系 玄幻".split())
CONVERT = {"机战": "机甲", "爱情": "恋爱", "治愈系": "治愈", "泪目": "催泪",
           "科幻系": "科幻", "体育": "运动", "穿越": "时空", "爆笑": "搞笑"}


def anime_record(row):
    box = row.get("infobox") or ""
    names = [row["name"], *aliases(box)]
    keywords = [*(row.get("meta_tags") or []), *[t["name"] for t in row.get("tags") or [] if isinstance(t, dict)]]
    genres = list(dict.fromkeys(CONVERT.get(t, t) for t in keywords if CONVERT.get(t, t) in GENRES))
    count = field(box, "话数")
    episodes = int(count) if re.fullmatch(r"[1-9]\d{0,3}", count) else None
    if "剧场版" in keywords and not episodes:
        episodes = 1
    date = (row.get("date") or "")[:4]
    return dict(id=-row["id"], bgm=row["id"], title=plain(row.get("name_cn") or row["name"]),
                year=int(date) if date.isdigit() else None, tags=genres[:8], episodes=episodes,
                aliases=" ".join(names), synopsis=plain(row.get("summary"))[:800],
                rating=row.get("score") or None,
                length="剧场版" if "剧场版" in keywords else f"全 {episodes} 话" if episodes else "动画")


def character_record(row, anime_id, visual_words, traits):
    box = row.get("infobox") or ""
    name = field(box, "简体中文名") or plain(row["name"])
    names = [plain(row["name"]), *aliases(box)]
    gender = {"男": "男性", "女": "女性", "男性": "男性", "女性": "女性"}.get(field(box, "性别"))
    summary = plain(row.get("summary"))[:500]
    # 限制到简介开头，减少把其他角色的描述算到本人身上的情况。
    description = summary[:220]
    description = re.sub(r"([白黑紫银粉红绿黄橙金灰蓝棕])色?的?(?:头发|髪|发色)", r"\1发", description)
    description = re.sub(r"([黑紫银粉红绿黄橙金灰蓝棕])色?的?(?:眼睛|眸子|瞳孔)", r"\1瞳", description)
    description = description.replace("长髪", "长发").replace("短髪", "短发")
    looks = [t for t in visual_words if t in description and t not in ("男性", "女性")]
    if gender:
        looks.insert(0, gender)
    return dict(id=-row["id"], bgm=row["id"], name=name, anime_id=anime_id,
                aliases=list(dict.fromkeys(n for n in names if n and n != name)),
                appearance=looks, traits=[t for t in traits if t in description and "不" + t not in description],
                summary=summary)
