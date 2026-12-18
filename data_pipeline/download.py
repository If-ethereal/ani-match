"""从官方清单选择版本，支持断点续传、分片下载与 SHA-256 校验。"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
import re
import shutil
import subprocess
import time

from . import CACHE

MANIFEST = "https://raw.githubusercontent.com/bangumi/Archive/master/aux/latest.json"


def curl(url, output, *options):
    subprocess.run(["curl", "-fsSL", "--connect-timeout", "15", "--max-time", "240",
                    "--proto", "=https", "--proto-redir", "=https", *options,
                    "-o", str(output), url], check=True)


def verify(path, info):
    if path.stat().st_size != info["size"]:
        raise ValueError("归档长度不正确")
    with path.open("rb") as stream:
        if "sha256:" + file_digest(stream, "sha256").hexdigest() != info["digest"]:
            raise ValueError("归档 SHA-256 与官方清单不符")


def download(info=None, mirror=False, workers=3):
    CACHE.mkdir(parents=True, exist_ok=True)
    if not info:
        manifest = CACHE / "latest.json"
        curl(MANIFEST, manifest, "--retry", "2")
        info = json.loads(manifest.read_bytes())
    url = info["browser_download_url"]
    if not re.fullmatch(r"https://github.com/bangumi/Archive/releases/download/archive/dump-[\d.Z-]+\.zip", url):
        raise ValueError("官方归档地址格式已变更，请检查清单")
    target = CACHE / url.split("/")[-1]
    if target.exists():
        verify(target, info)
        return target
    if mirror:
        url = "https://ghfast.top/" + url
    folder = CACHE / (target.stem + ".parts")
    folder.mkdir(exist_ok=True)
    size = info["size"]
    step = 4 * 1024**2
    offsets = list(range(0, size, step))

    def fetch(start):
        end = min(start + step, size) - 1
        chunk = folder / str(start)
        for attempt in range(6):
            pos = start + (chunk.stat().st_size if chunk.exists() else 0)
            if pos == end + 1:
                return
            if pos > end:
                raise ValueError(f"分片长度异常 {chunk}")
            tmp = chunk.with_suffix(".tmp")
            try:
                curl(url, tmp, "--range", f"{pos}-{end}", "--max-filesize", str(end-pos+1),
                     "--speed-limit", "8000", "--speed-time", "30")
            except subprocess.CalledProcessError as error:
                if error.returncode == 28 and tmp.exists() and 0 < tmp.stat().st_size < end-pos+1:
                    with chunk.open("ab") as out, tmp.open("rb") as src:
                        shutil.copyfileobj(src, out)
                    tmp.unlink()
                time.sleep(min(60, 10 * (attempt + 1)))
                continue
            if tmp.stat().st_size == end - pos + 1:
                with chunk.open("ab") as out, tmp.open("rb") as src:
                    shutil.copyfileobj(src, out)
                tmp.unlink()
                return
        raise OSError(f"分段下载未完成，请重新运行以续传 {start}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for n, _ in enumerate(pool.map(fetch, offsets), 1):
            if n % 10 == 0:
                print(f"已完成 {n}/{len(offsets)} 个分片", flush=True)
    tmp = target.with_suffix(".partial")
    with tmp.open("wb") as out:
        for offset in offsets:
            with (folder / str(offset)).open("rb") as src:
                shutil.copyfileobj(src, out)
    verify(tmp, info)
    tmp.replace(target)
    for offset in offsets:
        (folder / str(offset)).unlink()
    return target
