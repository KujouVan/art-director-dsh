"""Retrieve lightweight metadata first. The caller must then inspect selected originals."""
from pathlib import Path
import argparse
import json
import re

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / 'library/style-packs'


def _resolve_path(p):
    path = Path(p)
    return path if path.is_absolute() else (BASE / path)


def retrieve(style, query, limit=5):
    registry = json.loads((ROOT / 'index.json').read_text(encoding='utf8'))
    entry = next((x for x in registry if x['id'] == style), None)
    if entry is None:
        raise ValueError('未知风格，请先使用 --list')
    refs = json.loads(_resolve_path(entry['catalog']).read_text(encoding='utf8'))
    terms = set(re.findall(r'[\w]+', query.lower()))
    known = ['封面', '正文', '章节', '结尾', '对比', '流程', '进度', '案例', '数据', '结论', '集合', '背景', '材质', '留白', '列表', '编号', '左右', '上下', '圆形', '分支']
    terms.update(t for t in known if t in query)

    def score(r):
        text = json.dumps({k: r[k] for k in ('page_type', 'features', 'composition', 'notes')}, ensure_ascii=False).lower()
        return sum((4 if t in r['page_type'] else 1) for t in terms if t in text)

    matches = []
    for r in refs:
        full = _resolve_path(r['path'])
        if full.is_file():
            item = dict(r, resolved_path=str(full))
            matches.append((score(item), item))
    if terms:
        matches = [x for x in matches if x[0] > 0]
    matches.sort(key=lambda x: (-x[0], x[1]['reference_scope'] == 'supplemental', x[1]['id']))
    return [r for _, r in matches[:max(1, min(limit, 12))]]


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--list', action='store_true')
    p.add_argument('--style')
    p.add_argument('--query', default='')
    p.add_argument('--limit', type=int, default=5)
    a = p.parse_args()
    if a.list:
        result = json.loads((ROOT / 'index.json').read_text(encoding='utf8'))
    elif not a.style:
        p.error('需要 --style 或 --list')
    else:
        result = retrieve(a.style, a.query, a.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
