"""多宿主 Skill/Plugin 同步安装、升级、卸载与体检脚本（DeepSeek Harness + Antigravity + Codex）"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAD_ROOT = Path(os.environ.get("PAD_ROOT") or (ROOT.parent / "PPT-Art-Director")).resolve()
HOME = Path.home().resolve()

ALLOWED_PLUGIN_FIELDS = {
    "name",
    "displayName",
    "description",
    "version",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}
ALLOWED_LOGO_SUFFIXES = {".png", ".svg", ".jpg", ".jpeg", ".webp"}

REQUIRED_RUNTIME = [
    "runtime/html-deck-editor.js",
    "runtime/html-deck-editor.css",
    "runtime/deck-stage.js",
    "runtime/click-presenter.js",
    "runtime/click-presenter.css",
    "runtime/motion-engine.js",
    "runtime/motion-studio.js",
    "runtime/motion-studio.css",
    "runtime/gsap/gsap.min.js",
    "runtime/gsap/SplitText.min.js",
    "runtime/gsap/ScrambleTextPlugin.min.js",
    "runtime/gsap/DrawSVGPlugin.min.js",
    "scripts/style_ref.py",
    "scripts/edge.mjs",
    "scripts/frames.mjs",
    "scripts/reference.mjs",
    "scripts/motion_library.py",
    "scripts/verify_deck.py",
    "scripts/verify_deck.mjs",
    "scripts/motion_checks.mjs",
]


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files_equal(src: Path, dst: Path) -> bool:
    h1, h2 = sha256_file(src), sha256_file(dst)
    return h1 is not None and h1 == h2


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def render_dsh_skill_text() -> str:
    src = ROOT / "editions" / "dsh" / "SKILL.md"
    if not src.is_file():
        src = ROOT / "skills" / "deck-art-director" / "SKILL.md"
    text = src.read_text(encoding="utf-8")
    return text.replace("{{DAD_ROOT}}", str(ROOT)).replace("{{PAD_ROOT}}", str(PAD_ROOT))


def validate_plugin_manifest(plugin_dir: Path, expected_version: str | None = None) -> list[str]:
    errors: list[str] = []
    manifest_path = plugin_dir / "plugin.json"
    if not manifest_path.is_file():
        return [f"缺少 plugin.json: {manifest_path}"]
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return [f"plugin.json 解析失败: {exc}"]
    if not isinstance(data, dict):
        return ["plugin.json 根节点必须为对象"]

    unknown = sorted(set(data.keys()) - ALLOWED_PLUGIN_FIELDS)
    if unknown:
        errors.append(f"plugin.json 存在未定义顶层字段: {', '.join(unknown)}")

    name = data.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        errors.append("plugin.json name 必须为小写 kebab-case")

    desc = data.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("plugin.json description 不能为空")

    if expected_version is not None and data.get("version") != expected_version:
        errors.append(f"plugin.json 版本不匹配：期望 {expected_version}，实际 {data.get('version')}")

    logo = data.get("logo")
    if logo is not None:
        if not isinstance(logo, str) or not logo.strip():
            errors.append("plugin.json logo 必须为非空相对路径")
        elif "://" in logo or Path(logo).is_absolute() or ".." in Path(logo).parts:
            errors.append("plugin.json logo 必须为插件目录内的相对路径，禁止 URL 或绝对路径")
        elif Path(logo).suffix.lower() not in ALLOWED_LOGO_SUFFIXES:
            errors.append(f"plugin.json logo 扩展名不受支持: {logo}")
        elif not (plugin_dir / logo).is_file():
            errors.append(f"plugin.json logo 文件不存在: {logo}")

    prompts = data.get("suggestedPrompts")
    if prompts is not None:
        if not isinstance(prompts, list) or not (1 <= len(prompts) <= 3):
            errors.append("plugin.json suggestedPrompts 须为 1~3 条非空提示词")
        elif any(not isinstance(p, str) or not p.strip() for p in prompts):
            errors.append("plugin.json suggestedPrompts 不能包含空字符串")

    return errors


def codex_pairs(home: Path = HOME) -> list[tuple[Path, Path]]:
    dest = home / ".codex" / "skills" / "deck-art-director"
    return [
        (ROOT / "skills" / "deck-art-director" / "SKILL.md", dest / "SKILL.md"),
        (ROOT / "editions" / "codex" / "agents" / "openai.yaml", dest / "agents" / "openai.yaml"),
    ]


def agy_pairs(home: Path = HOME) -> list[tuple[Path, Path]]:
    dest = home / ".gemini" / "config" / "plugins" / "deck-art-director"
    agy_skill = ROOT / "editions" / "antigravity" / "skills" / "deck-art-director" / "SKILL.md"
    if not agy_skill.is_file():
        agy_skill = ROOT / "skills" / "deck-art-director" / "SKILL.md"
    pairs = [
        (ROOT / "editions" / "antigravity" / "plugin.json", dest / "plugin.json"),
        (ROOT / "editions" / "antigravity" / "assets" / "logo.svg", dest / "assets" / "logo.svg"),
        (agy_skill, dest / "skills" / "deck-art-director" / "SKILL.md"),
    ]
    agy_readme = ROOT / "editions" / "antigravity" / "README.md"
    if agy_readme.is_file():
        pairs.append((agy_readme, dest / "README.md"))
    return pairs


def install_codex(home: Path = HOME) -> dict:
    dest = home / ".codex" / "skills" / "deck-art-director"
    for src, dst in codex_pairs(home):
        copy_file(src, dst)
    return {"target": "codex", "dest": str(dest), "ok": True}


def install_antigravity(home: Path = HOME, cleanup_legacy: bool = True) -> dict:
    dest = home / ".gemini" / "config" / "plugins" / "deck-art-director"
    source_errors = validate_plugin_manifest(ROOT / "editions" / "antigravity")
    if source_errors:
        raise ValueError("Antigravity 插件清单校验失败: " + "; ".join(source_errors))
    for src, dst in agy_pairs(home):
        copy_file(src, dst)
    removed_legacy = False
    legacy = home / ".gemini" / "config" / "skills" / "deck-art-director"
    if cleanup_legacy and legacy.exists():
        shutil.rmtree(legacy)
        removed_legacy = True
    return {
        "target": "antigravity",
        "dest": str(dest),
        "removed_legacy_skill": removed_legacy,
        "ok": True,
    }


def install_dsh(home: Path = HOME) -> dict:
    dest = home / ".dsh" / "skills" / "deck-art-director"
    dest.mkdir(parents=True, exist_ok=True)
    rendered = render_dsh_skill_text()
    (dest / "SKILL.md").write_text(rendered, encoding="utf-8")
    return {"target": "dsh", "dest": str(dest), "ok": True}


def uninstall_target(target: str, home: Path = HOME) -> dict:
    if target == "codex":
        dest = home / ".codex" / "skills" / "deck-art-director"
    elif target == "dsh":
        dest = home / ".dsh" / "skills" / "deck-art-director"
    else:
        dest = home / ".gemini" / "config" / "plugins" / "deck-art-director"
    removed = False
    if dest.exists():
        shutil.rmtree(dest)
        removed = True
    return {"target": target, "dest": str(dest), "removed": removed}


def _find_mh() -> str | None:
    cli = shutil.which("mh")
    if cli:
        return cli
    env_mh = os.environ.get("MH_CLI_PATH", "").strip()
    if env_mh and Path(env_mh).is_file():
        return env_mh
    return None


def doctor(home: Path = HOME, target: str = "all") -> dict:
    missing_runtime = [rel for rel in REQUIRED_RUNTIME if not (ROOT / rel).is_file()]
    c_dest = home / ".codex" / "skills" / "deck-art-director"
    a_dest = home / ".gemini" / "config" / "plugins" / "deck-art-director"
    d_dest = home / ".dsh" / "skills" / "deck-art-director"
    legacy = home / ".gemini" / "config" / "skills" / "deck-art-director"

    codex_sync = all(files_equal(s, d) for s, d in codex_pairs(home))
    agy_sync = all(files_equal(s, d) for s, d in agy_pairs(home))
    manifest_errors = validate_plugin_manifest(a_dest) if a_dest.is_dir() else [f"插件目录不存在: {a_dest}"]
    legacy_clean = not legacy.exists()

    dsh_skill = d_dest / "SKILL.md"
    dsh_sync = dsh_skill.is_file() and dsh_skill.read_text(encoding="utf-8") == render_dsh_skill_text()

    agy_ok = agy_sync and not manifest_errors and legacy_clean
    checks = {
        "codex": {"path": str(c_dest), "in_sync": codex_sync, "ok": codex_sync},
        "antigravity": {
            "path": str(a_dest),
            "in_sync": agy_sync,
            "manifest_errors": manifest_errors,
            "legacy_loose_skill_clean": legacy_clean,
            "ok": agy_ok,
        },
        "dsh": {"path": str(d_dest), "in_sync": dsh_sync, "ok": dsh_sync},
        "runtime_ready": len(missing_runtime) == 0,
        "missing_runtime": missing_runtime,
        "shared_styles_ready": (PAD_ROOT / "styles").is_dir(),
        "shared_fonts_ready": (PAD_ROOT / "library" / "fonts" / "catalog.json").is_file(),
        "tools": {
            "node": shutil.which("node"),
            "ffmpeg": shutil.which("ffmpeg"),
            "mh": _find_mh(),
        },
    }
    target_checks = []
    if target in ("all", "codex"):
        target_checks.append(checks["codex"]["ok"])
    if target in ("all", "antigravity"):
        target_checks.append(checks["antigravity"]["ok"])
    if target == "dsh":
        target_checks.append(checks["dsh"]["ok"])
    checks["all_ok"] = all(
        [
            *target_checks,
            checks["runtime_ready"],
            checks["shared_styles_ready"],
            bool(checks["tools"]["node"]),
        ]
    )
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="安装、升级、卸载或检查 Deck Art Director 多宿主技能与插件")
    parser.add_argument("action", choices=["install", "upgrade", "doctor", "uninstall"], default="install", nargs="?")
    parser.add_argument("--target", choices=["all", "codex", "antigravity", "dsh"], default="all")
    args = parser.parse_args(argv)

    if args.action in ("install", "upgrade"):
        res = []
        if args.target in ("all", "codex"):
            res.append(install_codex())
        if args.target in ("all", "antigravity"):
            res.append(install_antigravity())
        if args.target == "dsh":
            res.append(install_dsh())
        d = doctor(target=args.target)
        print(json.dumps({"action": args.action, "installed": res, "doctor": d}, ensure_ascii=False, indent=2))
        return 0 if d["all_ok"] else 1

    if args.action == "uninstall":
        res = []
        if args.target in ("all", "codex"):
            res.append(uninstall_target("codex"))
        if args.target in ("all", "antigravity"):
            res.append(uninstall_target("antigravity"))
        if args.target == "dsh":
            res.append(uninstall_target("dsh"))
        print(json.dumps({"action": "uninstall", "results": res}, ensure_ascii=False, indent=2))
        return 0

    d = doctor(target=args.target)
    print(json.dumps(d, ensure_ascii=False, indent=2))
    return 0 if d["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
