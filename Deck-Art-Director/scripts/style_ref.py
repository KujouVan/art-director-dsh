"""Collect local reference evidence. Visual interpretation belongs to the authoring agent."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat

HERE = Path(__file__).resolve().parent
ROLES = ("visual", "motion", "structure", "all")


def command(args, timeout=60):
    proc = subprocess.run(
        args, check=False, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout
    )
    if proc.returncode:
        raise ValueError((proc.stderr or proc.stdout or "外部工具失败")[-1200:])
    return proc.stdout


def compact_sheet(rows, dest):
    """One row per sample group, at most six columns per strip."""
    strips = [(name, row[i : i + 6]) for name, row in rows for i in range(0, len(row), 6)]
    if not strips:
        raise ValueError("无可拼接画面")
    w, h = 344, 194
    canvas = Image.new(
        "RGB", (max(len(r) for _, r in strips) * (w + 8) + 8, len(strips) * (h + 32) + 8), "#1b2028"
    )
    draw = ImageDraw.Draw(canvas)
    for n, (name, row) in enumerate(strips):
        for k, (file, caption) in enumerate(row):
            x, y = 8 + k * (w + 8), 8 + n * (h + 32)
            draw.text((x + 2, y + 4), name + "   " + caption, fill="#e2ebf9")
            with Image.open(file) as src:
                frame = ImageOps.contain(src.convert("RGB"), (w, h), Image.Resampling.LANCZOS)
                canvas.paste(frame, (x + (w - frame.width) // 2, y + 24 + (h - frame.height) // 2))
    canvas.save(dest)


def row_for(group, base):
    return [
        (base / f["file"], (f"{f['time']:.3f}s" if f.get("time") is not None else "still"))
        for f in group["frames"]
    ]


def stats(group, base):
    prev = None
    for f in group["frames"]:
        with Image.open(base / f["file"]) as source:
            thumb = source.convert("RGB").resize((160, 90), Image.Resampling.BOX)
        q = thumb.quantize(6)
        palette = q.getpalette()
        f["palette"] = [
            "#" + bytes(palette[3 * i : 3 * i + 3]).hex()
            for count, i in sorted(q.getcolors(), reverse=True)[:5]
        ]
        if prev:
            f["mean_delta"] = round(sum(ImageStat.Stat(ImageChops.difference(prev, thumb)).mean) / 3, 2)
        prev = thumb


def media(file, folder, opts):
    info = json.loads(
        command(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,duration,avg_frame_rate",
                "-of",
                "json",
                file,
            ]
        )
    )
    stream = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if not stream:
        raise ValueError("找不到视频流")
    duration = float(stream.get("duration") or info["format"].get("duration", 0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("无法确定视频时长")
    start = opts.start
    span = duration - start if opts.duration is None else min(opts.duration, duration - start)
    if span <= 0:
        raise ValueError("起始点超出视频范围")
    times = opts.times or [start + span * (i + 0.5) / opts.count for i in range(opts.count)]
    if any(t >= duration for t in times):
        raise ValueError("抽帧时间超出视频，请指定片内时间")
    frames = []
    for i, t in enumerate(times):
        target = folder / f"frame-{i:02}.png"
        # Seeking to just after the last presentation timestamp can yield no image.
        for seek in (t, max(0, t - 0.15), 0):
            command(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-loglevel",
                    "error",
                    "-y",
                    "-ss",
                    str(seek),
                    "-i",
                    file,
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale='min(1440,iw)':-2",
                    target,
                ]
            )
            if target.is_file() and target.stat().st_size:
                break
        else:
            raise ValueError("FFmpeg 未产生有效画面")
        frames.append({"file": target.name, "time": seek, "requested": t})
    return {
        "kind": "video",
        "duration": duration,
        "clock": "ffmpeg-requested",
        "rate": stream.get("avg_frame_rate"),
        "frames": frames,
    }


def motion_harness(link, folder, opts):
    if not re.fullmatch(
        r"(?:https://(?:www\.)?motionharness\.top/templates/t/)?[\w-]+/?(?:\?[\w=&%-]+)?", link
    ):
        raise ValueError("需要 MotionHarness 模板 ID 或模板链接")
    cli = shutil.which("mh")
    if not cli:
        env_mh = os.environ.get("MH_CLI_PATH", "").strip()
        if env_mh and Path(env_mh).is_file():
            cli = env_mh
    if not cli:
        raise ValueError("未找到本机 mh，请提供本地参考")
    if Path(cli).suffix.lower() in (".cmd", ".bat"):
        # npm's JS entry avoids interpolating template URLs in cmd.exe.
        entry = Path(cli).parent / "node_modules/@motionharness/cli/bin/mh"
        if not entry.is_file():
            raise ValueError("无法识别本机 mh 入口")
        base = ["node", entry]
    else:
        base = [cli]
    args = base + ["hub", "preview", link, "--contact-sheet", "--output-dir", folder]
    if opts.times:
        args += ["--times", json.dumps(opts.times)]
    command(args, timeout=100)
    files = sorted(f for f in folder.rglob("*") if f.suffix.lower() in (".png", ".jpg", ".webp", ".jpeg"))
    raw = [f for f in files if "sheet" not in f.stem.lower()] or files
    if not raw:
        raise ValueError("mh 没有返回可查看的画面")
    return {
        "kind": "mh",
        "clock": "mh-preview",
        "frames": [{"file": f.relative_to(folder).as_posix()} for f in raw],
    }


def sample(value, out, opts):
    if value.startswith("mh:"):
        return motion_harness(value[3:], out, opts)
    src = Path(value).resolve()
    if src.is_dir():
        src = src / "index.html"
    if not src.is_file():
        raise ValueError("找不到本地文件 " + str(src))
    ext = src.suffix.lower()
    if ext in (".html", ".htm"):
        config = {
            "page": opts.page,
            "step": opts.step,
            "count": opts.count,
            "times": opts.times,
            "duration": opts.duration or 2,
        }
        return json.loads(command(["node", HERE / "reference.mjs", src, out, json.dumps(config)], timeout=90))
    if ext in (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"):
        with Image.open(src) as im:
            if not getattr(im, "is_animated", False):
                still = ImageOps.exif_transpose(im).convert("RGB")
                still.thumbnail((1920, 1920))
                still.save(out / "still.png")
                return {"kind": "image", "clock": "still", "frames": [{"file": "still.png"}]}
    if ext not in (".gif", ".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v", ".mpg", ".webp", ".apng", ".png"):
        raise ValueError("需要本地图片、视频、GIF 或 HTML")
    return media(src, out, opts)


def main():
    parser = argparse.ArgumentParser(
        description="本地参考采样。多个输入用 visual=、motion=、structure= 指定各自职责"
    )
    parser.add_argument("inputs", nargs="+", help="文件、Deck 目录或显式 mh:模板ID")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--step", type=int, default=0)
    parser.add_argument("--start", type=float, default=0, help="视频起点秒数")
    parser.add_argument("--duration", type=float, help="视频区间长度，或普通 HTML 观察时长")
    parser.add_argument("--times", help="逗号分隔的绝对秒数")
    parser.add_argument("--count", choices=[5, 12], type=int, default=5)
    a = parser.parse_args()
    if a.times:
        try:
            a.times = list(map(float, a.times.split(",")))
        except ValueError:
            parser.error("--times 需要逗号分隔的秒数")
        if (
            len(a.times) > 48
            or any(not math.isfinite(t) or t < 0 for t in a.times)
            or a.times != sorted(set(a.times))
        ):
            parser.error("时间必须递增且非负，最多 48 个")
    if a.start < 0 or not math.isfinite(a.start) or a.duration is not None and not 0 < a.duration <= 86400:
        parser.error("时间范围无效")
    out = a.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("为保留已有分析，请指定新的输出目录")
    out.mkdir(parents=True, exist_ok=True)
    result = {"format": "dad.reference/1", "references": [], "errors": []}
    brief = [
        "# 本次设计方向",
        "",
        "先读 reference.png 和 manifest.json。主色为像素统计，帧差为缩略图平均通道差。观察时间不等于动画参数。",
        "",
    ]
    rows = []
    for i, raw in enumerate(a.inputs, 1):
        role, sep, value = raw.partition("=")
        if not sep or role not in ROLES:
            role, value = "all", raw
        dest = out / f"ref-{i:02}"
        dest.mkdir()
        try:
            group = sample(value, dest, a)
            stats(group, dest)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result["errors"].append({"source": value, "reason": str(exc)})
            continue
        group.update(role=role, source=value)
        for frame in group["frames"]:
            frame["file"] = dest.name + "/" + frame["file"]
        result["references"].append(group)
        rows.append((f"R{i} / {role}", row_for(group, out)))
        brief += [
            f"## R{i} · {role} · {group['kind']}",
            f"- 来源 {value}",
            f"- 采样 {group['clock']}",
            "- 末个样本主色 " + "  ".join(group["frames"][-1]["palette"]),
        ]
        if group["kind"] == "image":
            brief += ["- 静态画面只支持版式与美术判断，不能证明运动方式。"]
    brief += [
        "",
        "## 由 Agent 看图后填写",
        "- 实测依据及对应帧",
        "- 推测的运动顺序、时长范围与不确定项",
        "- 本稿采用的构图、字形、色彩、点击分段和实际动效参数",
        "- 不沿用的细节及理由",
        "- 成稿抽查位置和修正记录",
    ]
    if rows:
        compact_sheet(rows, out / "reference.png")
    (out / "brief.md").write_text("\n".join(brief) + "\n", encoding="utf8")
    (out / "manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"out": str(out), "sources": len(rows), "errors": result["errors"]}, ensure_ascii=False))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
