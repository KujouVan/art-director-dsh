"""Dual-host plugin lifecycle manager for PPT Art Director (Codex Skill & Antigravity Plugin).

Supports:
  python -X utf8 scripts/install_skill.py install   --target codex|antigravity|all [--replace]
  python -X utf8 scripts/install_skill.py upgrade   --target codex|antigravity|all
  python -X utf8 scripts/install_skill.py doctor    --target codex|antigravity|all [--json]
  python -X utf8 scripts/install_skill.py uninstall --target codex|antigravity|all

Backward compatible with legacy flags:
  python -X utf8 scripts/install_skill.py --replace --all
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from version import VERSION

ALLOWED_PLUGIN_KEYS = {
    'name',
    'description',
    'logo',
    'suggestedPrompts',
    'displayName',
    'version',
    'author',
    'homepage',
    'repository',
    'disabled',
}
ALLOWED_LOGO_SUFFIXES = {'.png', '.svg', '.jpg', '.jpeg', '.webp'}
KEBAB_RE = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')

FORBIDDEN_IN_ANTIGRAVITY = (
    (r'\bimagegen\b', 'imagegen'),
    (r'\bimage_gen\b(?!\.py)', 'image_gen'),
    (r'codex\.exe', 'codex.exe'),
    (r'\.codex[/\\]skills', '.codex/skills'),
    (r'openai\.yaml', 'openai.yaml'),
    (r'\bawaiting_codex\b', 'awaiting_codex'),
)
FORBIDDEN_IN_CODEX = (
    (r'Nano Banana', 'Nano Banana'),
    (r'\bimage-generator\b(?!\.md)', 'image-generator'),
    (r'plugin\.json', 'plugin.json'),
    (r'\.gemini[/\\]config[/\\]plugins', '.gemini/config/plugins'),
)
SHARED_EXCLUDE_REL = {
    Path('SKILL.md'),
    Path('references/integration.md'),
    Path('agents/openai.yaml'),
    Path('workbench.json'),
}


def default_codex_dest(home=None):
    base = Path(home).expanduser().resolve() if home else Path.home().resolve()
    return base / '.codex/skills/ppt-art-director'


def default_antigravity_dest(home=None):
    base = Path(home).expanduser().resolve() if home else Path.home().resolve()
    return base / '.gemini/config/plugins/ppt-art-director'


def default_dsh_dest(home=None):
    base = Path(home).expanduser().resolve() if home else Path.home().resolve()
    return base / '.dsh/skills/ppt-art-director'


def default_dsh_ppt_master_dest(home=None):
    base = Path(home).expanduser().resolve() if home else Path.home().resolve()
    return base / '.dsh/skills/ppt-master'


def legacy_antigravity_skill_dest(home=None):
    base = Path(home).expanduser().resolve() if home else Path.home().resolve()
    return base / '.gemini/config/skills/ppt-art-director'


def find_ppt_master_source(explicit=None, home=None, plugin_dest=None):
    base = Path(home).expanduser().resolve() if home else Path.home().resolve()
    candidates = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_dir = os.environ.get('PAD_PPT_MASTER_DIR')
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    if plugin_dest:
        candidates.append(Path(plugin_dest) / 'skills/ppt-master')
    candidates.extend([
        ROOT / 'vendor/ppt-master',
        base / '.dsh/skills/ppt-master',
        base / '.agents/skills/ppt-master',
        base / '.gemini/config/plugins/ppt-art-director/skills/ppt-master',
        base / '.gemini/config/skills/ppt-master',
        base / '.codex/skills/ppt-master',
    ])
    for cand in candidates:
        resolved = cand.resolve()
        if (resolved / 'SKILL.md').is_file() and (resolved / 'scripts/attribution_guard.py').is_file():
            return resolved
    return None


def _iter_files(directory):
    if not directory.is_dir():
        return []
    return sorted(
        f for f in directory.rglob('*')
        if f.is_file() and '__pycache__' not in f.parts and f.suffix.lower() != '.pyc'
    )


def _collect_codex_file_map(repo_root=ROOT):
    shared_root = repo_root / 'skills/ppt-art-director'
    overlay_root = repo_root / 'editions/codex'
    mapping = {}
    for f in _iter_files(shared_root):
        rel = f.relative_to(shared_root)
        if rel == Path('workbench.json'):
            continue
        mapping[rel] = f
    if overlay_root.is_dir():
        for f in _iter_files(overlay_root):
            rel = f.relative_to(overlay_root)
            mapping[rel] = f
    return mapping


def _collect_antigravity_file_map(repo_root=ROOT):
    shared_root = repo_root / 'skills/ppt-art-director'
    overlay_root = repo_root / 'editions/antigravity'
    if not overlay_root.is_dir():
        raise FileNotFoundError(f'缺少 Antigravity 插件源码目录：{overlay_root}')
    mapping = {}
    for f in _iter_files(shared_root):
        rel = f.relative_to(shared_root)
        if rel in SHARED_EXCLUDE_REL or rel.parts[0] == 'agents':
            continue
        mapping[Path('skills/ppt-art-director') / rel] = f
    for f in _iter_files(overlay_root):
        rel = f.relative_to(overlay_root)
        mapping[rel] = f
    return mapping


def _collect_dsh_file_map(repo_root=ROOT):
    shared_root = repo_root / 'skills/ppt-art-director'
    overlay_root = repo_root / 'editions/dsh'
    if not overlay_root.is_dir():
        raise FileNotFoundError(f'缺少 DeepSeek Harness 技能源码目录：{overlay_root}')
    mapping = {}
    for f in _iter_files(shared_root):
        rel = f.relative_to(shared_root)
        if rel in SHARED_EXCLUDE_REL or rel.parts[0] == 'agents':
            continue
        mapping[rel] = f
    for f in _iter_files(overlay_root):
        rel = f.relative_to(overlay_root)
        mapping[rel] = f
    return mapping


def _copy_file_map(file_map, destination, replace=False, repo_root=ROOT):
    destination = Path(destination).expanduser().resolve()
    repo_root = Path(repo_root).resolve()
    if destination == repo_root or destination == (repo_root / 'skills/ppt-art-director').resolve():
        raise ValueError('安装目标不能是仓库源目录')
    conflicts = [
        rel
        for rel, src in file_map.items()
        if (destination / rel).exists() and (destination / rel).read_bytes() != src.read_bytes()
    ]
    if conflicts and not replace:
        raise ValueError('已安装版本不同；核对后请使用 upgrade 或加 --replace 更新对应文件')
    copied = 0
    for rel, src in file_map.items():
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != src.read_bytes():
            shutil.copy2(src, target)
            copied += 1
    return copied


def sync_ppt_master(source, destination):
    source = Path(source).expanduser().resolve()
    destination = Path(destination).expanduser().resolve()
    if not (source / 'SKILL.md').is_file():
        raise FileNotFoundError(f'PPT Master 源目录无效：{source}')
    copied = 0
    if source != destination:
        destination.mkdir(parents=True, exist_ok=True)
        for src in _iter_files(source):
            rel = src.relative_to(source)
            dst = destination / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            need_copy = not dst.exists()
            if not need_copy:
                s_stat, d_stat = src.stat(), dst.stat()
                if s_stat.st_size != d_stat.st_size or int(s_stat.st_mtime) != int(d_stat.st_mtime):
                    need_copy = True
            if need_copy:
                shutil.copy2(src, dst)
                copied += 1
    verify_ppt_master_integrity(destination)
    return {'source': str(source), 'destination': str(destination), 'copied_files': copied}


def verify_ppt_master_integrity(pm_dir):
    pm_dir = Path(pm_dir).resolve()
    guard = pm_dir / 'scripts/attribution_guard.py'
    if not guard.is_file():
        raise RuntimeError(f'缺少 attribution_guard.py：{guard}')
    proc = subprocess.run(
        [sys.executable, '-X', 'utf8', str(guard)],
        cwd=pm_dir,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=60,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or '').strip()
        raise RuntimeError(f'PPT Master attribution_guard 校验失败 (exit={proc.returncode})：{detail}')
    return True


def validate_plugin_manifest(plugin_dir, expected_version=VERSION):
    plugin_dir = Path(plugin_dir).resolve()
    manifest_path = plugin_dir / 'plugin.json'
    errors = []
    if not manifest_path.is_file():
        return ['缺少 plugin.json']
    try:
        data = json.loads(manifest_path.read_text(encoding='utf-8'))
    except Exception as exc:
        return [f'plugin.json 解析失败：{exc}']
    if not isinstance(data, dict):
        return ['plugin.json 顶层必须是 JSON 对象']
    unknown = sorted(set(data.keys()) - ALLOWED_PLUGIN_KEYS)
    if unknown:
        errors.append(f'plugin.json 包含未定义顶层字段：{", ".join(unknown)}')
    name = data.get('name', '')
    if not isinstance(name, str) or not KEBAB_RE.match(name):
        errors.append('plugin.json 的 name 必须为 kebab-case 字符串')
    if expected_version and data.get('version') != expected_version:
        errors.append(f'plugin.json 版本 ({data.get("version")}) 与底座 ({expected_version}) 不一致')
    logo = data.get('logo')
    if logo is not None:
        if not isinstance(logo, str) or '://' in logo or Path(logo).is_absolute():
            errors.append('plugin.json 的 logo 必须是相对路径')
        else:
            logo_path = (plugin_dir / logo).resolve()
            if logo_path.suffix.lower() not in ALLOWED_LOGO_SUFFIXES:
                errors.append(f'plugin.json 的 logo 扩展名不支持：{logo}')
            elif not logo_path.is_file() or not logo_path.is_relative_to(plugin_dir):
                errors.append(f'plugin.json 的 logo 文件不存在：{logo}')
    prompts = data.get('suggestedPrompts')
    if prompts is not None:
        if not isinstance(prompts, list) or len(prompts) > 3 or not all(isinstance(p, str) and p.strip() for p in prompts):
            errors.append('plugin.json 的 suggestedPrompts 必须是 1~3 条非空字符串数组')
    return errors


def _write_workbench_json(skill_dir, edition, repo_root=ROOT, url='http://127.0.0.1:8765/'):
    payload = {
        'root': str(Path(repo_root).resolve()),
        'url': url,
        'edition': edition,
        'version': VERSION,
    }
    (Path(skill_dir) / 'workbench.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return payload


def install_codex(destination=None, replace=False, repo_root=ROOT, home=None, url='http://127.0.0.1:8765/'):
    dest = Path(destination).expanduser().resolve() if destination else default_codex_dest(home)
    file_map = _collect_codex_file_map(repo_root)
    copied = _copy_file_map(file_map, dest, replace=replace, repo_root=repo_root)
    meta = _write_workbench_json(dest, 'codex', repo_root=repo_root, url=url)
    return {'edition': 'codex', 'destination': str(dest), 'copied_files': copied, 'workbench': meta}


def install_antigravity(
    destination=None,
    replace=False,
    repo_root=ROOT,
    home=None,
    url='http://127.0.0.1:8765/',
    ppt_master_source=None,
    skip_ppt_master=False,
    cleanup_legacy=True,
):
    dest = Path(destination).expanduser().resolve() if destination else default_antigravity_dest(home)
    file_map = _collect_antigravity_file_map(repo_root)
    copied = _copy_file_map(file_map, dest, replace=replace, repo_root=repo_root)
    skill_dir = dest / 'skills/ppt-art-director'
    meta = _write_workbench_json(skill_dir, 'antigravity', repo_root=repo_root, url=url)

    # Ensure Codex-only agent file never lingers inside Antigravity plugin
    stale_openai = skill_dir / 'agents/openai.yaml'
    if stale_openai.exists():
        stale_openai.unlink()

    manifest_errors = validate_plugin_manifest(dest, expected_version=VERSION)
    if manifest_errors:
        raise ValueError('Antigravity plugin.json 校验失败：' + '; '.join(manifest_errors))

    pm_result = None
    if not skip_ppt_master:
        src_pm = find_ppt_master_source(explicit=ppt_master_source, home=home, plugin_dest=dest)
        if not src_pm:
            raise FileNotFoundError('未找到 PPT Master 源目录，请通过 --ppt-master-source 或 PAD_PPT_MASTER_DIR 指定')
        pm_result = sync_ppt_master(src_pm, dest / 'skills/ppt-master')

    legacy_removed = None
    if cleanup_legacy:
        legacy = legacy_antigravity_skill_dest(home)
        if legacy.exists() and legacy.resolve() != dest and legacy.resolve() != Path(repo_root).resolve():
            shutil.rmtree(legacy)
            legacy_removed = str(legacy)

    return {
        'edition': 'antigravity',
        'destination': str(dest),
        'copied_files': copied,
        'workbench': meta,
        'ppt_master': pm_result,
        'legacy_removed': legacy_removed,
    }


def install_dsh(
    destination=None,
    replace=False,
    repo_root=ROOT,
    home=None,
    url='http://127.0.0.1:8765/',
    ppt_master_source=None,
    skip_ppt_master=False,
):
    dest = Path(destination).expanduser().resolve() if destination else default_dsh_dest(home)
    file_map = _collect_dsh_file_map(repo_root)
    copied = _copy_file_map(file_map, dest, replace=replace, repo_root=repo_root)
    meta = _write_workbench_json(dest, 'dsh', repo_root=repo_root, url=url)
    pm_result = None
    if not skip_ppt_master:
        src_pm = find_ppt_master_source(explicit=ppt_master_source, home=home)
        if not src_pm:
            raise FileNotFoundError('未找到 PPT Master 源目录，请检查 vendor/ppt-master 或通过 --ppt-master-source 指定')
        pm_dest = dest.parent / 'ppt-master'
        pm_result = sync_ppt_master(src_pm, pm_dest)
    return {
        'edition': 'dsh',
        'destination': str(dest),
        'copied_files': copied,
        'workbench': meta,
        'ppt_master': pm_result,
    }


def install(destination, replace=False):
    """Legacy entrypoint kept compatible with older callers."""
    dest = Path(destination).expanduser().resolve()
    if '.gemini' in dest.parts and 'plugins' in dest.parts:
        install_antigravity(destination=dest, replace=replace)
        return dest
    install_codex(destination=dest, replace=replace)
    return dest


def uninstall_target(target, destination=None, repo_root=ROOT, home=None):
    repo_resolved = Path(repo_root).resolve()
    if target == 'codex':
        dest = Path(destination).expanduser().resolve() if destination else default_codex_dest(home)
    elif target == 'antigravity':
        dest = Path(destination).expanduser().resolve() if destination else default_antigravity_dest(home)
    elif target == 'dsh':
        dest = Path(destination).expanduser().resolve() if destination else default_dsh_dest(home)
    else:
        raise ValueError(f'未知目标：{target}')
    if dest == repo_resolved or repo_resolved.is_relative_to(dest) or dest.is_relative_to(repo_resolved):
        raise ValueError(f'拒绝卸载仓库目录：{dest}')
    removed = False
    if dest.exists():
        shutil.rmtree(dest)
        removed = True
    if target == 'dsh' and destination is None:
        pm_dest = default_dsh_ppt_master_dest(home)
        if pm_dest.exists() and not pm_dest.is_relative_to(repo_resolved):
            shutil.rmtree(pm_dest)
    return {'edition': target, 'destination': str(dest), 'removed': removed}


def _check_cross_host_leakage(skill_dir, forbidden_patterns):
    leaks = []
    for rel in ('SKILL.md', 'references/integration.md'):
        path = Path(skill_dir) / rel
        if not path.is_file():
            leaks.append(f'缺少文件：{rel}')
            continue
        text = path.read_text(encoding='utf-8', errors='replace')
        for pattern, label in forbidden_patterns:
            if re.search(pattern, text):
                leaks.append(f'{rel} 包含跨宿主禁用关键词：{label}')
    return leaks


def doctor_target(target, destination=None, repo_root=ROOT, home=None, skip_env=False):
    repo_resolved = Path(repo_root).resolve()
    issues = []
    warnings = []
    info = {'edition': target, 'expected_version': VERSION}

    if target == 'codex':
        dest = Path(destination).expanduser().resolve() if destination else default_codex_dest(home)
        skill_dir = dest
        info['destination'] = str(dest)
        if not dest.is_dir():
            issues.append(f'Codex 版未安装：{dest}')
        else:
            wb_path = skill_dir / 'workbench.json'
            if not wb_path.is_file():
                issues.append('缺少 workbench.json')
            else:
                wb = json.loads(wb_path.read_text(encoding='utf-8'))
                info['workbench'] = wb
                if Path(wb.get('root', '')).resolve() != repo_resolved:
                    issues.append(f'workbench.json root ({wb.get("root")}) 指向非当前底座 ({repo_resolved})')
                if wb.get('edition') != 'codex':
                    issues.append(f'workbench.json edition 应为 codex，当前为 {wb.get("edition")}')
                if wb.get('version') != VERSION:
                    issues.append(f'版本漂移：已装 {wb.get("version")} != 底座 {VERSION}')
            issues.extend(_check_cross_host_leakage(skill_dir, FORBIDDEN_IN_CODEX))
            pm_dir = (Path(home).expanduser().resolve() if home else Path.home().resolve()) / '.codex/skills/ppt-master'
            if (pm_dir / 'SKILL.md').is_file():
                info['ppt_master'] = str(pm_dir)
                try:
                    verify_ppt_master_integrity(pm_dir)
                except Exception as exc:
                    issues.append(str(exc))
            else:
                issues.append(f'Codex 侧缺少 ppt-master：{pm_dir}')

    elif target == 'antigravity':
        dest = Path(destination).expanduser().resolve() if destination else default_antigravity_dest(home)
        skill_dir = dest / 'skills/ppt-art-director'
        info['destination'] = str(dest)
        if not dest.is_dir():
            issues.append(f'Antigravity Plugin 未安装：{dest}')
        else:
            issues.extend(validate_plugin_manifest(dest, expected_version=VERSION))
            wb_path = skill_dir / 'workbench.json'
            if not wb_path.is_file():
                issues.append('缺少 skills/ppt-art-director/workbench.json')
            else:
                wb = json.loads(wb_path.read_text(encoding='utf-8'))
                info['workbench'] = wb
                if Path(wb.get('root', '')).resolve() != repo_resolved:
                    issues.append(f'workbench.json root ({wb.get("root")}) 指向非当前底座 ({repo_resolved})')
                if wb.get('edition') != 'antigravity':
                    issues.append(f'workbench.json edition 应为 antigravity，当前为 {wb.get("edition")}')
                if wb.get('version') != VERSION:
                    issues.append(f'版本漂移：已装 {wb.get("version")} != 底座 {VERSION}')
            if (skill_dir / 'agents/openai.yaml').exists():
                issues.append('Antigravity Plugin 不应包含 Codex 专属 agents/openai.yaml')
            issues.extend(_check_cross_host_leakage(skill_dir, FORBIDDEN_IN_ANTIGRAVITY))
            pm_dir = dest / 'skills/ppt-master'
            if (pm_dir / 'SKILL.md').is_file():
                info['ppt_master'] = str(pm_dir)
                try:
                    verify_ppt_master_integrity(pm_dir)
                except Exception as exc:
                    issues.append(str(exc))
            else:
                issues.append(f'Antigravity Plugin 缺少内置 ppt-master：{pm_dir}')

        legacy = legacy_antigravity_skill_dest(home)
        if legacy.exists():
            issues.append(f'检测到旧散装 Skill 冲突目录（请运行 upgrade 清理）：{legacy}')
    elif target == 'dsh':
        dest = Path(destination).expanduser().resolve() if destination else default_dsh_dest(home)
        skill_dir = dest
        info['destination'] = str(dest)
        if not dest.is_dir():
            issues.append(f'DeepSeek Harness 版未安装：{dest}')
        else:
            wb_path = skill_dir / 'workbench.json'
            if not wb_path.is_file():
                issues.append('缺少 workbench.json')
            else:
                wb = json.loads(wb_path.read_text(encoding='utf-8'))
                info['workbench'] = wb
                if Path(wb.get('root', '')).resolve() != repo_resolved:
                    issues.append(f'workbench.json root ({wb.get("root")}) 指向非当前底座 ({repo_resolved})')
                if wb.get('edition') != 'dsh':
                    issues.append(f'workbench.json edition 应为 dsh，当前为 {wb.get("edition")}')
                if wb.get('version') != VERSION:
                    issues.append(f'版本漂移：已装 {wb.get("version")} != 底座 {VERSION}')
            if not (skill_dir / 'SKILL.md').is_file():
                issues.append('缺少 SKILL.md')
            pm_dir = dest.parent / 'ppt-master'
            if (pm_dir / 'SKILL.md').is_file():
                info['ppt_master'] = str(pm_dir)
                try:
                    verify_ppt_master_integrity(pm_dir)
                except Exception as exc:
                    issues.append(str(exc))
            else:
                issues.append(f'DSH 技能目录缺少 ppt-master：{pm_dir}')
    else:
        raise ValueError(f'未知目标：{target}')

    if not skip_env:
        env_script = repo_resolved / 'scripts/check_environment.py'
        if env_script.is_file():
            proc = subprocess.run(
                [sys.executable, '-X', 'utf8', str(env_script)],
                cwd=repo_resolved,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=30,
            )
            info['environment_check_exit'] = proc.returncode
            if proc.returncode != 0:
                output_text = (proc.stdout + '\n' + proc.stderr).strip()
                # Port already in use means workbench is already running — treat as warning, not failure
                if '服务端口无效或已占用' in output_text and output_text.count(' - ') == 1:
                    warnings.append('工作台 8765 端口已在运行中（正常在线）')
                else:
                    issues.append('环境自检未通过：' + output_text)

    info['ok'] = not issues
    info['issues'] = issues
    info['warnings'] = warnings
    return info


def _parse_args(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    action = 'install'
    if raw and raw[0] in ('install', 'upgrade', 'doctor', 'uninstall'):
        action = raw.pop(0)

    parser = argparse.ArgumentParser(description='PPT Art Director 多宿主插件管理器')
    parser.add_argument('--target', choices=['codex', 'antigravity', 'dsh', 'all'], default='')
    parser.add_argument('--all', action='store_true', help='等价于 --target all（兼容旧参数）')
    parser.add_argument('--replace', action='store_true', help='允许覆盖已安装的不同文件')
    parser.add_argument('--destination', default='', help='自定义目标目录（仅单目标生效）')
    parser.add_argument('--ppt-master-source', default='', help='显式指定 ppt-master 源目录')
    parser.add_argument('--skip-ppt-master', action='store_true', help='跳过同步 ppt-master（仅用于快速测试）')
    parser.add_argument('--no-cleanup-legacy', action='store_true', help='安装 Antigravity 版时不自动删除旧散装 Skill')
    parser.add_argument('--skip-env', action='store_true', help='doctor 时跳过宿主机环境自检')
    parser.add_argument('--json', action='store_true', help='以 JSON 格式输出结果')
    args = parser.parse_args(raw)
    args.action = action
    if not args.target:
        args.target = 'all' if args.all else 'codex'
    return args


def main(argv=None):
    args = _parse_args(argv)
    targets = ['codex', 'antigravity'] if args.target == 'all' else [args.target]
    if args.destination and len(targets) > 1:
        raise ValueError('--destination 不能与 --target all 同时使用')

    results = []
    for target in targets:
        dest = args.destination or None
        if args.action in ('install', 'upgrade'):
            replace = args.replace or (args.action == 'upgrade')
            if target == 'codex':
                results.append(install_codex(destination=dest, replace=replace))
            elif target == 'dsh':
                results.append(install_dsh(
                    destination=dest,
                    replace=replace,
                    ppt_master_source=args.ppt_master_source or None,
                    skip_ppt_master=args.skip_ppt_master,
                ))
            else:
                results.append(install_antigravity(
                    destination=dest,
                    replace=replace,
                    ppt_master_source=args.ppt_master_source or None,
                    skip_ppt_master=args.skip_ppt_master,
                    cleanup_legacy=not args.no_cleanup_legacy,
                ))
        elif args.action == 'uninstall':
            results.append(uninstall_target(target, destination=dest))
        elif args.action == 'doctor':
            results.append(doctor_target(target, destination=dest, skip_env=args.skip_env))

    if args.json:
        print(json.dumps({'action': args.action, 'version': VERSION, 'results': results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if args.action == 'doctor':
                mark = 'OK' if r['ok'] else 'FAIL'
                print(f"[{mark}] {r['edition']} -> {r['destination']}")
                for w in r.get('warnings', []):
                    print(f"  WARN: {w}")
                for issue in r.get('issues', []):
                    print(f"  FAIL: {issue}")
            elif args.action == 'uninstall':
                state = '已卸载' if r['removed'] else '未安装（跳过）'
                print(f"{r['edition']}: {state} ({r['destination']})")
            else:
                extra = f" | 清理旧散装: {r['legacy_removed']}" if r.get('legacy_removed') else ''
                print(f"{r['edition']} ({VERSION}) -> {r['destination']} (更新 {r['copied_files']} 文件){extra}")

    if args.action == 'doctor' and any(not r['ok'] for r in results):
        sys.exit(1)


if __name__ == '__main__':
    main()
