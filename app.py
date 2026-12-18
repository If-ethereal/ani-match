"""运行 python app.py 即可打开番遇。接口与编译后的前端共用本机端口。"""
import argparse
import re
import threading
import webbrowser

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.serving import make_server

from animatch import ANIME, BY_ANIME, CAST, CHARACTERS, IMAGES, MEDIA, ROOT, anime, characters, deepseek, vision
from data_pipeline.clean import normalized

load_dotenv(ROOT / ".env")
app = Flask(__name__, static_folder=str(ROOT / "dist"), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 9 * 1024 * 1024
app.json.ensure_ascii = False


@app.get("/")
def index():
    return app.send_static_file("index.html")


def search_key(row, fields):
    aliases = row["aliases"]
    if isinstance(aliases, list):
        aliases = " ".join(aliases)
    return " ".join(normalized(str(v)) for v in [*fields, aliases] if v)


anime_keys = {a["id"]: search_key(a, [a["title"], a["year"], a["length"], *a["tags"]]) for a in ANIME}
role_keys = {c["id"]: search_key(c, [c["name"], c["anime_title"], *c["traits"], *c["appearance"]]) for c in CHARACTERS}


def page(rows, keys, field):
    offset = max(0, request.args.get("offset", 0, type=int))
    limit = min(100, max(1, request.args.get("limit", 24, type=int)))
    query = normalized(request.args.get("q", "")[:120])
    if request.args.get("pictured") == "1":
        rows = [r for r in rows if r.get("cover") or r.get("portrait")]
    if query:
        rows = [r for r in rows if query in keys[r["id"]]]
        rows.sort(key=lambda r: (normalized(r[field]) != query, not normalized(r[field]).startswith(query)))
    return rows[offset:offset+limit], len(rows)


@app.get("/api/images/<filename>")
def media(filename):
    if filename not in MEDIA:
        return "", 404
    return send_from_directory(IMAGES, filename, max_age=86400)


@app.get("/api/local/<kind>/<int:item_id>.jpg")
def local_picture(kind, item_id):
    if kind not in {"covers", "characters"}:
        return "", 404
    return send_from_directory(ROOT / "public" / kind, f"{item_id}.jpg", max_age=86400)


@app.get("/api/anime")
def anime_library():
    rows = ANIME
    if "ids" in request.args:
        ids = [int(i) for i in request.args["ids"].split(",") if re.fullmatch(r"-?[0-9]{1,10}", i)]
        rows = [BY_ANIME[i] for i in ids if i in BY_ANIME]
    genre = request.args.get("genre")
    if genre:
        rows = [a for a in rows if genre in a["tags"]]
    items, total = page(rows, anime_keys, "title")
    return jsonify(items=items, total=total)


@app.get("/api/characters")
def character_library():
    rows = CHARACTERS
    subject = request.args.get("anime", type=int)
    if subject is not None:
        rows = [{**characters.BY_ID[c], "anime_id": subject, "anime_title": BY_ANIME[subject]["title"]}
                for c in CAST.get(subject, [])]
    items, total = page(rows, role_keys, "name")
    featured = [characters.BY_ID[i]["portrait"] for i in (164471, 184947, 206276) if i in characters.BY_ID]
    return jsonify(characters=items, total=total, cloudReady=deepseek.configured(), featured=featured)


@app.errorhandler(413)
def oversized(_error):
    return jsonify(error="请上传不超过 8 MB 的图片。"), 413


@app.post("/api/characters/match")
def character_results():
    # 自定义请求头阻止其他网页直接提交跨域表单触发付费调用。
    if request.headers.get("X-AniMatch") != "1":
        return jsonify(error="请通过番遇页面发起匹配。"), 403
    text = request.form.get("text", "").strip()
    upload = request.files.get("image")
    cloud = request.form.get("cloud") == "true"
    if not text and not upload:
        return jsonify(error="请输入角色描述或添加一张图片。"), 400
    if len(text) > 300:
        return jsonify(error="请把描述缩短至 300 字以内。"), 400
    try:
        image = None
        if upload:
            data = upload.read()
            if len(data) > 8 * 1024 * 1024:
                return oversized(None)
            image = vision.decode_image(data)
        reference = request.form.get("role_id", type=int)
        result = characters.match(text, image, cloud, reference)
        result["items"] = [{**characters.BY_ID[r["id"]], **r} for r in result["items"]]
        return jsonify(result)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except RuntimeError as error:
        return jsonify(error=str(error)), 502


@app.post("/api/recommend")
def anime_results():
    body = request.get_json()
    if not isinstance(body, dict):
        return jsonify(error="请求格式错误"), 400
    text = body.get("query", "")
    favorites = body.get("favorites", [])
    preferences = body.get("preferences", [])
    if (not isinstance(text, str) or len(text) > 300 or
            not isinstance(favorites, list) or not isinstance(preferences, list)):
        return jsonify(error="请检查番剧偏好"), 400
    ranked = anime.recommend(text, favorites, preferences)
    return jsonify([{**BY_ANIME[r["id"]], **r} for r in ranked[:120]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5180)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not (ROOT / "dist/index.html").exists():
        raise SystemExit("请先运行 npm run build 生成界面。")
    server = make_server("127.0.0.1", args.port, app, threaded=True)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"番遇已启动 {url}   按 Ctrl+C 退出", flush=True)
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    server.serve_forever()
