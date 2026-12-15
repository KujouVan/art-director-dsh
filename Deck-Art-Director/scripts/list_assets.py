"""只读查询共享美术资产：
1. 隔壁 PPT-Art-Director 的深度风格库（styles/ 与 library/style-packs/）与真实字体库（library/fonts/）
2. 上游 frontend-slides 的 34 套精选 Bold 视觉模板索引
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
PPT_ART_DIRECTOR = Path(os.environ.get("PAD_ROOT") or (ROOT.parent / "PPT-Art-Director")).resolve()
SHARED_STYLES_DIR = PPT_ART_DIRECTOR / "styles"
SHARED_FONTS_DIR = PPT_ART_DIRECTOR / "library" / "fonts"
BOLD_INDEX_PATH = ROOT / "upstream" / "frontend-slides-main" / "bold-template-pack" / "selection-index.json"


def list_styles() -> dict:
    art_styles = []
    for base in (PPT_ART_DIRECTOR/"library/style-packs", SHARED_STYLES_DIR, SHARED_STYLES_DIR/"custom"):
        for yaml_file in sorted(base.glob("*/style.yaml")):
            style_dir = yaml_file.parent
            data = yaml.safe_load(yaml_file.read_text(encoding="utf-8-sig")) or {}
            refs_dir = style_dir / "references"
            manifest = style_dir / "references.json"
            if base.name == "style-packs":
                rows = json.loads(manifest.read_text("utf-8-sig")) if manifest.is_file() else []
                paths = [PPT_ART_DIRECTOR / r["path"] for r in rows if r.get("path")]
            else:
                paths = [f for f in sorted(refs_dir.rglob("*")) if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]
            valid = [str(f.resolve()) for f in paths if f.is_file()]
            art_styles.append(
                {
                    "id": data.get("id", style_dir.name),
                    "name": data.get("name", style_dir.name),
                    "description": data.get("description", ""),
                    "references_count": len(valid),
                    "style_yaml": str(yaml_file),
                    "references_dir": str(refs_dir) if refs_dir.is_dir() else None,
                    "references_manifest": str(manifest) if manifest.is_file() else None,
                    "example_paths": valid[:3],
                }
            )

    bold_templates = []
    if BOLD_INDEX_PATH.is_file():
        raw = json.loads(BOLD_INDEX_PATH.read_text(encoding="utf-8"))
        items = raw.get("templates", raw) if isinstance(raw, dict) else raw
        for item in items:
            if isinstance(item, dict):
                bold_templates.append(
                    {
                        "slug": item.get("slug") or item.get("id") or item.get("name"),
                        "name": item.get("name"),
                        "mood": item.get("mood"),
                        "scheme": item.get("scheme"),
                        "best_for": item.get("best_for"),
                        "preview_md": item.get("preview_md"),
                        "design_md": item.get("design_md"),
                    }
                )
    return {"art_director_styles": art_styles, "frontend_slides_bold_templates": bold_templates}


def search_fonts(query: str = "", cjk_only: bool = False, limit: int = 30) -> list[dict]:
    catalog_path = SHARED_FONTS_DIR / "catalog.json"
    if not catalog_path.is_file():
        return []
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    fonts = data.get("fonts", [])
    q = query.strip().lower()
    results = []
    seen = set()
    for f in fonts:
        if not f.get("render_ok", True):
            continue
        cjk = int(f.get("cjk_glyphs") or 0)
        if cjk_only and cjk < 500:
            continue
        family = str(f.get("family") or "")
        full_name = str(f.get("full_name") or "")
        sources = " ".join(f.get("sources") or [])
        hay = f"{family} {full_name} {sources}".lower()
        if q and q not in hay:
            continue
        rel = str(f.get("file") or "")
        abs_path = (SHARED_FONTS_DIR / rel).resolve()
        if not abs_path.is_file():
            continue
        key = (family, f.get("weight", 400), abs_path.name)
        if key in seen:
            continue
        seen.add(key)
        results.append(
            {
                "family": family,
                "full_name": full_name,
                "weight": f.get("weight", 400),
                "cjk_glyphs": cjk,
                "source": (f.get("sources") or [""])[0],
                "path": str(abs_path),
            }
        )
        if len(results) >= limit:
            break
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="查询 Deck Art Director 共享风格库与字体库")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("styles", help="列出全部可用美术风格与模板")

    fp = sub.add_parser("fonts", help="检索本地共享字体库")
    fp.add_argument("--query", default="", help="按字体名或文件名模糊匹配")
    fp.add_argument("--cjk", action="store_true", help="仅显示含中文字形的字体")
    fp.add_argument("--limit", type=int, default=30)

    args = parser.parse_args()
    if args.cmd == "styles":
        print(json.dumps(list_styles(), ensure_ascii=False, indent=2))
    elif args.cmd == "fonts":
        print(json.dumps(search_fonts(args.query, args.cjk, args.limit), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
