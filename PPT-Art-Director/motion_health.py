"""Read-only capability checks and narrowly scoped local service startup."""
import hashlib
import json
import subprocess
import threading
import time
from pathlib import Path

LAUNCH = None
LOCK = threading.Lock()

def service_paths(config):
    if config.get('service_python') or config.get('service_root'):
        python = Path(config.get('service_python',''))
        root = Path(config.get('service_root',''))
        return (python, root) if python.is_file() and (root/'main.py').is_file() else None
    # Legacy fallback for existing local installations only.
    python = Path(config.get('decoder',''))
    if not python.is_file() or len(python.parents)<3: return None
    root = python.parents[2]
    if python.parent.name.lower()!='scripts' or python.parent.parent.name!='.venv' or not (root/'main.py').is_file(): return None
    return python, root

def inspect():
    import motion
    c=motion.config(); checks=[]
    def add(key,title,status,detail,remedy='',action=None):
        checks.append(dict(id=key,title=title,status=status,detail=detail,remedy=remedy,action=action))
    workspace=c.get('workspace')
    cli=Path(c.get('cli','')).is_file() and bool(workspace) and Path(workspace).is_dir()
    add('connector','生成连接组件','ready' if cli else 'missing',
        '已找到本机连接组件和运行目录。' if cli else '没有找到已配置的连接组件或运行目录。',
        '' if cli else '检查 motion.json 的 cli 路径，以及 PAD_COMFYUI_WORKSPACE 或 workspace 指向的目录。')
    graph=None
    try:
        f=Path(c.get('workflow','')); raw=f.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=c.get('workflow_sha256'): raise ValueError('入场方案文件与已验证版本不一致。')
        graph=motion.validate_entrance_workflow(json.loads(raw))
        add('workflow','入场效果方案','ready','已找到并核对之前验证过的入场方案。')
    except Exception as e:
        add('workflow','入场效果方案','missing',str(e),'需要恢复已验证版本，不要求用户上传工作流。')
    online=False; nodes=None
    try:
        stats=motion.http('/system_stats',timeout=3)
        online=isinstance(stats,dict) and 'system' in stats
        if not online: raise ValueError('服务响应不匹配')
        add('service','本机生成服务','ready','服务已连接。生成任务需要时才会提交。')
    except Exception:
        starting=LAUNCH is not None and LAUNCH.poll() is None
        action='start_service' if service_paths(c) and not starting else None
        detail='服务正在启动并加载组件，请稍后重新检测。' if starting else '服务未运行或无法连接。这会阻止 AI 视频制作。'
        if LAUNCH is not None and LAUNCH.poll() is not None: detail='上次启动已退出，请查看启动日志或重试。'
        add('service','本机生成服务','waiting' if starting else 'missing',detail,
            '启动已安装的服务即可，无需重新下载。' if action else '启动日志保存在本机扩展目录；服务未安装时需先完成安装。',action)
    if online:
        try: nodes=motion.http('/object_info',timeout=15)
        except Exception: pass
    if graph and nodes:
        missing=sorted({n['class_type'] for n in graph.values()}-set(nodes))
        add('nodes','视频处理组件','missing' if missing else 'ready',
            '缺少 '+', '.join(missing) if missing else '入场方案所需的处理组件均已加载。',
            '需安装对应组件后重启服务。目前不自动下载来源未经核验的组件。' if missing else '')
        absent=[]; checked=0
        for n in graph.values():
            meta=nodes.get(n['class_type'],{}).get('input',{})
            fields={**meta.get('required',{}),**meta.get('optional',{})}
            for key,value in n.get('inputs',{}).items():
                if key not in ('ckpt_name','model_name','vae_name','lora_name','clip_name','unet_name','upscale_model'): continue
                spec=fields.get(key)
                if not isinstance(value,str) or not spec or not isinstance(spec[0],list): continue
                checked+=1
                if value not in spec[0]: absent.append(value)
        add('models','生成模型','missing' if absent else ('ready' if checked else 'waiting'),
            '缺少 '+', '.join(sorted(set(absent))) if absent else (f'已核对 {checked} 项模型选择，服务均可找到。' if checked else '当前组件未提供可核对的模型清单。'),
            '需要补齐已验证方案使用的模型。自动下载须有已核实的来源、体积及校验信息；当前没有可用下载清单。' if absent else '')
    else:
        for key,title in [('nodes','视频处理组件'),('models','生成模型')]:
            add(key,title,'waiting','服务连接并读取入场方案后才能检测，尚不能判断缺失。','先处理上方未就绪项，再重新检测。')
    try:
        p=Path(c.get('decoder',''))
        if not p.is_file(): raise ValueError('missing')
        r=subprocess.run([str(p),'-c','import av'],capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode: raise ValueError('decoder')
        add('decoder','视频读取与检查','ready','视频解码组件可用，生成后会检查文件能否完整读取。')
    except Exception:
        add('decoder','视频读取与检查','missing','视频解码组件不可用。','需要修复本机视频解码环境，不能跳过视频完整性检查。')
    import executor
    agent=executor.capability()
    add('image','设计与首尾图准备','unverified' if agent['available'] else 'missing',
        '后台设计入口已找到；其中 Image 调用尚未完成实际验证。' if agent['available'] else '后台设计入口未找到，不能自动准备首尾图。',
        '后续联调确认 Image 能实际生成并保存图片。无需用户上传首尾帧。')
    required=[x for x in checks if x['id']!='image']
    ready=all(x['status']=='ready' for x in required)
    return dict(enabled=bool(c.get('enabled')),state=('available' if c.get('enabled') else 'disabled') if ready else 'error',
                available=ready,checks=checks,checked_at=time.time(),end_to_end_verified=False,
                message=('视频生成环境已就绪；自动素材准备和最终播放仍待联调。' if ready else 'AI 动态视觉尚未就绪，请处理下列未通过项。'),
                startup={'running':LAUNCH is not None and LAUNCH.poll() is None})

def start_service():
    global LAUNCH
    import motion
    with LOCK:
        try:
            if 'system' in motion.http('/system_stats',timeout=2): return {'message':'生成服务已经运行。'}
        except Exception: pass
        if LAUNCH is not None and LAUNCH.poll() is None: return {'message':'生成服务正在启动，请稍后重新检测。'}
        pair=service_paths(motion.config())
        if not pair: raise ValueError('没有找到可直接启动的现有服务；需要完成本机安装。')
        python,root=pair
        logs=motion.config_path().parent/'logs';logs.mkdir(parents=True,exist_ok=True)
        with (logs/'service.stdout.log').open('ab') as out, (logs/'service.stderr.log').open('ab') as err:
            LAUNCH=subprocess.Popen([str(python),'-X','utf8',str(root/'main.py'),'--listen','127.0.0.1','--port','8188'],
                cwd=str(root),stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return {'message':'正在启动已安装的生成服务。不会开始生成图片或视频。'}
