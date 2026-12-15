"""Chat-first remote controller for PPT Art Director Workbench.
Supports both Codex background execution and host-direct session pipelines
(e.g., Antigravity with built-in Nano Banana) over localhost HTTP.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp'}


def _load_workbench_meta():
    skill_dir = Path(__file__).resolve().parents[1]
    cfg = skill_dir / 'workbench.json'
    if cfg.is_file():
        info = json.loads(cfg.read_text(encoding='utf-8'))
        return {
            'root': Path(info['root']).resolve(),
            'url': info['url'].rstrip('/') + '/',
            'edition': (info.get('edition') or '').strip() or None,
            'version': (info.get('version') or '').strip() or None,
        }
    repo_root = skill_dir.parents[1]
    if (repo_root / 'app.py').is_file():
        return {
            'root': repo_root.resolve(),
            'url': 'http://127.0.0.1:8765/',
            'edition': None,
            'version': None,
        }
    raise RuntimeError('未找到 workbench.json，请先在工作台目录运行 python -X utf8 scripts/install_skill.py upgrade --target all')


def _load_workbench_config():
    meta = _load_workbench_meta()
    return meta['root'], meta['url']


def _default_host(meta):
    return meta.get('edition') or 'antigravity'


def _default_engine(host):
    return 'nano-banana' if host == 'antigravity' else 'gpt-image'


def _http(url, path, data=None, timeout=60):
    body = json.dumps(data, ensure_ascii=False).encode('utf-8') if data is not None else None
    headers = {'Content-Type': 'application/json; charset=utf-8'} if body is not None else {}
    req = Request(url + path.lstrip('/'), data=body, headers=headers, method='POST' if body is not None else 'GET')
    try:
        with urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode('utf-8', errors='replace')).get('error', str(exc))
        except Exception:
            detail = str(exc)
        raise RuntimeError(detail) from None


def _check_version_drift(meta, live_version):
    installed = meta.get('version')
    edition = meta.get('edition') or 'all'
    mismatch = bool(installed and live_version and installed != live_version)
    if mismatch:
        print(
            f'[版本提示] 已安装的 {edition} 版插件 ({installed}) 与工作台底座 ({live_version}) 不一致，'
            f'建议运行：python -X utf8 "{meta["root"] / "scripts/install_skill.py"}" upgrade --target {edition}',
            file=sys.stderr,
        )
    return mismatch


def ensure_server(reclaim=False):
    meta = _load_workbench_meta()
    expected_root, url = meta['root'], meta['url']
    if not (expected_root / 'app.py').is_file():
        raise RuntimeError(f'工作台主目录不存在或缺少 app.py：{expected_root}')

    def probe():
        try:
            ver = _http(url, '/api/version', timeout=3)
            live_root = ver.get('root')
            if not live_root:
                st = _http(url, '/api/state', timeout=5)
                live_root = st.get('root')
            return ver, (Path(live_root).resolve() if live_root else None)
        except (URLError, OSError, RuntimeError, ValueError):
            return None, None

    ver, live_root = probe()
    if ver is not None:
        if live_root == expected_root:
            mismatch = _check_version_drift(meta, ver.get('version'))
            return {
                'status': 'online',
                'root': str(expected_root),
                'url': url,
                'version': ver.get('version'),
                'edition': meta.get('edition'),
                'installed_version': meta.get('version'),
                'version_mismatch': mismatch,
            }
        if not reclaim:
            raise RuntimeError(
                f'端口冲突：当前 {url} 运行的是另一目录 ({live_root})，而非主工作台 ({expected_root})。'
                f'可传 --reclaim 切回主工作台。'
            )
        port = url.split(':')[-1].rstrip('/')
        ps = (
            f"$conns = Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue; "
            "foreach ($c in $conns) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True, timeout=15)
        time.sleep(0.8)

    subprocess.run([sys.executable, '-X', 'utf8', str(expected_root / 'scripts/check_environment.py')], cwd=expected_root, check=True)
    log_out = open(expected_root / 'server.log', 'ab')
    log_err = open(expected_root / 'server-error.log', 'ab')
    subprocess.Popen(
        [sys.executable, '-X', 'utf8', str(expected_root / 'app.py')],
        cwd=expected_root,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        stdin=subprocess.DEVNULL,
        stdout=log_out,
        stderr=log_err,
    )
    for _ in range(30):
        ver, live_root = probe()
        if ver is not None and live_root == expected_root:
            mismatch = _check_version_drift(meta, ver.get('version'))
            return {
                'status': 'started',
                'root': str(expected_root),
                'url': url,
                'version': ver.get('version'),
                'edition': meta.get('edition'),
                'installed_version': meta.get('version'),
                'version_mismatch': mismatch,
            }
        time.sleep(0.5)
    raise RuntimeError('主工作台启动超时，请检查 server-error.log')


def _wait_project(url, pid, target_terminal=True, poll_sec=4, timeout_sec=2400):
    t0 = time.time()
    last_line = ''
    while time.time() - t0 < timeout_sec:
        prog = _http(url, '/api/progress', timeout=15)
        proj = next((p for p in prog['projects'] if p['id'] == pid), None)
        if not proj:
            raise RuntimeError(f'项目不存在：{pid}')
        st = proj['status']
        if st not in ('analyzing', 'running'):
            return proj
        try:
            log = _http(url, f'/api/job-log/{pid}', timeout=10)
            lines = [ln.strip() for ln in (log.get('tail') or '').splitlines() if ln.strip()]
            cur_line = lines[-1][:120] if lines else ''
            if cur_line and cur_line != last_line:
                print(f'[{int(time.time() - t0)}s] {st}: {cur_line}', file=sys.stderr, flush=True)
                last_line = cur_line
        except Exception:
            pass
        time.sleep(poll_sec)
    raise RuntimeError(f'等待项目 {pid} 超时（>{timeout_sec}s）')


def _stage_into_project_subdir(src_path, target_dir, allowed_suffixes, target_name=''):
    src = Path(src_path).expanduser().resolve(strict=True)
    if not src.is_file():
        raise RuntimeError(f'文件不存在：{src}')
    if src.suffix.lower() not in allowed_suffixes:
        raise RuntimeError(f'不支持的文件格式：{src.suffix}（允许：{", ".join(sorted(allowed_suffixes))}）')
    target_dir = target_dir.resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    name = Path(target_name).name if target_name else src.name
    if not name or Path(name).suffix.lower() not in allowed_suffixes:
        raise RuntimeError(f'目标文件名无效：{name}')
    dest = (target_dir / name).resolve()
    if dest.parent != target_dir:
        raise RuntimeError('目标文件名不能包含路径分隔符')
    if src != dest:
        shutil.copy2(src, dest)
    return dest


def _resolve_cover_id(cur, cover_arg):
    if cover_arg != 'first':
        return cover_arg
    matching = [c for c in cur.get('covers', []) if c.get('style_id') == cur.get('style_id')]
    if not matching:
        raise RuntimeError('当前风格下没有可用封面候选')
    return matching[-1]['id']


def build_parser():
    parser = argparse.ArgumentParser(description='PPT Art Director 聊天端遥控器（支持 Codex 后台与宿主直驱）')
    parser.add_argument('--reclaim', action='store_true', help='若端口被旧目录实例占用则自动切回主工作台')
    sub = parser.add_subparsers(dest='cmd', required=True)

    sub.add_parser('ensure', help='确保主工作台服务在线并校验目录与版本')
    sub.add_parser('styles', help='列出所有可用视觉风格')
    sub.add_parser('projects', help='列出所有已有项目')

    st_p = sub.add_parser('status', help='查询项目状态与实时日志')
    st_p.add_argument('project')

    imp_p = sub.add_parser('import', help='导入本机 PPTX 并等待原稿渲染完成')
    imp_p.add_argument('pptx', help='PPTX 文件路径')
    imp_p.add_argument('--style', default='', help='初始风格 ID（可选）')
    imp_p.add_argument('--strategy', default='native', choices=['static', 'native', 'hybrid', 'comfyui_first'])
    imp_p.add_argument('--reuse', action='store_true', help='若相同 SHA256 原稿已存在则直接复用')

    # Codex background workflow commands (kept backward compatible)
    cov_p = sub.add_parser('cover', help='保存设计选项并由后台执行器生成封面候选')
    cov_p.add_argument('project')
    cov_p.add_argument('--mode', default='manual', choices=['manual', 'ai'])
    cov_p.add_argument('--style', default='', help='风格 ID')
    cov_p.add_argument('--count', type=int, default=1, choices=[1, 3])
    cov_p.add_argument('--strategy', default='', choices=['', 'static', 'native', 'hybrid', 'comfyui_first'])
    cov_p.add_argument('--title-font', default='')
    cov_p.add_argument('--body-font', default='')
    cov_p.add_argument('--notes', default='')
    cov_p.add_argument('--wait', action='store_true', help='等待后台封面生成完成并返回图片路径')

    dck_p = sub.add_parser('deck', help='确认封面并触发后台整套重设计、宿主机渲染与自动视觉复核')
    dck_p.add_argument('project')
    dck_p.add_argument('--cover', required=True, help='封面候选 ID（仅有一张候选且用户已明确同意时可填 first）')
    dck_p.add_argument('--wait', action='store_true', help='等待整套导出与宿主机视觉复核全部完成')

    rev_p = sub.add_parser('revise', help='触发后台局部修改指定页面或内容')
    rev_p.add_argument('project')
    rev_p.add_argument('--instruction', required=True, help='修改说明，如：第 2 页去掉多余分割线')
    rev_p.add_argument('--wait', action='store_true')

    rsm_p = sub.add_parser('resume', help='本机续验已有导出 PPTX')
    rsm_p.add_argument('project')
    rsm_p.add_argument('--file', default='')

    del_p = sub.add_parser('deliver', help='导出干净白名单交付包 delivery.zip 及成品 PPTX')
    del_p.add_argument('project')
    del_p.add_argument('--copy-to', default='', help='可选：将成品 PPTX 与 delivery.zip 额外复制到指定目录')

    # Host-direct session pipeline commands (Antigravity / any host agent, no codex.exe required)
    prep_p = sub.add_parser('prepare', help='宿主直驱：保存设计选项并创建任务包（支持优化轮次配置与圈选修订）')
    prep_p.add_argument('project')
    prep_p.add_argument('--stage', default='cover', choices=['cover', 'deck', 'revision', 'motion'])
    prep_p.add_argument('--mode', default='', choices=['', 'manual', 'ai'])
    prep_p.add_argument('--style', default='', help='风格 ID')
    prep_p.add_argument('--count', type=int, default=1, choices=[1, 2, 3, 4])
    prep_p.add_argument('--strategy', default='', choices=['', 'static', 'native', 'hybrid', 'comfyui_first'])
    prep_p.add_argument('--title-font', default='')
    prep_p.add_argument('--body-font', default='')
    prep_p.add_argument('--notes', default='')
    prep_p.add_argument('--instruction', default='')
    prep_p.add_argument('--optimize-rounds', type=int, choices=[0, 1, 2, 3], default=None, help='自动自检优化最大轮次 (0~3)')
    prep_p.add_argument('--target-score', type=int, default=None, help='达标早停分数 (70~98)')
    prep_p.add_argument('--force-all-rounds', action='store_true', help='强制跑满设定优化轮次')
    prep_p.add_argument('--no-repair-regen', action='store_true', help='返修轮次禁止重绘底图，仅调排版与原生元素')
    prep_p.add_argument('--base-version', default='', help='局部修订基准历史版本 ID')
    prep_p.add_argument('--pages', default='', help='局部修订目标页码，逗号分隔如 2,3')
    prep_p.add_argument('--op-type', default='auto', choices=['auto', 'overlay_native', 'edit_image', 'replace_bg', 'restructure'])
    prep_p.add_argument('--region', action='append', default=[], help='归一化圈选区域 page:x,y,w,h（可重复传多个）')
    prep_p.add_argument('--screenshot', default='', help='用户附带的聊天参考截图路径')
    prep_p.add_argument('--host', default='', help='执行宿主标识，如 antigravity / codex')

    rcov_p = sub.add_parser('register-cover', help='宿主直驱：复制并登记已生成的封面 PNG 到工作台')
    rcov_p.add_argument('project')
    rcov_p.add_argument('image', help='封面图片路径（PNG/JPG/WebP）')
    rcov_p.add_argument('--provenance', required=True, help='封面方案与生成说明')
    rcov_p.add_argument('--filename', default='', help='可选：存入 covers/ 时的文件名')
    rcov_p.add_argument('--host', default='', help='产出宿主，如 antigravity / codex')
    rcov_p.add_argument('--engine', default='', help='生图引擎，如 nano-banana / gpt-image')

    scov_p = sub.add_parser('select-cover', help='宿主直驱：确认封面并创建整套 deck 任务包')
    scov_p.add_argument('project')
    scov_p.add_argument('--cover', required=True, help='封面候选 ID 或 first')
    scov_p.add_argument('--no-run', action='store_true', help='仅创建 deck 任务包，不拉起后台执行器')
    scov_p.add_argument('--auto-run', action='store_true', help='显式允许按项目 executor_mode 自动拉起后台执行器')
    scov_p.add_argument('--host', default='', help='执行宿主标识')

    sout_p = sub.add_parser('submit-output', help='宿主直驱：提交导出 PPTX，自动执行 <a:ea> 修复、PowerPoint 实渲染与裁判辅助图生成')
    sout_p.add_argument('project')
    sout_p.add_argument('pptx', help='导出的 PPTX 文件路径')
    sout_p.add_argument('--filename', default='', help='可选：存入 output/ 时的文件名')
    sout_p.add_argument('--host', default='', help='产出宿主，如 antigravity / codex')
    sout_p.add_argument('--engine', default='', help='生图引擎，如 nano-banana / gpt-image')

    sscore_p = sub.add_parser('submit-score', help='宿主直驱：提交本轮 5 维扣分自检表并获取继续修/早停/保优回滚决策')
    sscore_p.add_argument('project')
    sscore_p.add_argument('--score-file', required=True, help='包含 scorecard 的 JSON 文件路径')
    sscore_p.add_argument('--file', default='', help='可选：目标输出 PPTX 文件名')
    sscore_p.add_argument('--host', default='', help='评分宿主标识')
    sscore_p.add_argument('--engine', default='', help='生图引擎标识')

    srev_p = sub.add_parser('submit-review', help='宿主直驱：提交逐页 visual-review.json 证据并完成核验结单')
    srev_p.add_argument('project')
    srev_p.add_argument('--review-file', required=True, help='visual-review.json 路径')
    srev_p.add_argument('--file', default='', help='可选：目标输出 PPTX 文件名')
    srev_p.add_argument('--host', default='', help='复核宿主标识')
    srev_p.add_argument('--engine', default='', help='生图引擎标识')

    ver_p = sub.add_parser('versions', help='列出项目全部历史轮次与修订版本（含得分与最优标记）')
    ver_p.add_argument('project')

    sver_p = sub.add_parser('select-version', help='切换项目的当前采用稿到任意历史版本')
    sver_p.add_argument('project')
    sver_p.add_argument('--version', required=True, help='历史版本 ID')

    ssave_p = sub.add_parser('style-save', help='宿主直驱：回写提炼或编辑后的 style.yaml 到工作台')
    ssave_p.add_argument('style', help='风格 ID')
    ssave_p.add_argument('--yaml-file', required=True, help='style.yaml 文件路径')
    ssave_p.add_argument('--create', action='store_true', help='作为全新风格创建')

    tsave_p = sub.add_parser('tags-save', help='宿主直驱：回写单张参考图的视觉标注结果')
    tsave_p.add_argument('style', help='风格 ID')
    tsave_p.add_argument('file', help='参考图相对路径（如 references/xxx.png）')
    tsave_p.add_argument('--tags-file', required=True, help='包含 page_type/features/composition/notes 的 JSON 路径')

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    meta = _load_workbench_meta()
    srv = ensure_server(reclaim=args.reclaim or True)
    root = Path(srv['root'])
    url = srv['url']

    if args.cmd == 'ensure':
        print(json.dumps({**srv, 'workbench_ui': url + '#projects'}, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'styles':
        state = _http(url, '/api/state')
        out = [{'id': s['id'], 'name': s['name'], 'description': s.get('description', ''), 'refs': len(s.get('references', []))} for s in state['styles']]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'projects':
        prog = _http(url, '/api/progress')
        out = [
            {
                'id': p['id'],
                'name': p['name'],
                'status': p['status'],
                'pages': p.get('pages', 0),
                'style_id': p.get('style_id'),
                'output': p.get('output'),
                'last_host': p.get('last_host'),
                'last_image_engine': p.get('last_image_engine'),
            }
            for p in prog['projects']
        ]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'status':
        prog = _http(url, '/api/progress')
        proj = next((p for p in prog['projects'] if p['id'] == args.project), None)
        if not proj:
            raise RuntimeError(f'项目不存在：{args.project}')
        log = _http(url, f'/api/job-log/{args.project}')
        print(json.dumps({
            'project': proj.get('id'),
            'status': proj.get('status'),
            'active_job': proj.get('active_job'),
            'error': proj.get('error'),
            'output': proj.get('output'),
            'last_host': proj.get('last_host'),
            'last_image_engine': proj.get('last_image_engine'),
            'covers': proj.get('covers', []),
            'log': log,
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'import':
        src = str(Path(args.pptx).expanduser().resolve(strict=True))
        created = _http(url, '/api/import-local', {'path': src, 'style': args.style, 'motion_strategy': args.strategy, 'reuse': args.reuse})
        proj = _wait_project(url, created['id'], poll_sec=2, timeout_sec=300)
        previews = [str(root / f"projects/{proj['id']}/previews/original/{i:03}.png") for i in range(1, proj.get('pages', 0) + 1)]
        print(json.dumps({
            'project': proj['id'],
            'name': proj['name'],
            'status': proj['status'],
            'pages': proj.get('pages', 0),
            'reused': created.get('reused', False),
            'error': proj.get('error'),
            'original_previews': previews,
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'cover':
        prog = _http(url, '/api/progress')
        cur = next((p for p in prog['projects'] if p['id'] == args.project), None)
        if not cur:
            raise RuntimeError(f'项目不存在：{args.project}')
        payload = {
            'project': args.project,
            'selection_mode': args.mode,
            'style_id': args.style or cur['style_id'],
            'title_font': args.title_font,
            'body_font': args.body_font,
            'cover_count': args.count,
            'motion_strategy': args.strategy or cur.get('motion_strategy', 'native'),
            'notes': args.notes,
        }
        _http(url, '/api/start-design', payload)
        if not args.wait:
            print(json.dumps({'project': args.project, 'status': 'running', 'workbench_ui': url + '#projects'}, ensure_ascii=False, indent=2))
            return
        proj = _wait_project(url, args.project, poll_sec=4, timeout_sec=1200)
        covers = [
            {**c, 'abs_path': str(root / 'projects' / proj['id'] / c['file'])}
            for c in proj.get('covers', [])
        ]
        print(json.dumps({
            'project': proj['id'],
            'status': proj['status'],
            'error': proj.get('error'),
            'covers': covers,
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'deck':
        prog = _http(url, '/api/progress')
        cur = next((p for p in prog['projects'] if p['id'] == args.project), None)
        if not cur:
            raise RuntimeError(f'项目不存在：{args.project}')
        cid = _resolve_cover_id(cur, args.cover)
        _http(url, '/api/select-cover', {'project': args.project, 'cover': cid})
        if not args.wait:
            print(json.dumps({'project': args.project, 'status': 'running', 'selected_cover': cid}, ensure_ascii=False, indent=2))
            return
        proj = _wait_project(url, args.project, poll_sec=5, timeout_sec=2400)
        out_pptx = str(root / 'projects' / proj['id'] / proj['output']) if proj.get('output') else None
        out_previews = (
            [str(root / 'projects' / proj['id'] / proj['output_preview'] / f'{i:03}.png') for i in range(1, proj.get('pages', 0) + 1)]
            if proj.get('output_preview') else []
        )
        print(json.dumps({
            'project': proj['id'],
            'status': proj['status'],
            'review_status': proj.get('review_status'),
            'error': proj.get('error'),
            'output_pptx': out_pptx,
            'output_previews': out_previews,
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'revise':
        _http(url, '/api/job', {'project': args.project, 'stage': 'revision', 'instruction': args.instruction})
        _http(url, '/api/run', {'project': args.project})
        if not args.wait:
            print(json.dumps({'project': args.project, 'status': 'running'}, ensure_ascii=False, indent=2))
            return
        proj = _wait_project(url, args.project, poll_sec=5, timeout_sec=2400)
        out_pptx = str(root / 'projects' / proj['id'] / proj['output']) if proj.get('output') else None
        print(json.dumps({'project': proj['id'], 'status': proj['status'], 'error': proj.get('error'), 'output_pptx': out_pptx}, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'resume':
        res = _http(url, '/api/resume-render', {'project': args.project, 'file': args.file})
        print(json.dumps({'project': args.project, **res}, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'deliver':
        res = _http(url, '/api/export-delivery', {'project': args.project})
        zip_path = root / res['file']
        prog = _http(url, '/api/progress')
        proj = next(p for p in prog['projects'] if p['id'] == args.project)
        pptx_path = root / 'projects' / proj['id'] / proj['output']
        copied = {}
        if args.copy_to:
            dest_dir = Path(args.copy_to).expanduser().resolve()
            dest_dir.mkdir(parents=True, exist_ok=True)
            stem = Path(proj['name']).stem
            c_pptx = dest_dir / f'{stem}_美术重设计成品.pptx'
            c_zip = dest_dir / f'{stem}_交付成品包.zip'
            shutil.copy2(pptx_path, c_pptx)
            shutil.copy2(zip_path, c_zip)
            copied = {'pptx': str(c_pptx), 'delivery_zip': str(c_zip)}
        print(json.dumps({
            'project': args.project,
            'status': proj['status'],
            'workbench_zip': str(zip_path),
            'workbench_pptx': str(pptx_path),
            'copied': copied,
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'prepare':
        prog = _http(url, '/api/progress')
        cur = next((p for p in prog['projects'] if p['id'] == args.project), None)
        if not cur:
            raise RuntimeError(f'项目不存在：{args.project}')
        host = args.host or _default_host(meta)
        cur_opts = cur.get('design_options', {})
        should_save_design = any([
            args.mode, args.style, args.strategy, args.title_font, args.body_font, args.notes,
            args.optimize_rounds is not None, args.target_score is not None,
            args.force_all_rounds, args.no_repair_regen,
        ]) or (args.stage == 'cover' and args.count != cur_opts.get('cover_count'))
        if should_save_design:
            design_payload = {
                'project': args.project,
                'selection_mode': args.mode or cur_opts.get('selection_mode', 'manual'),
                'style_id': args.style or cur['style_id'],
                'title_font': args.title_font or (cur_opts.get('title_font', {}).get('id', '') if isinstance(cur_opts.get('title_font'), dict) else cur_opts.get('title_font', '')),
                'body_font': args.body_font or (cur_opts.get('body_font', {}).get('id', '') if isinstance(cur_opts.get('body_font'), dict) else cur_opts.get('body_font', '')),
                'cover_count': args.count,
                'motion_strategy': args.strategy or cur.get('motion_strategy', 'native'),
                'notes': args.notes if args.notes else cur_opts.get('notes', ''),
                'optimize_rounds': args.optimize_rounds if args.optimize_rounds is not None else cur_opts.get('optimize_rounds', 1),
                'target_score': args.target_score if args.target_score is not None else cur_opts.get('target_score', 85),
                'force_all_rounds': True if args.force_all_rounds else cur_opts.get('force_all_rounds', False),
                'allow_repair_regen': False if args.no_repair_regen else cur_opts.get('allow_repair_regen', True),
            }
            _http(url, '/api/design-options', design_payload)
        job_payload = {
            'project': args.project,
            'stage': args.stage,
            'count': args.count,
            'instruction': args.instruction or args.notes,
            'host': host,
        }
        if args.stage == 'revision' and any([args.base_version, args.pages, args.op_type != 'auto', args.region, args.screenshot]):
            target_pages = [int(x.strip()) for x in args.pages.split(',') if x.strip()] if args.pages else []
            regions = []
            for spec_str in args.region:
                page_part, coords_part = spec_str.split(':', 1)
                x, y, w, h = [float(v.strip()) for v in coords_part.split(',')]
                regions.append({'page': int(page_part.strip()), 'x': x, 'y': y, 'w': w, 'h': h})
            rev_spec = {
                'base_version_id': args.base_version,
                'target_pages': target_pages,
                'op_type': args.op_type,
                'regions': regions,
            }
            if args.screenshot:
                rev_spec['reference_image_path'] = str(Path(args.screenshot).expanduser().resolve(strict=True))
            job_payload['revision_spec'] = rev_spec
        job = _http(url, '/api/job', job_payload)
        job_dir = Path(job.get('job_dir') or Path(job['task_path']).parent)
        print(json.dumps({
            'project': args.project,
            'job_id': job['id'],
            'stage': job['stage'],
            'status': job['status'],
            'host': host,
            'task_path': job['task_path'],
            'job_dir': str(job_dir),
            'font_catalog': job.get('font_catalog') or str(job_dir / 'font-catalog.json'),
            'style_snapshot': job.get('style_snapshot') or str(job_dir / 'style-snapshot.yaml'),
            'revision_target': job.get('revision_target'),
            'references': job.get('references', []),
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'register-cover':
        host = args.host or _default_host(meta)
        engine = args.engine or _default_engine(host)
        covers_dir = root / 'projects' / args.project / 'covers'
        staged = _stage_into_project_subdir(args.image, covers_dir, IMAGE_SUFFIXES, args.filename)
        proj = _http(url, '/api/register-cover', {
            'project': args.project,
            'file': staged.name,
            'provenance': args.provenance,
            'host': host,
            'image_engine': engine,
        })
        latest = proj.get('covers', [])[-1] if proj.get('covers') else {}
        print(json.dumps({
            'project': args.project,
            'status': proj.get('status'),
            'cover': {**latest, 'abs_path': str(staged)} if latest else None,
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'select-cover':
        prog = _http(url, '/api/progress')
        cur = next((p for p in prog['projects'] if p['id'] == args.project), None)
        if not cur:
            raise RuntimeError(f'项目不存在：{args.project}')
        host = args.host or _default_host(meta)
        cid = _resolve_cover_id(cur, args.cover)
        if args.no_run:
            auto_run = False
        elif args.auto_run:
            auto_run = True
        else:
            auto_run = False if host == 'antigravity' else None
        payload = {'project': args.project, 'cover': cid, 'host': host}
        if auto_run is not None:
            payload['auto_run'] = auto_run
        job = _http(url, '/api/select-cover', payload)
        job_dir = Path(job.get('job_dir') or Path(job['task_path']).parent)
        print(json.dumps({
            'project': args.project,
            'selected_cover': cid,
            'job_id': job.get('id'),
            'status': job.get('status'),
            'host': host,
            'auto_run': auto_run,
            'task_path': job.get('task_path'),
            'job_dir': str(job_dir),
            'font_catalog': job.get('font_catalog') or str(job_dir / 'font-catalog.json'),
            'style_snapshot': job.get('style_snapshot') or str(job_dir / 'style-snapshot.yaml'),
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'submit-output':
        host = args.host or _default_host(meta)
        engine = args.engine or _default_engine(host)
        output_dir = root / 'projects' / args.project / 'output'
        staged = _stage_into_project_subdir(args.pptx, output_dir, {'.pptx'}, args.filename)
        res = _http(url, '/api/resume-render', {
            'project': args.project,
            'file': staged.name,
            'host': host,
            'image_engine': engine,
        }, timeout=300)
        proj_dir = root / 'projects' / args.project
        previews_rel = res.get('previews') or []
        if not previews_rel and res.get('output_preview'):
            preview_root = proj_dir / res['output_preview']
            if preview_root.is_dir():
                previews_rel = [f"{res['output_preview']}/{p.name}" for p in sorted(preview_root.glob('*.png'))]
        preview_abs = [str((proj_dir / rel).resolve()) for rel in previews_rel]
        cs_rel = res.get('contact_sheet')
        lc_rel = res.get('low_contrast_proof')
        ba_rel = res.get('before_after')
        print(json.dumps({
            'project': args.project,
            'status': res.get('status'),
            'output': res.get('output'),
            'output_pptx': str(staged),
            'output_sha256': res.get('output_sha256'),
            'output_preview': res.get('output_preview'),
            'previews': previews_rel,
            'preview_paths': preview_abs,
            'contact_sheet': cs_rel,
            'contact_sheet_path': str((proj_dir / cs_rel).resolve()) if cs_rel else None,
            'low_contrast_proof': lc_rel,
            'low_contrast_proof_path': str((proj_dir / lc_rel).resolve()) if lc_rel else None,
            'before_after': ba_rel,
            'before_after_path': str((proj_dir / ba_rel).resolve()) if ba_rel else None,
            'unchanged_pages_check': res.get('unchanged_pages_check'),
            'version_id': res.get('version_id'),
            'round_budget': res.get('round_budget'),
            'ea_font_fix': res.get('ea_font_fix'),
            'active_job': res.get('active_job'),
            'job_dir': res.get('job_dir'),
            'host': host,
            'image_engine': engine,
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'submit-score':
        host = args.host or _default_host(meta)
        engine = args.engine or _default_engine(host)
        score_path = Path(args.score_file).expanduser().resolve(strict=True)
        score_data = json.loads(score_path.read_text(encoding='utf-8'))
        payload = {
            'project': args.project,
            'scorecard': score_data,
            'host': host,
            'image_engine': engine,
        }
        if args.file:
            payload['file'] = args.file
        res = _http(url, '/api/submit-score', payload, timeout=120)
        print(json.dumps({**res, 'host': host, 'image_engine': engine, 'workbench_ui': url + '#projects'}, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'versions':
        res = _http(url, f'/api/versions/{args.project}')
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'select-version':
        res = _http(url, '/api/select-version', {'project': args.project, 'version_id': args.version})
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'submit-review':
        host = args.host or _default_host(meta)
        engine = args.engine or _default_engine(host)
        review_path = Path(args.review_file).expanduser().resolve(strict=True)
        review_data = json.loads(review_path.read_text(encoding='utf-8'))
        payload = {
            'project': args.project,
            'review': review_data,
            'host': host,
            'image_engine': engine,
        }
        if args.file:
            payload['file'] = args.file
        res = _http(url, '/api/submit-review', payload, timeout=180)
        print(json.dumps({
            'project': args.project,
            **res,
            'host': host,
            'image_engine': engine,
            'workbench_ui': url + '#projects',
        }, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'style-save':
        yaml_text = Path(args.yaml_file).expanduser().resolve(strict=True).read_text(encoding='utf-8')
        res = _http(url, '/api/style', {'id': args.style, 'yaml': yaml_text, 'create': bool(args.create)})
        print(json.dumps({'style': args.style, 'saved': True, 'data': res}, ensure_ascii=False, indent=2))
        return

    if args.cmd == 'tags-save':
        tags = json.loads(Path(args.tags_file).expanduser().resolve(strict=True).read_text(encoding='utf-8'))
        res = _http(url, '/api/tags', {'style': args.style, 'file': args.file, 'tags': tags})
        print(json.dumps({'style': args.style, 'file': args.file, 'saved': True, 'record': res}, ensure_ascii=False, indent=2))
        return


if __name__ == '__main__':
    main()
