"""Local draft builder for supplied content. No network, no text invention."""

from __future__ import annotations

from html import escape
from pathlib import Path
import re
import textwrap
import zipfile
from xml.etree import ElementTree

THEMES = {
    "field-notes": ("#f6f5ec", "#182d26", "#0c7054", "#e36c3e"),
    "atlas": ("#f1f3fa", "#172142", "#2642c5", "#ff683f"),
    "night": ("#121b29", "#f5f3ec", "#77d9bb", "#f2bb64"),
}


def sections(source: Path | None, title: str, text: str, assets: Path):
    """Each input block may become several slides. Preserve text and separate pictures."""
    blocks = []
    if source:
        ext = source.suffix.lower()
        if ext == ".pptx":
            from pptx import Presentation
            from pptx.enum.shapes import MSO_SHAPE_TYPE
            from PIL import Image
            import io

            def unpack(shapes):
                for shape in shapes:
                    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                        yield from unpack(shape.shapes)
                    else:
                        yield shape

            slide_list = Presentation(source).slides
            for number, slide in enumerate(slide_list, 1):
                lines, pictures = [], []
                title_shape = slide.shapes.title
                best = None
                best_index = 0
                for shape in unpack(slide.shapes):
                    if shape.has_text_frame and shape.text.strip():
                        value = shape.text.strip()
                        # Drop a page counter matching this slide, never promote one to the heading.
                        if (
                            re.fullmatch(r"0*" + str(number) + r"\s*/\s*0*" + str(len(slide_list)), value)
                            or value == "━"
                        ):
                            continue
                        sizes = [
                            font.size.pt
                            for para in shape.text_frame.paragraphs
                            for font in [para.font, *(r.font for r in para.runs)]
                            if font.size
                        ]
                        rank = (
                            title_shape is not None and shape.shape_id == title_shape.shape_id,
                            max(sizes, default=0),
                            -int(shape.top or 0),
                        )
                        if best is None or rank > best:
                            best, best_index = rank, len(lines)
                        lines.extend(value.splitlines())
                    elif shape.has_table:
                        lines.extend("   ·   ".join(c.text for c in r.cells) for r in shape.table.rows)
                    elif shape.has_chart:
                        raise ValueError("快速排版无法保留原生图表，请使用 AI 创作并核对原始数据。")
                    elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                        assets.mkdir(parents=True, exist_ok=True)
                        name = f"p{number}-{len(pictures)}.png"
                        with Image.open(io.BytesIO(shape.image.blob)) as im:
                            im.thumbnail((2000, 2000))
                            im.convert("RGBA").save(assets / name)
                        pictures.append(name)
                if best_index:
                    lines.insert(0, lines.pop(best_index))
                if not lines and not pictures:
                    raise ValueError(f"第 {number} 页没有可提取的文字或图片，请改用 AI 创作")
                blocks.append(("\n".join(lines) or f"{title} · {number}", pictures))
        elif ext == ".docx":
            with zipfile.ZipFile(source) as package:
                data = package.read("word/document.xml")
            document = ElementTree.fromstring(data)
            text = "\n".join(
                "".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
                for p in document.iter()
                if p.tag.endswith("}p")
            )
        elif ext == ".pdf":
            try:
                import fitz
            except ImportError as exc:
                raise ValueError("读取 PDF 需要 PyMuPDF，也可粘贴原文。") from exc
            with fitz.open(source) as pdf:
                for i, page in enumerate(pdf, 1):
                    words = page.get_text().strip()
                    if not words:
                        raise ValueError(f"PDF 第 {i} 页没有文本层，请改用 AI 创作")
                    blocks.append((words, []))
        else:
            text = source.read_text(encoding="utf-8-sig")
    if not blocks:
        blocks = [(b, []) for b in re.split(r"(?m)^\s*---\s*$|(?=^#{1,2}\s+)", text) if b.strip()]
    slides = []
    for block, pictures in blocks:
        lines = [re.sub(r"^#{1,6}\s+", "", line.strip()) for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        heading = lines.pop(0)
        # Keep all content in the body for paragraphs without a short heading.
        if len(heading) > 36:
            lines.insert(0, heading)
            heading = title if len(title) <= 36 else title[:35] + "…"
        body = []
        for line in lines:
            body.extend(
                textwrap.wrap(line, width=27 if pictures or not slides else 38, replace_whitespace=True)
            )
        for i in range(max(1, (len(body) + 5) // 6, (len(pictures) + 2) // 3)):
            slides.append((heading, body[i * 6 : i * 6 + 6], pictures[i * 3 : i * 3 + 3]))
    if not slides:
        raise ValueError("请输入正文，或选取含可读内容的文档")
    if len(slides) > 60:
        raise ValueError("快速稿超过 60 页，请分段导入或用 AI 提炼")
    return slides


def pptx_draft(path, pages, palette):
    """A real, editable input draft. Standard PAD still handles all PowerPoint redesigns."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    doc = Presentation()
    doc.slide_width, doc.slide_height = Inches(13 + 1 / 3), Inches(7.5)
    bg, ink, accent, marker = palette
    for i, (heading, lines, _) in enumerate(pages, 1):
        slide = doc.slides.add_slide(doc.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor.from_string(bg[1:])

        def label(text, x, y, w, h, size, color, bold=False):
            tf = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
            tf.word_wrap = True
            tf.text = text
            for para in tf.paragraphs:
                para.font.name = "Microsoft YaHei"
                para.font.size = Pt(size)
                para.font.bold = bold
                para.font.color.rgb = RGBColor.from_string(color[1:])
                para.space_after = Pt(9)

        label(f"{i:02d}    /    {len(pages):02d}", 0.83, 0.42, 3, 0.5, 15, accent, True)
        label(heading, 0.8, 1.13 if lines else 2.49, 11.7, 1.75, 36 if len(heading) > 19 else 45, ink, True)
        if lines:
            label("\n".join(lines), 0.84, 2.96, 11.7, 4.16, 19, ink)
        label("━", 0.8, 6.84, 1, 0.45, 15, marker, True)
    doc.save(path)


def diagram(i):
    # Editable heading and body remain outside the illustration.
    if i % 3 == 1:
        content = "".join(f'<circle cx="{340 + k * 7}" cy="340" r="{315 - 12 * k}" />' for k in range(24))
    elif i % 3 == 2:
        content = "".join(
            f'<rect x="110" y="110" width="460" height="460" transform="rotate({k * 4} 340 340)"/>'
            for k in range(19)
        )
    else:
        content = "".join(
            f'<path d="M60 {120 + 14 * k} Q240 {680 - 13 * k}, 360 {360 - 8 * k} T630 {510 - 14 * k}"/>'
            for k in range(32)
        )
    return (
        '<svg viewBox="0 0 680 680" fill="none" stroke="var(--accent)" stroke-width="3" aria-hidden="true">'
        + content
        + "</svg>"
    )


def html_draft(folder, pages, options, palette):
    bg, ink, accent, marker = palette
    title = escape(options["title"])
    font = options["font"]
    if not re.fullmatch(r"[\w .()\-]+", font):
        font = "Noto Sans SC"
    design = f"""<style>
    :root{{--bg:{bg};--ink:{ink};--accent:{accent};--mark:{marker};--dad-shutter-bg:var(--bg);--dad-shutter-accent:var(--accent);--dad-shutter-blend:normal}}
    body{{margin:0;background:#15161d}}
    section.slide{{color:var(--ink);background:var(--bg);font:400 38px/1.45 '{font}','Microsoft YaHei',sans-serif;padding:78px 110px;isolation:isolate}}
    section header,section footer{{position:absolute;left:110px;right:110px;display:flex;align-items:center;justify-content:space-between;font-size:24px;height:74px}}
    section header{{border-bottom:2px solid;top:49px}}section footer{{border-top:2px solid;bottom:38px;color:var(--accent)}}
    section header span{{width:66px;height:16px;background:var(--mark)}} section footer strong{{font:600 31px Arial}}
    .copy{{position:absolute;top:160px;left:110px;bottom:166px;display:flex;flex-direction:column;justify-content:center;width:1310px}}
    .pic .copy{{width:975px}} section h1{{font-size:89px;line-height:1.2;letter-spacing:-.04em;margin:0 0 38px;overflow-wrap:anywhere}}
    .long h1{{font-size:63px}} .pic h1{{font-size:67px}} .pic.long h1{{font-size:49px}}
    .line{{font-size:32px;margin:7px 0;white-space:pre-wrap;overflow-wrap:anywhere}}
    .pic .line{{font-size:30px}}
    section figure{{position:absolute;right:100px;top:176px;width:680px;height:720px;margin:0;display:grid;gap:16px;grid-auto-rows:minmax(0,1fr)}}
    figure img,figure svg{{object-fit:contain;width:100%;height:100%}}
    .plain figure{{width:406px;right:60px;opacity:.62}}
    .hero h1{{font-size:102px;color:var(--accent)}} .hero.long h1{{font-size:65px}}
    </style>"""
    markup = []
    static = options["intensity"] == "static"
    transition = "none" if static else options["transition"]
    for i, (heading, lines, pics) in enumerate(pages, 1):
        hero = not pics and i == 1 and len(lines) <= 3
        cls = (
            "slide "
            + ("active visible " if i == 1 else "")
            + ("hero pic" if hero else "pic" if pics else "plain")
        )
        if len(heading) > 17:
            cls += " long"
        lines_html = []
        for j, line in enumerate(lines):
            attrs = "" if static else 'data-fx="fade"'
            if options["click"] and not static:
                attrs += f' data-step="{j // 2 + 1}"'
            lines_html.append(f'<p class="line" {attrs}>{escape(line)}</p>')
        image = "".join(f'<img src="assets/images/{name}" alt="原稿插图">' for name in pics) or diagram(i)
        animation = (
            ""
            if static
            else 'data-fx="left" data-fx-blur="0" data-fx-distance="70" data-fx-ease="power2.out" data-fx-duration="0.84"'
            if options["intensity"] == "standard"
            else 'data-fx="fade"'
        )
        markup.append(f'''<section class="{cls}" data-label="{escape(heading)}" data-transition="{transition}">
        <header><b>{title}</b><span></span></header>
        <figure {animation}>{image}</figure>
        <div class="copy"><h1 {animation}>{escape(heading)}</h1>{"".join(lines_html)}</div>
        <footer><strong>{i:02d} / {len(pages):02d}</strong></footer></section>''')
    file = folder / "index.html"
    base = file.read_text(encoding="utf8")
    result = (
        base[: base.index("<style>")]
        + design
        + '</head><body><deck-stage id="deckStage" width="1920" height="1080">\n'
    )
    result += "\n".join(markup) + base[base.index("</deck-stage>") :]
    file.write_text(result, encoding="utf8")
