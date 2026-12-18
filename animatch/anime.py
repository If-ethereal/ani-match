"""番剧推荐。先识别观影要求，再结合收藏和偏好给候选番剧打分。"""
import json
import math
import re
from collections import Counter

from . import ANIME, DATA


def bigrams(text):
    """用滑动窗口将「治愈日常」拆为「治愈」「愈日」「日常」。"""
    return {text[i:i + 2] for i in range(len(text) - 1)}


phrases = json.loads((DATA / "phrases.json").read_text(encoding="utf8"))
frequency = Counter(tag for a in ANIME for tag in a["tags"])
documents = {
    tag: set().union(*(bigrams(word) for word in phrases.get(tag, tag).split()))
    for tag in frequency
}
counts = Counter(word for doc in documents.values() for word in doc)
idf = {word: math.log1p(len(documents) / count) for word, count in counts.items()}


def norm(words):
    return math.sqrt(sum(idf.get(word, 0) ** 2 for word in words))


def interests(text):
    """直接说出的题材权重最高，近似表达用二值 TF-IDF 余弦相似度匹配。"""
    words = bigrams(text)
    weights = {}
    for tag, doc in documents.items():
        shared = words & doc
        if tag in text:
            weights[tag] = 2
        elif shared:
            cosine = norm(shared) ** 2 / (norm(words) * norm(doc))
            weights[tag] = min(1.8, 0.65 + 2 * cosine)
    for pattern, tag in [("虐|刀", "催泪"), ("甜", "恋爱"), ("燃", "热血")]:
        if re.search(pattern, text):
            weights.setdefault(tag, 1.8)
    return weights


def recommend(query="", favorites=(), preferences=()):
    excluded = set()

    def exclude(match):
        excluded.update(interests(match[1]))
        return " "

    text = query.lower().replace("不费脑", "轻松")
    text = re.sub(r"(不想看|不要|别|不喜欢)太?长", "短篇", text)
    text = re.sub(r"(不想看|不要|不喜欢|不看)(电影|剧场版)", "剧集", text)
    text = re.sub(r"(?:不想看|不喜欢|不要|排除|拒绝|不看|别来|不太想看|不(?=虐|刀|催泪))([^，。！、,!\s但想要]+)", exclude, text)
    references = [a for a in ANIME if len(a["title"]) > 1 and a["title"].lower() in text]
    if references:
        references = [max(references, key=lambda a: len(a["title"]))]
    for a in references:
        text = text.replace(a["title"].lower(), "")
    if text and not references:
        references = [a for a in ANIME if a["id"] > 0 and any(len(s) > 1 and s.lower() in text for s in a["aliases"].split())]
    similar = {tag for a in references for tag in a["tags"]}
    weights = interests(text)

    movie = re.search("电影|剧场版", text)
    series = re.search("剧集|电视剧|tv版", text)
    short = re.search("短篇|短番|一口气", text)
    limit = re.search(r"(\d+)\s*[话集]以[内下]", text)
    year = re.search(r"((?:19|20)\d{2})年", text)
    if query and not any((weights, similar, excluded, movie, series, short, limit, year,
                          re.search("随便|推荐|随机", query))):
        return []

    # 收藏中的稀有标签更能区分口味，例如「烧脑」比「剧情」更具体。
    tastes = Counter()
    for anime in ANIME:
        if anime["id"] in favorites:
            for tag in anime["tags"]:
                tastes[tag] += math.log1p(len(ANIME) / frequency[tag])
    total = sum(tastes.values()) or 1
    results = []
    for anime in ANIME:
        tags, episodes = anime["tags"], anime["episodes"]
        if anime in references or excluded.intersection(tags):
            continue
        is_movie = anime["length"] == "剧场版"
        if (movie and not is_movie) or (series and is_movie):
            continue
        if (short and (not episodes or episodes > 13)) or (limit and (not episodes or episodes > int(limit[1]))):
            continue
        if year and anime["year"] != int(year[1]):
            continue

        hits = [tag for tag in tags if tag in weights]
        common = [tag for tag in tags if tag in similar]
        preferred = [tag for tag in tags if tag in preferences]
        history = sorted((tag for tag in tags if tag in tastes), key=tastes.get, reverse=True)
        direct = sum(weights[tag] for tag in hits) + len(common)
        if (weights or similar) and not direct:
            continue
        score = 10 * direct + 1.3 * len(preferred) + sum(tastes[t] for t in history) / total
        score -= int(anime["id"] in favorites)
        if hits:
            reason = "符合你想看的" + "、".join(hits) + "风格"
        elif common:
            reason = "和你提到的作品一样，包含" + "、".join(common) + "元素"
        elif preferred:
            reason = "符合你的" + "、".join(preferred) + "偏好"
        elif history:
            reason = "和你的收藏一样，包含" + "、".join(history[:2]) + "元素"
        elif tags:
            reason = "与".join(tags[:2]) + "题材精选"
        else:
            reason = "动画精选"
        results.append({"id": anime["id"], "score": score, "reason": reason})
    return sorted(results, key=lambda item: -item["score"])
