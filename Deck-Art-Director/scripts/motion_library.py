"""Search or explicitly collect one verified motion style. The directories are the index."""

from __future__ import annotations

import argparse
import itertools
import json
import re
import shutil
import tempfile
from html.parser import HTMLParser
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "motion-library"


class Recipes(HTMLParser):
    """Keep declared controls. Do not import the reference's text, JS or individual assets."""

    def __init__(self):
        super().__init__()
        self.in_stage = False
        self.current = None
        self.default = "shutter"
        self.pages = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "deck-stage":
            self.in_stage = True
            self.default = data.get("data-transition", "shutter")
        if not self.in_stage:
            return
        if tag == "section" and "slide" in (data.get("class") or "").split():
            self.current = {"transition": data.get("data-transition", self.default), "effects": []}
            self.pages.append(self.current)
        if self.current is None:
            return
        controls = {
            k: v for k, v in attrs if k in ("data-step", "data-morph", "data-fx") or k.startswith("data-fx-")
        }
        if controls:
            self.current["effects"].append({"element": tag, **controls})

    def handle_endtag(self, tag):
        if tag == "deck-stage":
            self.in_stage = False
            self.current = None


def valid_id(value):
    if (
        not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value)
        or len(value) > 64
        or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", value)
    ):
        raise ValueError("ID 请用小写英文、数字和中间短横线")
    return value


def collect(a):
    dest = LIB / valid_id(a.id)
    if dest.exists():
        raise ValueError("该风格已经存在，请换一个 ID，不会覆盖已有案例")
    report = json.loads(a.review.read_text(encoding="utf-8-sig"))
    if not report.get("ok") or not (report.get("motion") or {}).get("ok"):
        raise ValueError("请先通过整稿与动效验收")
    selected = next(
        (
            s
            for s in report.get("samples", [])
            if s["kind"] == "segment" and f"{s['page']}:{s['step']}" == a.segment
        ),
        None,
    )
    if not selected:
        raise ValueError("验收报告未采集此段，请先用 --segment 验收")
    folder = a.review.resolve().parent
    deck = Path(report["deckDir"])
    html = deck / "index.html"
    if html.stat().st_mtime_ns > a.review.stat().st_mtime_ns:
        raise ValueError("网页在验收后被修改，请重新验收")
    parser = Recipes()
    parser.feed(html.read_text(encoding="utf-8-sig"))
    if len(parser.pages) != report["slideCount"]:
        raise ValueError("工程和报告页数不符")
    brief = a.brief.read_text(encoding="utf-8-sig").strip()
    if not brief or "由 Agent 看图后填写" in brief:
        raise ValueError("先完成参考分析再收藏")
    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    palette = [c.strip() for c in a.palette.split(",")]
    if not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in palette):
        raise ValueError("色值需用 #RRGGBB，逗号分隔")
    data = {
        "format": "dad.motion-style/1",
        "id": a.id,
        "title": a.title,
        "tags": tags,
        "palette": palette,
        "source": report["title"],
        "usage": a.usage,
        "preview_segment": a.segment,
        "pages": parser.pages,
    }
    LIB.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LIB) as temp:
        staging = Path(temp) / "pack"
        staging.mkdir()
        (staging / "style.yaml").write_text(
            yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf8"
        )
        (staging / "analysis.md").write_text(brief + "\n", encoding="utf8")
        frames = []
        times = []
        for f in selected["frames"]:
            file = (folder / f["file"]).resolve()
            if not file.is_relative_to(folder):
                raise ValueError("帧必须位于验收目录内")
            with Image.open(file) as im:
                im.thumbnail((720, 405))
                frames.append(im.convert("RGB"))
                times.append(f["time"])
        delays = [max(60, round((b - a) * 1000)) for a, b in itertools.pairwise(times)]
        frames[0].save(
            staging / "preview.webp",
            save_all=True,
            append_images=frames[1:],
            duration=delays + [900],
            loop=0,
            quality=90,
        )
        shutil.copyfile(folder / "contact-sheet.png", staging / "pages.png")
        staging.rename(dest)
    return {"saved": str(dest), "pages": len(data["pages"]), "frames": len(frames)}


def search(query):
    words = query.casefold().split()
    result = []
    for p in sorted(LIB.glob("*/style.yaml")):
        data = yaml.safe_load(p.read_text(encoding="utf8"))
        if data.get("format") != "dad.motion-style/1" or p.parent.name != data.get("id"):
            continue
        haystack = " ".join(
            [data["id"], data["title"], *data["tags"], data["source"], data["usage"]]
        ).casefold()
        if all(word in haystack for word in words):
            result.append({**{k: data[k] for k in ("id", "title", "tags", "usage")}, "path": str(p.parent)})
    return result


def main():
    p = argparse.ArgumentParser(description="本地动效风格库")
    sub = p.add_subparsers(dest="action", required=True)
    find = sub.add_parser("search", help="动态检索本地目录，省略查询词列出全部")
    find.add_argument("query", nargs="?", default="")
    save = sub.add_parser("collect", help="显式收藏已核验的动效，拒绝覆盖")
    save.add_argument("id")
    save.add_argument("--review", required=True, type=Path)
    save.add_argument("--brief", required=True, type=Path)
    for key in ("segment", "title", "tags", "palette", "usage"):
        save.add_argument("--" + key, required=True)
    a = p.parse_args()
    try:
        result = search(a.query) if a.action == "search" else collect(a)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        p.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
