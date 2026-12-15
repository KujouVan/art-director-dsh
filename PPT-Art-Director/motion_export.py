"""PPT Master roundtrip animation overlay, then PowerPoint media insertion."""
import hashlib, json, os, subprocess, threading, time, uuid, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
import motion

def start(pid,source=None):
    a=motion.app();p=a.project(pid); pl=motion.plan(pid)
    if not pl['accepted']: raise ValueError('请先接受动态方案')
    if p.get('motion_export',{}).get('status')=='running': raise ValueError('动态导出正在执行')
    source=source or p.get('output') or 'original/source.pptx'
    file=a.safe(a.PROJECTS/pid,source)
    if not file.is_file() or file.suffix.lower()!='.pptx': raise ValueError('没有可用的 PPTX')
    videos={}
    for row in pl['pages']:
        if pl['strategy']=='static' and row['motion_type'] not in ('static','none'): raise ValueError('静态策略与逐页方案冲突')
        if pl['strategy']=='native' and row['motion_type']=='comfyui_video': raise ValueError('原生策略不能使用 ComfyUI 视频')
        if row['motion_type']=='comfyui_video':
            options=[t for t in motion.tasks(pid) if t['page_index']==row['page_index']]
            if not options or options[-1]['status']!='completed': raise ValueError(f"第 {row['page_index']+1} 页最新视频任务未成功，不能静默降级")
            t=options[-1]
            media=a.safe(a.PROJECTS/pid,t['output'])
            if hashlib.sha256(media.read_bytes()).hexdigest()!=t.get('output_sha256'): raise ValueError('视频素材已改变，请重新核验')
            if not motion.inputs_match(pid,t,row): raise ValueError('本页方案或首尾帧已改变，需要重新生成动态素材')
            videos[row['page_index']]=t['output']
    runid=uuid.uuid4().hex[:12]
    p['motion_export']={'status':'running','id':runid};a.save_project(p)
    threading.Thread(target=run,args=(pid,file,pl,videos,runid),daemon=True).start()
    return p['motion_export']

def run(pid,source,pl,videos,runid):
    a=motion.app(); folder=a.PROJECTS/pid; work=folder/'motion/exports'/runid
    work.mkdir(parents=True); source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    logs=[]
    def pm(name,args):
        logs.append(a.run_script(name,args,timeout=300));(work/'ppt-master.log').write_text('\n'.join(logs),encoding='utf-8')
    try:
        pm('attribution_guard.py',[])
        native=work/'roundtrip'
        pm('pptx_to_svg.py',[source,'-o',native,'--inheritance-mode','both','--roundtrip'])
        slides=sorted((native/'authoring-svg-flat').glob('*.svg'))
        if len(slides)!=len(pl['pages']): raise ValueError('PPTX 页数与动态方案不一致')
        config={'version':1,'slides':{}}
        for row in pl['pages']:
            path=slides[row['page_index']]
            entry={'transition':{'effect':'none'},'animation':{'effect':'none'}}
            if row['motion_type']=='native_animation':
                tree=ET.parse(path).getroot()
                groups=[n.get('id') for n in tree if n.tag.endswith('}g') and n.get('id') and any(t.tag.endswith('}text') for t in n.iter())]
                if not groups: raise ValueError('本页未找到可用原生文字动画对象，请交给美术规划选择对象')
                entry['groups']={g:{'effect':'entrance_fade','duration':0.5,'delay':i*0.15,'order':i+1,'trigger':'after-previous'} for i,g in enumerate(groups)}
                entry.pop('animation')
            config['slides'][path.stem]=entry
        a.write_json(native/'animations.json',config)
        pm('animation_config.py',['validate',native])
        pm('svg_quality_checker.py',[native/'authoring-svg-flat','--roundtrip'])
        pm('svg_to_pptx.py',[native,'--roundtrip'])
        decks=list((native/'exports').glob('*.pptx'))
        if len(decks)!=1: raise ValueError('无法确定 PPT Master 导出文件')
        output=folder/'output'/('motion-'+runid+'.pptx');output.parent.mkdir(exist_ok=True)
        manifest={'source':str(decks[0].resolve()),'output':str(output.resolve()),'report':str((work/'powerpoint.json').resolve()),
                  'native_pages':[r['page_index']+1 for r in pl['pages'] if r['motion_type']=='native_animation'],
                  'videos':[{'page':i+1,'file':str(a.safe(folder,f)),**motion.probe(a.safe(folder,f))} for i,f in videos.items()]}
        a.write_json(work/'embed.json',manifest)
        env={**os.environ,'PAD_MOTION_MANIFEST':str((work/'embed.json').resolve())}
        result=subprocess.run(['powershell','-NoProfile','-File',str(a.ROOT/'scripts/embed_motion.ps1')],env=env,capture_output=True,timeout=390)
        if result.returncode: raise RuntimeError(result.stderr.decode('utf-8',errors='replace')[-1800:])
        from delivery_check import audit
        receipt=audit(output,pl)
        pm('pptx_delivery_check.py',[output])
        pm('source_to_md/ppt_to_md.py',[output,'-o',work/'readback.md'])
        count=a.render_pptx(output,work/'preview')
        if count!=len(pl['pages']): raise ValueError('渲染页数不一致')
        with zipfile.ZipFile(output) as z:
            embedded=[n for n in z.namelist() if n.startswith('ppt/media/') and n.endswith('.mp4')]
            if len(embedded)<len(videos): raise ValueError('PPTX 未实际嵌入全部视频')
        if hashlib.sha256(source.read_bytes()).hexdigest()!=source_hash: raise RuntimeError('输入原件发生变化')
        with a.project_lock(pid):
            p=a.project(pid);p['motion_export']={'status':'completed','id':runid,'file':output.relative_to(folder).as_posix(),
               'audit':receipt,'source_sha256':source_hash,'preview':(work/'preview').relative_to(folder).as_posix(),'embedded_videos':len(videos),
               'playback_review':'已保存并重开、已渲染；逐次自动导出不等同于放映验收'}
            if p.get('motion_pipeline',{}).get('status')=='exporting': p['motion_pipeline']={'status':'completed'}
            a.save_project(p)
    except Exception as e:
        with a.project_lock(pid):
            p=a.project(pid);p['motion_export']={'status':'failed','id':runid,'error':str(e)}
            if p.get('motion_pipeline',{}).get('status')=='exporting': p['motion_pipeline']={'status':'failed','error':str(e)}
            a.save_project(p)
