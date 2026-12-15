"""一键初始化 HTML 演示工程（默认复用上游 Anchor Deck 可视化编辑器 + ClickPresenter 放映层）
特性：
  - 零造轮子：直接拷贝装配好的 runtime/，生成后双击 index.html 即可离线点击翻页，按 E 进入中文可视化编辑器
  - 字体自包含：按 --fonts 参数从隔壁 PPT-Art-Director 字体库拷贝真实字体并生成 assets/fonts.css
  - 旧 PPTX 迁移：支持 --from-pptx 直接调用上游 frontend-slides 的 extract-pptx.py 提取文字与图片素材
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_SRC = ROOT / "runtime"
REVEAL_SRC = ROOT / "vendor" / "reveal.js" / "dist"
EXTRACT_PPTX = ROOT / "upstream" / "frontend-slides-main" / "scripts" / "extract-pptx.py"
PPT_ART_DIRECTOR = Path(os.environ.get("PAD_ROOT") or (ROOT.parent / "PPT-Art-Director")).resolve()
SHARED_FONTS_DIR = PPT_ART_DIRECTOR / "library" / "fonts"


def slugify(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "-", name.strip()).strip("-.")
    return cleaned or "untitled-deck"


def font_format(suffix: str) -> str:
    return {
        ".woff2": "woff2",
        ".woff": "woff",
        ".otf": "opentype",
        ".ttf": "truetype",
    }.get(suffix.lower(), "truetype")


def bundle_fonts(font_queries: list[str], dest_dir: Path) -> list[dict]:
    catalog_path = SHARED_FONTS_DIR / "catalog.json"
    if not catalog_path.is_file() or not font_queries:
        return []
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")).get("fonts", [])
    fonts_out = dest_dir / "assets" / "fonts"
    fonts_out.mkdir(parents=True, exist_ok=True)

    bundled = []
    css_lines = ["/* 自动从共享字体库打包的离线真实字体（零外网依赖） */"]

    for raw_q in font_queries:
        q = raw_q.strip()
        if not q:
            continue
        ql = q.lower()
        # 优先精确匹配 family / full_name，再退化到子串匹配
        match = None
        for f in catalog:
            if not f.get("render_ok", True):
                continue
            fam = str(f.get("family") or "").lower()
            full = str(f.get("full_name") or "").lower()
            if ql == fam or ql == full:
                match = f
                break
        if match is None:
            for f in catalog:
                if not f.get("render_ok", True):
                    continue
                hay = f"{f.get('family','')} {f.get('full_name','')} {' '.join(f.get('sources') or [])}".lower()
                if ql in hay:
                    match = f
                    break
        if match is None:
            bundled.append({"query": q, "status": "not_found"})
            continue

        src = (SHARED_FONTS_DIR / match["file"]).resolve()
        if not src.is_file():
            bundled.append({"query": q, "status": "file_missing"})
            continue

        safe_name = slugify(match.get("full_name") or match.get("family") or src.stem) + src.suffix.lower()
        dst = fonts_out / safe_name
        shutil.copy2(src, dst)
        fam_name = match.get("family") or q
        is_var = bool(match.get("variable"))
        weight_css = "100 900" if is_var else str(int(match.get("weight") or 400))
        css_lines.append(
            f"@font-face {{\n"
            f"  font-family: '{fam_name}';\n"
            f"  src: url('fonts/{safe_name}') format('{font_format(src.suffix)}');\n"
            f"  font-weight: {weight_css};\n"
            f"  font-style: normal;\n"
            f"  font-display: swap;\n"
            f"}}\n"
        )
        bundled.append(
            {
                "query": q,
                "status": "bundled",
                "family": fam_name,
                "weight": weight_css,
                "variable": is_var,
                "file": f"assets/fonts/{safe_name}",
                "cjk_glyphs": match.get("cjk_glyphs", 0),
            }
        )

    (dest_dir / "assets" / "fonts.css").write_text("\n".join(css_lines), encoding="utf-8")
    return bundled


ANCHOR_STARTER_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="stylesheet" href="assets/fonts.css">
  <link rel="stylesheet" href="runtime/vanilla-picker.css" data-html-deck-editor-runtime="0.1.8">
  <link rel="stylesheet" href="runtime/html-deck-editor.css" data-html-deck-editor-runtime="0.1.8">
  <link rel="stylesheet" href="runtime/click-presenter.css">
  <link rel="stylesheet" href="runtime/motion-studio.css">
  <style>
    :root {{
      --bg: #121417;
      --ink: #f2efe9;
      --muted: rgba(242, 239, 233, 0.72);
      --accent: #d94136;
      --font-display: 'Microsoft YaHei', sans-serif;
      --font-body: 'Microsoft YaHei', sans-serif;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
      background: #0a0b0d;
      overflow: hidden;
    }}
    section.slide {{
      position: relative;
      width: 1920px;
      height: 1080px;
      overflow: hidden;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-body);
      padding: 96px 110px;
    }}
    h1 {{
      margin: 0;
      font-family: var(--font-display);
      font-size: 96px;
      line-height: 1.08;
      letter-spacing: -0.02em;
    }}
    .lead {{
      margin-top: 28px;
      font-size: 32px;
      color: var(--muted);
      max-width: 1120px;
      line-height: 1.5;
    }}
  </style>
</head>
<body>
  <deck-stage id="deckStage" width="1920" height="1080">
    <section class="slide active visible" data-label="封面">
      <h1 data-morph="deck-title" data-fx="fade">{title}</h1>
      <p class="lead" data-step="1">左键或空格步进/翻页 · 按 G 打开总览 · 按 F 全屏 · 按 E 编辑 · 按 M 调整动效</p>
    </section>
  </deck-stage>

  <script src="runtime/deck-stage.js" data-html-deck-editor-runtime="0.1.8"></script>
  <script src="runtime/vanilla-picker.js" data-html-deck-editor-runtime="0.1.8"></script>
  <script src="runtime/html-to-image.js" data-html-deck-editor-runtime="0.1.8"></script>
  <script src="runtime/jspdf.umd.min.js" data-html-deck-editor-runtime="0.1.8"></script>
  <script src="runtime/jszip.min.js" data-html-deck-editor-runtime="0.1.8"></script>
  <script src="runtime/html-deck-editor.js" data-html-deck-editor-runtime="0.1.8"></script>
  <script data-html-deck-editor-runtime="0.1.8">
    (function () {{
      function mountHtmlDeckEditor() {{
        if (!document.getElementById("deckStage")) return;
        if (!window.HtmlDeckEditor || window.__htmlDeckEditorMounted) return;
        try {{
          window.editor = window.HtmlDeckEditor.mount();
          window.__htmlDeckEditorMounted = true;
        }} catch (error) {{
          console.error("HtmlDeckEditor failed to mount.", error);
        }}
      }}
      if (document.readyState === "loading") {{
        window.addEventListener("DOMContentLoaded", mountHtmlDeckEditor, {{ once: true }});
      }} else {{
        mountHtmlDeckEditor();
      }}
      window.addEventListener("load", mountHtmlDeckEditor, {{ once: true }});
    }})();
  </script>
  <script src="runtime/gsap/gsap.min.js"></script>
  <script src="runtime/gsap/CustomEase.min.js"></script>
  <script src="runtime/gsap/SplitText.min.js"></script>
  <script src="runtime/gsap/Flip.min.js"></script>
  <script src="runtime/gsap/DrawSVGPlugin.min.js"></script>
  <script src="runtime/gsap/ScrambleTextPlugin.min.js"></script>
  <script src="runtime/motion-engine.js"></script>
  <script src="runtime/motion-studio.js"></script>
  <script src="runtime/click-presenter.js"></script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="创建新的 Deck Art Director HTML 演示工程")
    parser.add_argument("name", help="项目目录名或标题")
    parser.add_argument("--title", default="", help="演示标题（默认同 name）")
    parser.add_argument("--out", default="", help="自定义输出目录（默认 D:\\Agent公共项目\\Deck-Art-Director\\decks\\<slug>）")
    parser.add_argument("--fonts", default="", help="逗号分隔的共享字库查询词，自动打包进 assets/fonts/")
    parser.add_argument("--from-pptx", default="", help="可选：从已有 .pptx 提取文字和图片到 source-extracted/")
    parser.add_argument("--engine", choices=["anchor", "reveal"], default="anchor", help="默认 anchor（含可视化编辑器+点击步进+Morph）")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有目录的 runtime 与模板")
    args = parser.parse_args()

    slug = slugify(args.name)
    title = args.title.strip() or args.name.strip()
    dest = Path(args.out).resolve() if args.out else (ROOT / "decks" / slug)
    if dest.exists() and not args.force:
        print(json.dumps({"ok": False, "error": f"目标目录已存在: {dest}（加 --force 允许覆写）"}, ensure_ascii=False))
        return 1

    (dest / "assets" / "images").mkdir(parents=True, exist_ok=True)
    (dest / "assets" / "fonts.css").write_text("/* 可在此或通过 --fonts 参数写入离线 @font-face */\n", encoding="utf-8")

    if args.engine == "anchor":
        rt_dest = dest / "runtime"
        if rt_dest.exists():
            shutil.rmtree(rt_dest)
        shutil.copytree(RUNTIME_SRC, rt_dest)
        index_path = dest / "index.html"
        if not index_path.exists() or args.force:
            index_path.write_text(ANCHOR_STARTER_HTML.format(title=title), encoding="utf-8")
    else:
        rev_dest = dest / "reveal"
        if rev_dest.exists():
            shutil.rmtree(rev_dest)
        shutil.copytree(REVEAL_SRC, rev_dest)

    font_queries = [x.strip() for x in args.fonts.split(",") if x.strip()]
    bundled_fonts = bundle_fonts(font_queries, dest)

    extracted = None
    if args.from_pptx:
        pptx_path = Path(args.from_pptx).resolve()
        extract_dir = dest / "source-extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [sys.executable, str(EXTRACT_PPTX), str(pptx_path), str(extract_dir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        extracted = {
            "source": str(pptx_path),
            "output_dir": str(extract_dir),
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip()[:1000],
            "stderr": proc.stderr.strip()[:1000],
        }

    manifest = {
        "name": title,
        "slug": slug,
        "engine": args.engine,
        "deck_dir": str(dest),
        "index_html": str(dest / "index.html"),
        "bundled_fonts": bundled_fonts,
        "extracted_pptx": extracted,
    }
    (dest / "deck.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, **manifest}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
