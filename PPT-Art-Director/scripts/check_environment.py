"""Read-only startup diagnostics; no installations or COM application launch."""
import argparse, importlib.util, json, os, socket, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from version import VERSION

def check():
    root=Path(__file__).resolve().parents[1];errors=[]
    if sys.version_info<(3,10):errors.append('需要 Python 3.10 或更新版本')
    missing=[name for name,module in [('Pillow','PIL'),('PyYAML','yaml'),('python-pptx','pptx'),('fonttools','fontTools')] if importlib.util.find_spec(module) is None]
    if missing:errors.append('缺少依赖：'+', '.join(missing)+'。请运行 python -m pip install -r requirements.txt')
    if not (root/'skills/ppt-art-director/scripts/art_audit.py').is_file():errors.append('缺少随包审查脚本，请获取完整工作台目录')
    try:
        from app import resolve_ppt_master
    except ImportError as exc:
        found=None
        errors.append(f'无法加载工作台的 PPT Master 探测函数：{exc}')
    else:
        found=resolve_ppt_master()
        if found is None:errors.append('未找到 PPT Master，请检查 PAD_PPT_MASTER_DIR 或宿主安装目录')
    if os.name=='nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,r'PowerPoint.Application\CLSID'):pass
        except OSError:errors.append('未找到 PowerPoint 桌面版注册信息，导入和导出无法运行')
    else:errors.append('当前工作台渲染需要 Windows PowerPoint 桌面版')
    try:
        port=int(os.environ.get('PAD_PORT','8765'))
        with socket.socket() as sock:sock.bind(('127.0.0.1',port))
    except (OSError,ValueError,OverflowError):errors.append('服务端口无效或已占用；若工作台已启动，请直接打开现有网页')
    return {'version':VERSION,'errors':errors,'ready':not errors,'ppt_master':str(found) if found else None}
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',action='store_true',help='输出机器可读的 JSON')
    args=parser.parse_args()
    result=check()
    if args.json:
        print(json.dumps(result))
    else:
        print('PPT Art Director '+result['version'])
        for error in result['errors']:print(' - '+error)
        if result['ready']:print('启动检查通过（不代表模型生成能力已验证）')
    sys.exit(0 if result['ready'] else 1)
