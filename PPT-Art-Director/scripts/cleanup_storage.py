"""Preview expired trash/export archives; deletion requires an explicit relative entry."""
import argparse, os, shutil, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def candidates(root,days=30):
    root=Path(root).resolve();cutoff=time.time()-days*86400
    entries=[]
    for p in (root/'.trash/projects').glob('*'):
        if p.is_dir() and not p.is_symlink():entries.append(p)
    for pattern in ('projects/*/delivery-*.zip','projects/*/local-archive-*.zip'):
        entries.extend(root.glob(pattern))
    return [p for p in entries if p.resolve().is_relative_to(root) and not p.is_symlink() and p.stat().st_mtime<cutoff]

def remove_expired(root,relative,days=30):
    root=Path(root).resolve();target=(root/relative).resolve()
    allowed={p.resolve() for p in candidates(root,days)}
    if target not in allowed or target==root:raise ValueError('只能删除预览列表中的过期回收项目或导出包')
    # Reject links anywhere in a deleted tree, including Windows junctions.
    if target.is_dir():
        for p in [target,*target.rglob('*')]:
            if p.is_symlink() or getattr(p,'is_junction',lambda:False)():raise ValueError('目录包含链接，拒绝递归删除')
        shutil.rmtree(target)
    else:target.unlink()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=Path(os.environ.get('PAD_DATA',ROOT)));parser.add_argument('--days',type=int,default=30);parser.add_argument('--delete',help='显式指定预览列表中的相对路径，永久删除该条目')
    args=parser.parse_args()
    if args.days<1:parser.error('保留期限至少为 1 天')
    if args.delete:remove_expired(args.root,args.delete,args.days);print('已删除指定过期条目')
    else:
        entries=candidates(args.root,args.days)
        print('仅预览；不会删除文件。')
        for p in entries:print(p.relative_to(args.root.resolve()).as_posix())
        print(f'{len(entries)} 个条目；原稿、任务记录和页面预览不自动清理。')
