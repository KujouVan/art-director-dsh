"""Register real image evidence in an existing workbench project, without approving it."""
import argparse, hashlib, json, sys, time
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def register(pid, task_file):
    folder = app.PROJECTS / app.ident(pid)
    app.project(pid)
    task = app.read_json(app.safe(folder, task_file))
    if task.get('execution_environment') not in (
        'codex_session', 'codex_cli', 'chatgpt_frontend', 'antigravity_session', 'gemini_session',
    ):
        raise ValueError('必须记录真实执行环境')
    for key in ('task_id','purpose','prompt'):
        if not isinstance(task.get(key),str) or not task[key].strip():
            raise ValueError('缺少 '+key)
    if not task.get('actual_files'):
        raise ValueError('没有真实图片产物，不能登记完成')
    files=[]
    for name in task['actual_files']:
        path=app.safe(folder,name)
        with Image.open(path) as im:
            im.load()
            alpha=im.getchannel('A').getextrema() if 'A' in im.getbands() else None
            if task.get('output_requirements',{}).get('transparent') and (alpha is None or alpha[0]==255):
                raise ValueError('产物没有实际透明通道')
            files.append({'file':name,'sha256':fingerprint(path),'width':im.width,'height':im.height,
                          'format':im.format,'alpha_range':alpha})
    refs=[]
    for name in task.get('reference_files',[]):
        path=app.safe(folder,name)
        if not path.is_file(): raise ValueError('参考文件不存在：'+name)
        refs.append({'file':name,'sha256':fingerprint(path)})
    registry=app.read_json(folder/'assets/registry.json',{'schema_version':1,'items':[]})
    if any(x['task_id']==task['task_id'] for x in registry['items']):
        raise ValueError('任务已经登记，变体请使用新任务 ID')
    parent=task.get('parent_task_id')
    if parent and not any(x['task_id']==parent for x in registry['items']):
        raise ValueError('父素材任务不存在')
    record={**task,'status':'generated','files':files,'references':refs,'registered_at':time.time(),
            'model':task.get('model') or 'unknown','parameters':task.get('parameters') or {},
            'approval':None,'visual_review':'pending'}
    registry['items'].append(record)
    app.write_json(folder/'assets/registry.json',registry)
    return record

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('project');parser.add_argument('task_file')
    args=parser.parse_args();print(json.dumps(register(args.project,args.task_file),ensure_ascii=False,indent=2))
