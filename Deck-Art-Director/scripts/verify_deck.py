"""调用无头 Edge 验收脚本并拼出接触表（contact-sheet.png）"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw
from style_ref import compact_sheet, row_for

ROOT = Path(__file__).resolve().parents[1]
VERIFY_MJS = ROOT / "scripts" / "verify_deck.mjs"


def build_contact_sheet(verify_dir: Path, report: dict) -> Path | None:
    slides = report.get("slides") or []
    if not slides:
        return None
    cols = min(3, len(slides))
    rows = math.ceil(len(slides) / cols)
    thumb_w, thumb_h = 640, 360
    pad, head_h = 20, 34
    sheet_w = pad + cols * (thumb_w + pad)
    sheet_h = pad + rows * (thumb_h + head_h + pad)

    canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)

    for idx, s in enumerate(slides):
        shot_path = verify_dir / s["screenshot"]
        if not shot_path.is_file():
            continue
        r = idx // cols
        c = idx % cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + head_h + pad)

        issues = (
            len(s.get("brokenImages") or [])
            + len(s.get("overflowText") or [])
            + len(s.get("outOfBounds") or [])
        )
        badge_color = (46, 170, 96) if issues == 0 else (217, 65, 54)
        status_txt = "OK" if issues == 0 else f"ISSUES:{issues}"

        draw.rectangle([x, y, x + thumb_w, y + head_h], fill=(28, 31, 38))
        draw.rectangle([x, y, x + 8, y + head_h], fill=badge_color)
        draw.text(
            (x + 16, y + 9),
            f"P{s['index']:02d}  steps:{s.get('stepCount', 0)}  [{status_txt}]",
            fill=(235, 235, 240),
        )

        with Image.open(shot_path) as im:
            resized = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            canvas.paste(resized, (x, y + head_h))
        draw.rectangle([x, y, x + thumb_w, y + head_h + thumb_h], outline=(60, 66, 78), width=1)

    out_path = verify_dir / "contact-sheet.png"
    canvas.save(out_path, optimize=True)
    return out_path


def sample_pair(raw):
    try:
        page, target = map(int, raw.split(":"))
        if page > 0 and target >= 0:
            return page, target
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("请输入 页:段 或 起页:止页，如 1:0 或 1:2")


def render_samples(folder, report, manifest):
    sources = []
    if manifest:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if data.get("format") != "dad.reference/1":
            raise ValueError("需要 style_ref.py 的 manifest.json")
        for i, src in enumerate(data["references"], 1):
            sources.append((f"R{i} {src['role']}", row_for(src, manifest.parent)))
    for sample in report["samples"]:
        if sample["kind"] == "transition":
            label = f"T{sample['from']}-{sample['to']} {sample['mode']}"
            with Image.open(folder / sample["compare"]) as a, Image.open(folder / sample["rewind"]) as b:
                diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
                sample["repeatablePixels"] = diff.getbbox() is None
                if not sample["repeatablePixels"]:
                    report["ok"] = False
                    diff.save(folder / (label.split()[0] + "-diff.png"))
        else:
            label = f"P{sample['page']} S{sample['step']}"
        rows = sources + [(label, row_for(sample, folder))]
        filename = label.replace(" ", "-") + ".png"
        compact_sheet(rows, folder / filename)
        sample["sheet"] = filename


def main() -> int:
    parser = argparse.ArgumentParser(description="使用本机无头 Edge 逐页验收 HTML 演示并生成接触表")
    parser.add_argument("deck_dir", help="演示工程目录（包含 index.html）")
    parser.add_argument("--out", default="", help="输出验收目录（默认 <deck_dir>/verify）")
    parser.add_argument("--cue", help="用动效面板导出的 motion-notes.json 还原一帧")
    parser.add_argument("--note-id", help="按 ID 选择批注，默认最后一条")
    parser.add_argument(
        "--segment", action="append", type=sample_pair, default=[], help="页:段，开场为 0，可重复"
    )
    parser.add_argument(
        "--transition", action="append", type=sample_pair, default=[], help="起页:止页，可重复"
    )
    parser.add_argument("--frames", type=int, choices=(5, 12), default=5)
    parser.add_argument("--reference", type=Path, help="style_ref.py 生成的 manifest.json")
    args = parser.parse_args()
    if any(not b or a == b for a, b in args.transition):
        parser.error("转场需要两个不同的页，页码从 1 开始")
    samples = [
        {"kind": kind, "pair": pair, "count": args.frames}
        for kind, pairs in (("segment", args.segment), ("transition", args.transition))
        for pair in dict.fromkeys(pairs)
    ]
    if args.reference and not samples:
        parser.error("--reference 需同时指定 --segment 或 --transition")

    if args.note_id and not args.cue:
        parser.error("--note-id 需要同时提供 --cue")

    deck_dir = Path(args.deck_dir).resolve()
    verify_dir = Path(args.out).resolve() if args.out else (deck_dir / "verify")
    cmd = ["node", str(VERIFY_MJS), str(deck_dir), "--out", str(verify_dir)]
    if samples:
        cmd.extend(["--samples", json.dumps(samples)])
    if args.cue:
        cmd.extend(["--cue", str(Path(args.cue).resolve())])
    if args.note_id:
        cmd.extend(["--note-id", args.note_id])
    proc = subprocess.run(
        cmd, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        print(proc.stderr or proc.stdout, file=sys.stderr)
        return proc.returncode

    report_path = verify_dir / "verify-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    render_samples(verify_dir, report, args.reference)
    sheet = build_contact_sheet(verify_dir, report)
    if sheet:
        report["contact_sheet"] = str(sheet)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "ok": report["ok"],
                "slides": report["slideCount"],
                "hasEditor": report["hasEditor"],
                "hasClickPresenter": report["hasClickPresenter"],
                "interaction": report["interaction"],
                "motion_ok": (report.get("motion") or {}).get("ok"),
                "segments": len((report.get("motion") or {}).get("checks", [])),
                "cue": report.get("cue"),
                "samples": [
                    {k: s.get(k) for k in ("sheet", "repeatablePixels", "reason") if k in s}
                    for s in report["samples"]
                ],
                "loadedFonts": report["loadedFonts"],
                "consoleErrors": report["consoleErrors"],
                "contact_sheet": report.get("contact_sheet"),
                "report": str(report_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
