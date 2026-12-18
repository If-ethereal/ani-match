"""角色推荐入口。提取条件 → 确定参考角色 → 综合标签与图片相似度 → 返回匹配理由。"""
from collections import Counter
import math
import re

from . import CHARACTERS, BY_ANIME, deepseek, vision
from data_pipeline.clean import normalized

BY_ID = {c["id"]: c for c in CHARACTERS}
FREQUENCY = Counter(t for c in CHARACTERS for t in c["appearance"] + c["traits"])
VOCABULARY = set(FREQUENCY)
ALIASES = {
    "高冷": "清冷 冷酷 冰山 冷淡 冷漠", "寡言": "话少 沉默 少言 不爱说话 沉默寡言 三无",
    "外冷内热": "面冷心热 嘴硬心软 表面冷 内心温柔 内心很温柔 刀子嘴豆腐心",
    "温柔": "温和 暖男 体贴 温暖 温柔 治愈系", "社恐": "害羞 怕生 社交恐惧 不善交际",
    "内向": "害羞 社恐 腼腆 安静", "最强": "战力天花板 无敌 强大 战斗力强 超强",
    "冷静": "沉着 理性 淡定 沉稳", "高智商": "聪明 头脑好 智商高 智谋 智斗 智慧 睿智",
    "可爱": "萌 软萌 萝莉", "开朗": "阳光 外向 社牛", "元气": "活力 活泼 朝气",
    "幽默": "搞笑 逗比 风趣", "傲娇": "嘴硬", "天才": "天赋异禀",
    "守护": "保护 护短 可靠", "音乐": "乐队 弹琴 摇滚", "吉他手": "吉他",
    "魔法师": "法师 魔法使 魔女 魔法", "剑士": "剑客 用剑 武士 剑术",
    "女性": "少女 女孩 女生 女主 女角色 御姐 妹子 女孩子 女生 美女",
    "男性": "少年 男孩 男生 男主 男角色 帅哥 帅气的男",
    "双马尾": "双辫", "长发": "长头发 长直 黑长直 长卷发",
    "短发": "短头发 短碎发", "黑发": "黑长直", "眼镜": "戴眼镜 眼镜娘",
    "眼罩": "遮眼 蒙眼", "长生": "长寿 不老 精灵", "尖耳": "精灵",
    "白发": "银白 银发", "银发": "银白 白发",
}
for color in "黑白银金粉紫蓝红棕绿橙灰黄":
    hair = "金发" if color == "黄" else color + "发"
    ALIASES[hair] = ALIASES.get(hair, "") + f" {color}色头发 {color}头发 {color}色发 {color}毛 {color}色长发 {color}色短发 {color}长发 {color}短发"
    ALIASES[color + "瞳"] = f"{color}眼 {color}色眼睛 {color}眸 {color}色瞳孔 {color}色的眼睛"
NAMES = {}
for c in CHARACTERS:
    NAMES.setdefault(normalized(c["name"]), c["id"])
for c in CHARACTERS:
    for alias in c["aliases"]:
        if normalized(alias):
            NAMES.setdefault(normalized(alias), c["id"])
    # 外文译名常以间隔号区分名和姓，例如「鲁路修·兰佩路基」。
    first = c["name"].split("·", 1)[0]
    if len(first) >= 3 and first not in VOCABULARY:
        NAMES.setdefault(normalized(first), c["id"])
for c in CHARACTERS:
    if c["id"] > 0:
        for alias in [c["name"], *c["aliases"]]:
            NAMES[normalized(alias)] = c["id"]
FEATURES = {c["id"]: set(c["appearance"] + c["traits"]) for c in CHARACTERS}


def find_name(text):
    key = normalized(text)
    if not key:
        return None
    if key in NAMES and key not in VOCABULARY and key not in {"少年","少女","男生","女生"}:
        return NAMES[key]
    for part in re.split(r"[，,。！\s]", text):
        stripped = re.sub(r"^(?:想找|找个|我喜欢|类似|像|和|跟)+|(?:一样|相似|类似|那样).*$", "", part)
        key = normalized(stripped)
        if key and key in NAMES and key not in VOCABULARY and key not in {"少年","少女","男生","女生"}:
            return NAMES[key]
    return None


def tags_from(text):
    text = text.replace("色的", "色")
    return {tag for tag in VOCABULARY
            if tag in text or any(word in text for word in ALIASES.get(tag, "").split())}


def parse(text):
    forbidden = set()

    def exclude(match):
        forbidden.update(tags_from(match[1]))
        return " "

    positive = re.sub(r"(?:不要|不喜欢|排除|别推荐|不想要)([^，,。！\s但的]+)", exclude, text)
    return find_name(positive), tags_from(positive), forbidden


def match(text="", image=None, cloud=False, role_id=None):
    reference_id, wanted, forbidden = parse(text)
    if role_id in BY_ID:
        reference_id = role_id
    if reference_id and normalized(text) in NAMES:
        wanted.clear()
    visual = {}
    if image is not None:
        visual, identical = vision.compare(image)
        if not visual and not text and not cloud:
            raise ValueError("本机暂无可比对的角色头像。请补充文字描述，或导入有使用许可的头像后重试。")
        reference_id = reference_id or identical

    if cloud:
        name, extras, excluded = deepseek.extract(text, image, VOCABULARY)
        reference_id = reference_id or find_name(name)
        wanted.update(extras)
        forbidden.update(excluded)

    reference = BY_ID.get(reference_id)
    # 直接指定的条件优先于从参考角色继承的条件。
    wanted -= forbidden
    inherited = set()
    if reference:
        inherited.update(reference["appearance"] + reference["traits"])
    weights = {}
    for tag in sorted((inherited | wanted) - forbidden):
        rarity = math.log1p(len(CHARACTERS) / FREQUENCY[tag])
        # 用角色名找同类时，性格、能力与职业通常比常见发型更有辨识度。
        weight = 1.55 if reference and tag in reference["traits"] else 1
        if tag in wanted:
            weight = 3
        weights[tag] = weight * (1 + 0.35 * rarity)

    gender = wanted.intersection({"男性", "女性"})
    if not gender and reference:
        gender = FEATURES[reference_id].intersection({"男性", "女性"}) - forbidden
    use_topics = reference and not (weights.keys() - {"男性", "女性"})
    topics = set(BY_ANIME[reference["anime_id"]]["tags"]) if use_topics else set()
    denominator = sum(weights.values()) or 1
    results = []
    for role in CHARACTERS:
        features = FEATURES[role["id"]]
        if visual and not weights and role["id"] not in visual:
            continue
        if role["id"] == reference_id or features & forbidden:
            continue
        if len(gender) == 1 and not features & gender:
            continue
        hits = features.intersection(weights)
        if weights.keys() - {"男性", "女性"} and not hits - {"男性", "女性"}:
            continue
        if not hits and not visual and not forbidden and not use_topics:
            continue
        # 只有图片时按图像检索。图文混合时保留图像信号，优先满足用户给出的特征。
        score = sum(weights[t] for t in sorted(hits)) / denominator
        related = []
        if use_topics:
            related = sorted(topics.intersection(BY_ANIME[role["anime_id"]]["tags"]))
            if not related and role["anime_id"] != reference["anime_id"]:
                continue
            score += len(related) / max(1, len(topics))
        if visual:
            score += visual.get(role["id"], 0) * (0.45 if weights else 1)
        reasons = sorted(hits, key=lambda t: (-weights[t], t))
        if use_topics:
            reasons = ["同作" if role["anime_id"] == reference["anime_id"] else "同题材", *related[:2]]
        results.append({"id": role["id"], "score": score, "hits": reasons})
    results.sort(key=lambda item: (-item["score"], not BY_ID[item["id"]]["portrait"]))
    return {
        "items": results[:12], "reference": reference["name"] if reference else None,
        "tags": sorted(wanted), "exclude": sorted(forbidden),
        "image": bool(visual), "cloud": cloud, "topics": bool(use_topics),
    }
