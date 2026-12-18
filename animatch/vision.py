"""本地图像检索。Pillow 负责解码，NumPy 负责把图片转成可比较的向量。"""
from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from . import CHARACTERS, ROOT, IMAGES


def decode_image(data):
    """只接收静态位图的第一帧。缩小图片并移除 EXIF 等元数据。"""
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as source:
            if max(source.size) > 8192 or source.width * source.height > 20_000_000:
                raise ValueError("图片尺寸过大，请缩小后重试。")
            source.thumbnail((1280, 1280))
            rgba = ImageOps.exif_transpose(source).convert("RGBA")
            image = Image.new("RGB", rgba.size, "white")
            image.paste(rgba, mask=rgba.getchannel("A"))
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError, SyntaxError) as error:
        raise ValueError("无法读取图片，请选择有效的 JPG、PNG 或 WebP 文件。") from error
    if min(image.size) < 32 or np.asarray(image.resize((32, 32))).std(axis=(0, 1)).max() < 3:
        raise ValueError("图片太小或缺少细节，请选择一张清晰的角色图。")
    return image


def descriptor(image):
    # 上半部和中间区域分开统计，降低背景、服装和边框颜色的影响。
    rgb = image.resize((64, 64), Image.Resampling.BILINEAR)
    hsv = np.asarray(rgb.convert("HSV"), dtype=np.int32)
    h, s, v = hsv.transpose(2, 0, 1)
    # 低饱和度区域用明度区分黑、灰、白。彩色区域用色相和明度共同分箱。
    bins = np.where((s < 42) | (v < 36), v // 43, 6 + ((h + 8) % 256 // 16) * 4 + v // 64)
    regions = [bins[:30, 10:54], bins[16:54, 12:52], bins]
    histograms = [np.sqrt(np.bincount(r.ravel(), minlength=70) / r.size) for r in regions]
    # 低分辨率亮度分布和边缘方向补充轮廓信息。
    gray = np.asarray(rgb.convert("L"), dtype=float)
    dy, dx = np.gradient(gray)
    angles = (np.arctan2(dy, dx) % np.pi * 8 / np.pi).astype(int) % 8
    magnitude = np.hypot(dx, dy)
    blocks = []
    for y in range(0, 64, 16):
        for x in range(0, 64, 16):
            area = np.s_[y:y + 16, x:x + 16]
            blocks.extend(np.bincount(angles[area].ravel(), weights=magnitude[area].ravel(), minlength=8))
    edges = np.array(blocks)
    edges /= np.linalg.norm(edges) or 1
    thumb = np.asarray(rgb.resize((12, 12)), dtype=float) / 255
    return np.array(histograms), edges, thumb


@lru_cache(maxsize=1)
def portrait_index():
    """缓存的只有角色库数据，用户上传的图片不进入缓存。"""
    index = {}
    for role in CHARACTERS:
        if not role["portrait"]:
            continue
        path = (ROOT / "public" / "characters" / f"{role['id']}.jpg" if role["id"] > 0
                else IMAGES / f"character-{role['id']}.jpg")
        try:
            with Image.open(path) as image:
                index[role["id"]] = descriptor(image.convert("RGB"))
        except OSError:
            continue
    return index


def compare(image):
    colors, edges, thumb = descriptor(image)
    scores, exact = {}, None
    for role_id, (ref_colors, ref_edges, ref_thumb) in portrait_index().items():
        color = np.sum(colors * ref_colors, axis=1) @ [0.45, 0.35, 0.20]
        shape = edges @ ref_edges
        error = np.mean(np.abs(thumb - ref_thumb))
        scores[role_id] = float(0.65 * color + 0.20 * shape + 0.15 * (1 - error))
        if error < 0.025 and color > 0.93:
            exact = role_id
    return scores, exact
