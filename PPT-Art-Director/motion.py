"""Optional local motion orchestration. PPT Master remains the deck producer."""
import hashlib, json, os, shutil, subprocess, threading, time, uuid
from pathlib import Path
from urllib.request import Request, urlopen

STRATEGIES = {'static', 'native', 'hybrid', 'comfyui_first'}
TYPES = {'static', 'none', 'native_animation', 'comfyui_video'}
ACTIVE = {'submitting', 'running', 'cancel_requested', 'unknown', 'timeout'}
THREADS = {}

def app():
    import app as module
    return module

def config_path():
    return Path(os.environ.get('PAD_MOTION_CONFIG', app().DATA / 'config/motion/motion.json'))

def stored_config():
    return app().read_json(config_path(), {'enabled': False})

def resolve_workspace(configured):
    for value in (os.environ.get('PAD_COMFYUI_WORKSPACE'), configured):
        if value and value.strip():
            return str(Path(value.strip()).expanduser())
    home = Path.home()
    for relative in ('.gemini/config/plugins/comfyui-manager/skills/comfyui-manager/workspace',
                     '.gemini/config/skills/comfyui-manager/workspace',
                     '.codex/skills/comfyui-manager/workspace'):
        candidate = home / relative
        if candidate.is_dir():
            return str(candidate)
    return ''

def config():
    settings = stored_config()
    return {**settings, 'workspace': resolve_workspace(settings.get('workspace'))}

def configure(data):
    old = stored_config()
    allowed = {'enabled','cli','workspace','url','workflow','workflow_sha256','decoder','service_python','service_root','timeout_seconds'}
    for key in allowed:
        if key in data: old[key] = data[key]
    if type(old.get('enabled')) is not bool: raise ValueError('启用状态必须是布尔值')
    # This integration is explicitly local; do not forward files to arbitrary URLs.
    if old.get('url') not in (None,'http://127.0.0.1:8188','http://localhost:8188'):
        raise ValueError('仅支持本机 8188 服务')
    app().write_json(config_path(),old)
    return {'enabled':old['enabled']}

def public_environment():
    import motion_health
    return motion_health.inspect()


def begin(pid, instruction='', page_index=None, auto_execute=True):
    """One product action: Art Director prepares images and motion, then adapter executes."""
    p=app().project(pid)
    if p.get('motion_pipeline',{}).get('status') in ('running','exporting') or any(t['status'] in ACTIVE for t in tasks(pid)):
        raise ValueError('请先处理正在进行的动态任务')
    if page_index is not None and page_index not in range(p['pages']): raise ValueError('页码无效')
    pl=plan(pid)
    if pl['strategy']=='static':
        pl['pages']=[dict(r,motion_type='static',status='planned') for r in pl['pages']]
        save_plan(pid,{**pl,'accepted':True})
        return execute_plan(pid)
    if pl['strategy'] in ('hybrid','comfyui_first'):
        # A chosen strategy is explicit project permission, never a global toggle.
        pl['allow_comfyui']=True
        save_plan(pid,pl)
    if page_index is not None:
        instruction=f'仅调整第 {page_index+1} 页的动态设计，其他页的方案和素材全部保留。\n'+instruction
    job=app().create_job(pid,'motion',instruction=instruction)
    file=Path(job['task_path']).parent/'request.json'
    request=app().read_json(file)
    request.update(motion_auto_execute=bool(auto_execute),motion_page=page_index,
                   motion_authorization='user_requested_art_director_design')
    app().write_json(file,request)
    import executor
    if not executor.capability()['available']:
        p=app().project(pid);p.update(status='execution_blocked',error='Art Director 的后台执行入口不可用，尚未开始素材准备；可在当前聊天继续执行已保存的任务。');app().save_project(p)
        return {'status':'blocked','message':p['error'],'task_path':job['task_path']}
    executor.start(pid)
    return {'status':'planning','message':'Art Director 正在准备动态设计与所需素材'}

def http(path, data=None, timeout=10):
    request = Request(config()['url']+path, data=json.dumps(data).encode() if data is not None else None,
                      headers={'Content-Type':'application/json'})
    with urlopen(request,timeout=timeout) as response: return json.load(response)

def cli(*args):
    c=config()
    if not c['workspace'] or not Path(c['workspace']).is_dir():
        raise ValueError('找不到 ComfyUI 工作区，请检查 PAD_COMFYUI_WORKSPACE 或 motion.json 的 workspace')
    result=subprocess.run([c['cli'],'--json','--dir',c['workspace'],*args],capture_output=True,
                          encoding='utf-8',errors='replace',timeout=45,
                          env={**os.environ,'PYTHONUTF8':'1'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode: raise RuntimeError((result.stdout or result.stderr)[-2500:])
    return json.loads(result.stdout)

def environment():
    return public_environment()


def plan(pid):
    p=app().project(pid)
    return app().read_json(app().PROJECTS/pid/'motion/plan.json',{
        'strategy':p.get('motion_strategy','hybrid'),'allow_comfyui':p.get('comfyui_extension',{}).get('enabled',False),
        'accepted':False,'pages':[{'page_index':i,'motion_type':'static','purpose':'尚待美术规划',
                                 'status':'planned','user_override':False} for i in range(p.get('pages',0))]})

def save_plan(pid, data, from_agent=False):
    p=app().project(pid); old=plan(pid)
    if p.get('status')=='running' and not from_agent: raise ValueError('Art Director 正在规划，请等待完成后修改策略')
    if any(t['status'] in ACTIVE for t in tasks(pid)): raise ValueError('请先取消或等待当前动态任务')
    strategy=data.get('strategy',old['strategy'])
    if strategy not in STRATEGIES: raise ValueError('未知动态策略')
    if p.get('motion_export',{}).get('status')=='running' or p.get('motion_pipeline',{}).get('status')=='running':
        raise ValueError('动态制作进行中，请先取消或等待完成')
    rows=data.get('pages',old['pages'])
    if len(rows)!=p['pages'] or {r.get('page_index') for r in rows}!=set(range(p['pages'])): raise ValueError('页码必须完整且不重复')
    clean=[]
    for r in rows:
        if r.get('motion_type') not in TYPES: raise ValueError('未知页面动画方式')
        if strategy=='static' and r['motion_type'] not in ('static','none'): raise ValueError('纯静态策略不能包含动画')
        if strategy=='native' and r['motion_type']=='comfyui_video': raise ValueError('原生策略不能调用 ComfyUI')
        item={k:r[k] for k in ('page_index','motion_type','purpose','user_override','first','last','prompt') if k in r}
        for key in ('first','last'):
            if item.get(key): app().safe(app().PROJECTS/pid,item[key])
        item.update(status='planned',user_override=bool(item.get('user_override',False)))
        clean.append(item)
    result={**old,'strategy':strategy,'allow_comfyui':bool(data.get('allow_comfyui',old['allow_comfyui'])),
            'pages':clean,'accepted':bool(data.get('accepted',False)),'updated_at':time.time()}
    result['acceptance_source']=data.get('acceptance_source','user_selected_plan') if result['accepted'] else None
    app().write_json(app().PROJECTS/pid/'motion/plan.json',result)
    p.update(motion_strategy=strategy,comfyui_extension={'enabled':result['allow_comfyui']}); app().save_project(p)
    return result

def accept_draft(pid,relative,only_page=None):
    """Agent proposals cannot accept themselves or overwrite the user's page overrides."""
    file=app().safe(app().PROJECTS/pid,relative)
    draft=app().read_json(file)
    if not isinstance(draft,dict): raise ValueError('动态规划没有返回有效 JSON')
    previous=plan(pid)
    proposed=draft.get('pages',[])
    if len(proposed)!=len(previous['pages']) or {r.get('page_index') for r in proposed}!=set(range(len(previous['pages']))):
        raise ValueError('动态规划必须包含完整且不重复的页面')
    old={r['page_index']:r for r in previous['pages']}; rows=[]
    for candidate in proposed:
        row=dict(candidate); prior=old[row['page_index']]
        if only_page is not None and row['page_index']!=only_page:
            rows.append(prior); continue
        if prior.get('user_override'):
            if row['motion_type']!=prior['motion_type']:
                raise ValueError('动态规划改变了用户指定的页面方式，请重新规划')
            row['user_override']=True
        if row['motion_type']=='comfyui_video':
            if not all(row.get(k) for k in ('first','last','prompt')):
                raise ValueError('Art Director 尚未完成动态素材准备，不能要求用户补传首尾帧')
            for key in ('first','last'): app().image_info(app().safe(app().PROJECTS/pid,row[key]))
        rows.append(row)
    return save_plan(pid,{**previous,'pages':rows,'accepted':False},from_agent=True)

def inputs_match(pid,task,row):
    if not all(task.get(k)==row.get(k) for k in ('first','last','prompt')): return False
    try:
        return task.get('input_sha256')==[hashlib.sha256(app().safe(app().PROJECTS/pid,row[k]).read_bytes()).hexdigest() for k in ('first','last')]
    except (OSError,ValueError,KeyError): return False

def assets(pid):
    app().project(pid); folder=app().PROJECTS/pid
    return [{'file':p.relative_to(folder).as_posix(),'name':p.name} for directory in ('covers','assets','backgrounds')
            for p in (folder/directory).rglob('*') if p.is_file() and p.suffix.lower() in app().IMAGE_TYPES and p.resolve().is_relative_to(folder.resolve())]

def tasks(pid):
    app().project(pid)
    return sorted([app().read_json(p) for p in (app().PROJECTS/pid/'motion/tasks').glob('*/task.json')],key=lambda t:t.get('created_at',0))

def record(pid,tid,**changes):
    with app().project_lock(pid):
        file=app().PROJECTS/pid/'motion/tasks'/app().ident(tid)/'task.json'
        value=app().read_json(file,{})
        value.update(changes,updated_at=time.time());app().write_json(file,value)
        return value

def authorize(pid,index):
    pl=plan(pid)
    if not pl['accepted']: raise ValueError('请先接受动态方案')
    if pl['strategy'] not in ('hybrid','comfyui_first') or not pl['allow_comfyui']:
        raise ValueError('当前策略未允许 AI 动态视觉；不会改变你的策略')
    if not config().get('enabled'): raise ValueError('全局动态视觉扩展尚未启用')
    row=next((r for r in pl['pages'] if r['page_index']==index),None)
    if not row or row['motion_type']!='comfyui_video': raise ValueError('本页未选择 AI 动态视觉')

def start(pid,index,first,last,prompt):
    with app().project_lock(pid):
        return _start(pid,index,first,last,prompt)

def _start(pid,index,first,last,prompt):
    authorize(pid,index)
    if any(t['status'] in ACTIVE and t['page_index']==index for t in tasks(pid)): raise ValueError('本页已有动态任务')
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>12000: raise ValueError('需要已准备的运动描述')
    folder=app().PROJECTS/pid
    inputs=[app().safe(folder,s) for s in (first,last)]
    for f in inputs: app().image_info(f)
    tid=uuid.uuid4().hex[:12]; out=folder/'motion/tasks'/tid;out.mkdir(parents=True)
    copied = preserve_frame_inputs(out, inputs)
    record(pid,tid,id=tid,page_index=index,status='submitting',first=first,last=last,prompt=prompt,
           input_sha256=[hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs],
           frame_files=copied,created_at=time.time(),workflow_id='pad-entrance-v1',playback='auto_once')
    thread=threading.Thread(target=run,args=(pid,tid),daemon=True);THREADS[tid]=thread;thread.start()
    return app().read_json(out/'task.json')

def preserve_frame_inputs(folder, inputs):
    names=[]
    for role, source in zip(('first','last'), inputs):
        name=role+source.suffix.lower()
        shutil.copyfile(source, folder/name)
        names.append(name)
    return names

def validate_entrance_workflow(workflow):
    bindings={'282':('LoadImage','image'), '335':('LoadImage','image'),
              '355':('PrimitiveStringMultiline','value'), '330':('SaveVideo','filename_prefix')}
    for node, (kind, field) in bindings.items():
        item=workflow.get(node) if isinstance(workflow,dict) else None
        if not isinstance(item,dict) or item.get('class_type')!=kind or not isinstance(item.get('inputs'),dict) or field not in item['inputs']:
            raise ValueError(f'入场方案与适配器不匹配：需要节点 {node}（{kind}）及输入 {field}。请恢复已验证方案。')
    return workflow

def run(pid,tid):
    c=config();folder=app().PROJECTS/pid/'motion/tasks'/tid
    try:
        state=environment()
        if not state['available']: raise RuntimeError(state['message'])
        task=app().read_json(folder/'task.json')
        if task['status']=='cancelled': return
        workflow=validate_entrance_workflow(json.loads(Path(c['workflow']).read_text(encoding='utf-8')))
        first_name,last_name=task.get('frame_files',['first.png','last.png'])
        # Preserve the validated entrance graph and parameters; only inputs/prompt/output vary.
        for node,name in (('282',first_name),('335',last_name)):
            workflow[node]['inputs']['image']=str(folder/name)
        workflow['355']['inputs']['value']=task['prompt']
        workflow['330']['inputs']['filename_prefix']='video/pad_'+tid
        # Register isolated API-format workflow; CLI owns image upload and submission.
        runtime=Path(c['workspace'])/'data/local'/('pad-'+tid);runtime.mkdir(parents=True)
        schema={'enabled':True,'description':'Verified entrance adapter','parameters':{
            'first':{'node_id':'282','field':'image','type':'image','required':True},
            'last':{'node_id':'335','field':'image','type':'image','required':True}}}
        app().write_json(runtime/'workflow.json',workflow);app().write_json(runtime/'schema.json',schema)
        shared=json.loads(json.dumps(workflow))
        shared['282']['inputs']['image']=first_name;shared['335']['inputs']['image']=last_name
        app().write_json(folder/'workflow.json',shared)
        with app().project_lock(pid):
            if app().read_json(folder/'task.json')['status']=='cancelled': return
            authorize(pid,task['page_index'])
            result=cli('submit','local/pad-'+tid,'--args',json.dumps({'first':str(folder/first_name),'last':str(folder/last_name)}),'--job-id',tid)
            prompt_id=result.get('prompt_id')
            if not prompt_id: raise RuntimeError('CLI 未返回任务编号：'+json.dumps(result,ensure_ascii=False))
            record(pid,tid,status='running',prompt_id=prompt_id,submission={'prompt_id':prompt_id},workflow_sha256=c['workflow_sha256'])
        monitor(pid,tid)
    except subprocess.TimeoutExpired:
        record(pid,tid,status='unknown',error='CLI 提交超时，远端可能已接收。请核实 ComfyUI 队列，不要直接重试。')
    except Exception as e:
        if app().read_json(folder/'task.json',{}).get('status') not in ('cancelled',): record(pid,tid,status='failed',error=str(e))

def monitor(pid,tid):
    folder=app().PROJECTS/pid/'motion/tasks'/tid; task=app().read_json(folder/'task.json'); pid_remote=task['prompt_id']
    deadline=task['created_at']+int(config().get('timeout_seconds',1800))
    try:
        while time.time()<deadline:
            task=app().read_json(folder/'task.json')
            if task['status']=='cancelled': return
            history=http('/history/'+pid_remote).get(pid_remote)
            if history:
                app().write_json(folder/'history.json',history)
                if history['status']['status_str']!='success':
                    errors=[m[1].get('exception_message','执行失败') for m in history['status']['messages'] if m[0]=='execution_error']
                    record(pid,tid,status='failed',error='\n'.join(errors) or 'ComfyUI 任务中断'); return
                media=[e for v in history['outputs'].values() for entries in v.values() if isinstance(entries,list)
                       for e in entries if isinstance(e,dict) and str(e.get('filename','')).endswith('.mp4')]
                if not media:
                    record(pid,tid,status='failed',error='任务结束，但未返回 MP4'); return
                from urllib.parse import urlencode
                with urlopen(config()['url']+'/view?'+urlencode({k:media[0].get(k,'') for k in ('filename','subfolder','type')}),timeout=60) as r:
                    (folder/'video.mp4').write_bytes(r.read())
                try: report=probe(folder/'video.mp4')
                except Exception as e:
                    record(pid,tid,status='failed',error=str(e)); return
                record(pid,tid,status='completed',output=f'motion/tasks/{tid}/video.mp4',video=report,
                       output_sha256=hashlib.sha256((folder/'video.mp4').read_bytes()).hexdigest(),error=None)
                return
            time.sleep(3)
        record(pid,tid,status='timeout',error='等待超时，远端可能仍在运行；可恢复查询或取消，不会自动重复提交')
    except Exception as e: record(pid,tid,status='unknown',error='状态查询/产物检查失败：'+str(e)+'；请恢复查询，不要重复提交')

def probe(path):
    code="import av,json,sys; c=av.open(sys.argv[1]); s=c.streams.video[0]; n=sum(1 for _ in c.decode(video=0)); assert n>0; print(json.dumps({'frames':n,'fps':float(s.average_rate),'width':s.width,'height':s.height,'pixel_format':s.codec_context.format.name}))"
    r=subprocess.run([config()['decoder'],'-X','utf8','-c',code,str(path)],capture_output=True,text=True,timeout=90)
    if r.returncode: raise RuntimeError('视频无法完整解码：'+r.stderr[-800:])
    return json.loads(r.stdout)

def cancel(pid,tid):
    task=next(t for t in tasks(pid) if t['id']==tid)
    if task['status']=='completed': raise ValueError('任务已经完成，无需取消')
    remote=task.get('prompt_id')
    if task['status']=='unknown' and not remote: raise ValueError('提交结果不明且缺少任务编号，请先核实 ComfyUI 队列')
    if remote:
        http('/api/jobs/'+remote+'/cancel',{})
    return record(pid,tid,status='cancelled',error='用户取消；已有文件保留')

def resume(pid,tid):
    t=next(t for t in tasks(pid) if t['id']==tid)
    if not t.get('prompt_id') or t['status'] in ('completed','cancelled'): raise ValueError('该任务无需恢复查询')
    if tid not in THREADS or not THREADS[tid].is_alive():
        record(pid,tid,status='running',created_at=time.time())
        thread=threading.Thread(target=monitor,args=(pid,tid),daemon=True);THREADS[tid]=thread;thread.start()
    return {'status':'running'}

def handoff(pid):
    pl=plan(pid)
    return {'strategy':pl['strategy'],'allow_comfyui':pl['allow_comfyui'],'extension_enabled':bool(config().get('enabled')),'plan':pl,
            'instructions':'读取 motion/plan.json；按内容提出逐页建议，不强制视频。static 禁止动画，native 禁止 ComfyUI。hybrid/comfyui_first 仅在全局启用且项目允许时调用入场。Art Director 自动准备首尾图及运动描述，保存 proposal；单页覆盖优先。用户开始制作时由内部适配层自动接续，预览方案时等待用户执行。普通用户无需上传图片或选择工作流。失败不得自动降级。循环尚未开放。视频生成完成不等于 PPTX 完成，必须执行动态 PPTX 导出并验证。'}

def execute_plan(pid,only_page=None,force=False):
    pl=plan(pid);p=app().project(pid)
    if not pl['accepted']: raise ValueError('请先接受动态方案')
    if p.get('motion_pipeline',{}).get('status') in ('running','exporting'): raise ValueError('整套动态方案正在执行')
    if any(t['status'] in ACTIVE for t in tasks(pid)): raise ValueError('请先处理已有动态任务')
    selected=[r for r in pl['pages'] if only_page is None or r['page_index']==only_page]
    for row in selected:
        if row['motion_type']=='comfyui_video':
            authorize(pid,row['page_index'])
            if not all(row.get(k) for k in ('first','last','prompt')):
                raise ValueError(f"第 {row['page_index']+1} 页尚未准备首尾帧与运动描述，请先让 Art Director 规划")
    p['motion_pipeline']={'status':'running','cancel':False};app().save_project(p)
    def worker():
        try:
            for row in selected:
                if app().project(pid)['motion_pipeline'].get('cancel'): raise RuntimeError('用户取消后续动态制作')
                if row['motion_type']!='comfyui_video': continue
                previous=[t for t in tasks(pid) if t['page_index']==row['page_index']]
                if not force and previous and previous[-1]['status']=='completed' and inputs_match(pid,previous[-1],row): continue
                t=start(pid,row['page_index'],row['first'],row['last'],row['prompt'])
                THREADS[t['id']].join()
                outcome=next(x for x in tasks(pid) if x['id']==t['id'])
                if outcome['status']!='completed': raise RuntimeError(outcome.get('error','视频未完成'))
            import motion_export
            if app().project(pid)['motion_pipeline'].get('cancel'): raise RuntimeError('用户取消后续动态制作')
            if only_page is not None:
                pending=[r for r in pl['pages'] if r['motion_type']=='comfyui_video' and not any(t['page_index']==r['page_index'] and t['status']=='completed' for t in tasks(pid))]
                if pending:
                    with app().project_lock(pid):
                        p=app().project(pid);p['motion_pipeline']={'status':'completed','message':'本页动态素材完成，其他页面尚未齐备，暂未导出整套'};app().save_project(p)
                    return
            with app().project_lock(pid):
                p=app().project(pid);p['motion_pipeline']={'status':'exporting'};app().save_project(p)
                motion_export.start(pid)
        except Exception as e:
            with app().project_lock(pid):
                p=app().project(pid);p['motion_pipeline']={'status':'failed','error':str(e)};app().save_project(p)
    threading.Thread(target=worker,daemon=True).start()
    return p['motion_pipeline']

def cancel_plan(pid):
    p=app().project(pid)
    p['motion_pipeline']={**p.get('motion_pipeline',{}),'cancel':True};app().save_project(p)
    for t in tasks(pid):
        if t['status'] in ACTIVE: cancel(pid,t['id'])
    return {'status':'cancel_requested'}

def recover():
    """On restart never silently resubmit a job whose remote outcome is unknown."""
    for f in app().PROJECTS.glob('*/motion/tasks/*/task.json'):
        t=app().read_json(f)
        if t.get('status') in ACTIVE:
            t.update(status='unknown',error='工作台已重启；有编号的任务请恢复查询，无编号任务须先核实队列，不能直接重复提交')
            app().write_json(f,t)
    for f in app().PROJECTS.glob('*/project.json'):
        p=app().read_json(f)
        for field in ('motion_pipeline','motion_export'):
            if p.get(field,{}).get('status') in ('running','exporting'):
                p[field].update(status='failed',error='工作台重启中断，已生成文件保留')
        app().write_json(f,p)
