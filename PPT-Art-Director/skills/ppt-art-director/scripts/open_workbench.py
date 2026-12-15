"""Locate and start the installed local workbench, verifying exact root ownership and version sync."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen


def _http_json(url, data=None, timeout=30):
    body = json.dumps(data).encode('utf-8') if data is not None else None
    headers = {'Content-Type': 'application/json'} if body is not None else {}
    req = Request(url, data=body, headers=headers)
    with urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _warn_version_drift(info, live_version, root):
    installed_ver = (info.get('version') or '').strip()
    edition = (info.get('edition') or 'all').strip() or 'all'
    if installed_ver and live_version and installed_ver != live_version:
        print(
            f'[版本提示] 已安装的 {edition} 版插件 ({installed_ver}) 与工作台底座 ({live_version}) 不一致，'
            f'请运行：python -X utf8 "{root / "scripts/install_skill.py"}" upgrade --target {edition}',
            file=sys.stderr,
        )


def import_attachment(url, source):
    source = Path(source).expanduser().resolve(strict=True)
    if source.suffix.lower() != '.pptx':
        raise ValueError('附件必须是 PPTX 文件')
    res = _http_json(url + 'api/import-local', {'path': str(source), 'reuse': True}, timeout=60)
    return res, not res.get('reused', False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', help='用户在聊天中提供的 PPTX 绝对路径')
    args = parser.parse_args()
    config = Path(__file__).resolve().parents[1] / 'workbench.json'
    if not config.exists():
        raise RuntimeError('工作台尚未登记，请在工作台根目录运行 python -X utf8 scripts/install_skill.py upgrade --target all')
    info = json.loads(config.read_text(encoding='utf-8'))
    root = Path(info['root']).resolve()
    url = info['url'].rstrip('/') + '/'

    def check_owner():
        try:
            ver = _http_json(url + 'api/version', timeout=2)
            if not ver.get('version'):
                return 'down', None, None
            live_root = Path(ver['root']).resolve() if ver.get('root') else None
            if live_root and live_root != root:
                return 'mismatch', live_root, ver.get('version')
            return 'ok', root, ver.get('version')
        except (OSError, ValueError):
            return 'down', None, None

    state, live_root, live_ver = check_owner()
    if state == 'mismatch':
        port = int(url.split(':')[-1].rstrip('/'))
        ps = (
            f"$conns = Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue; "
            "foreach ($c in $conns) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True, timeout=15)
        time.sleep(0.6)
        state = 'down'

    if state == 'down':
        if not (root / 'app.py').is_file():
            raise RuntimeError(f'工作台目录已移动 ({root})，请重新运行 scripts/install_skill.py upgrade --target all')
        subprocess.run([sys.executable, '-X', 'utf8', str(root / 'scripts/check_environment.py')], cwd=root, check=True)
        subprocess.Popen(
            [sys.executable, '-X', 'utf8', str(root / 'app.py')],
            cwd=root,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(30):
            st, _, live_ver = check_owner()
            if st == 'ok':
                break
            time.sleep(0.5)
        else:
            raise RuntimeError('工作台启动失败，请运行 start.ps1 查看错误')

    _warn_version_drift(info, live_ver, root)

    if args.input:
        project, created = import_attachment(url, args.input)
        print(json.dumps({'project': project['id'], 'name': project['name'], 'status': project['status'], 'created': created}, ensure_ascii=False))
    print(url + '#projects')


if __name__ == '__main__':
    main()
