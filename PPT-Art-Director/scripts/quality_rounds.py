"""Multi-round scoring self-check, proof-sheet generation, region annotation, and unchanged-page verification.

Shared engine for both Codex background optimization loops and Antigravity host-direct workflows.
"""
import hashlib
import json
import math
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

OP_TYPES = ('auto', 'overlay_native', 'edit_image', 'replace_bg', 'restructure')
OP_TYPE_LABELS = {
    'auto': '自动判断',
    'overlay_native': '叠加原生元素',
    'edit_image': '局部编辑底图',
    'replace_bg': '更换底图',
    'restructure': '推翻重排本页',
}

DIMENSIONS = (
    ('semantics_hierarchy', '语义保真与信息层级'),
    ('figure_ground_continuity', '图文连通与反单调'),
    ('typography_editability', '字体角色与可编辑性'),
    ('deck_rhythm_anti_clone', '整套节奏与反同构'),
    ('craft_restraint', '完成度与微构成克制'),
)
DIMENSION_KEYS = tuple(k for k, _ in DIMENSIONS)

MAX_OPTIMIZE_ROUNDS = 3
DEFAULT_OPTIMIZE_ROUNDS = 1
DEFAULT_TARGET_SCORE = 85
DEFAULT_UNCHANGED_MAE_THRESHOLD = 1.8


def normalize_optimize_options(data, current=None):
    cur = current or {}
    raw_rounds = data.get('optimize_rounds', cur.get('optimize_rounds', DEFAULT_OPTIMIZE_ROUNDS))
    try:
        rounds = int(raw_rounds)
    except (TypeError, ValueError):
        raise ValueError('自检优化轮次必须是 0~3 的整数')
    if rounds < 0 or rounds > MAX_OPTIMIZE_ROUNDS:
        raise ValueError(f'自检优化轮次仅支持 0~{MAX_OPTIMIZE_ROUNDS}')

    raw_target = data.get('target_score', cur.get('target_score', DEFAULT_TARGET_SCORE))
    try:
        target_score = int(raw_target)
    except (TypeError, ValueError):
        raise ValueError('达标早停分数必须是 70~98 的整数')
    if target_score < 70 or target_score > 98:
        raise ValueError('达标早停分数需在 70~98 之间')

    force_all = bool(data.get('force_all_rounds', cur.get('force_all_rounds', False)))
    allow_regen = bool(data.get('allow_repair_regen', cur.get('allow_repair_regen', True)))
    return {
        'optimize_rounds': rounds,
        'target_score': target_score,
        'force_all_rounds': force_all,
        'allow_repair_regen': allow_regen,
    }


def _fit_thumb(img_path, target_w=480):
    with Image.open(img_path) as im:
        rgb = im.convert('RGB')
        w, h = rgb.size
        target_h = max(1, round(h * (target_w / max(1, w))))
        return rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)


def _apply_low_contrast(img, gamma=1.35, contrast=0.88):
    gray = ImageOps.grayscale(img)
    # Projector washout simulation: lift midtones via gamma + compress dynamic contrast.
    inv_gamma = 1.0 / gamma
    lut = [min(255, max(0, int(round(((i / 255.0) ** inv_gamma) * 255.0)))) for i in range(256)]
    lifted = gray.point(lut)
    compressed = ImageEnhance.Contrast(lifted).enhance(contrast)
    return compressed.convert('RGB')


def _compose_grid(tiles, labels, out_path, cols=None, bg=(236, 235, 230)):
    if not tiles:
        return None
    n = len(tiles)
    if cols is None:
        cols = min(3, n) if n <= 6 else 4
    rows = math.ceil(n / cols)
    tw, th = tiles[0].size
    pad = 16
    header_h = 26
    canvas_w = cols * tw + (cols + 1) * pad
    canvas_h = rows * (th + header_h) + (rows + 1) * pad
    canvas = Image.new('RGB', (canvas_w, canvas_h), bg)
    draw = ImageDraw.Draw(canvas)
    for idx, (tile, label) in enumerate(zip(tiles, labels)):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + header_h + pad)
        draw.rectangle([x, y, x + tw - 1, y + header_h - 4], fill=(28, 36, 48))
        draw.text((x + 10, y + 6), str(label), fill=(244, 241, 234))
        canvas.paste(tile, (x, y + header_h))
        draw.rectangle([x, y + header_h, x + tw - 1, y + header_h + th - 1], outline=(180, 178, 170), width=1)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix('.tmp.png')
    canvas.save(tmp, format='PNG', optimize=True)
    tmp.replace(out_path)
    return out_path


def build_proof_sheets(preview_dir, page_count):
    """Generate contact-sheet.png and low-contrast-proof.png inside preview_dir/proofs."""
    preview_dir = Path(preview_dir)
    page_files = [preview_dir / f'{i:03}.png' for i in range(1, page_count + 1)]
    if not page_files or not all(p.is_file() for p in page_files):
        return {'contact_sheet': None, 'low_contrast_proof': None}
    proof_dir = preview_dir / 'proofs'
    proof_dir.mkdir(parents=True, exist_ok=True)
    thumbs = [_fit_thumb(p, target_w=480) for p in page_files]
    labels = [f'P{i:02d} / {page_count:02d}' for i in range(1, page_count + 1)]
    cs_path = _compose_grid(thumbs, labels, proof_dir / 'contact-sheet.png')
    lc_thumbs = [_apply_low_contrast(t) for t in thumbs]
    lc_labels = [f'P{i:02d} LOW-CONTRAST (g1.35 c0.88)' for i in range(1, page_count + 1)]
    lc_path = _compose_grid(lc_thumbs, lc_labels, proof_dir / 'low-contrast-proof.png')
    return {'contact_sheet': cs_path, 'low_contrast_proof': lc_path}


def build_before_after_sheet(before_dir, after_dir, page_count, out_path, pages=None):
    before_dir = Path(before_dir)
    after_dir = Path(after_dir)
    selected = list(pages) if pages else list(range(1, page_count + 1))
    tiles, labels = [], []
    for pno in selected:
        b_img = before_dir / f'{pno:03}.png'
        a_img = after_dir / f'{pno:03}.png'
        if not b_img.is_file() or not a_img.is_file():
            continue
        tiles.append(_fit_thumb(b_img, target_w=480))
        labels.append(f'P{pno:02d} BEFORE')
        tiles.append(_fit_thumb(a_img, target_w=480))
        labels.append(f'P{pno:02d} AFTER')
    if not tiles:
        return None
    return _compose_grid(tiles, labels, out_path, cols=2)


def validate_regions(regions, page_count):
    if not regions:
        return []
    if not isinstance(regions, list):
        raise ValueError('选区 regions 必须是列表')
    cleaned = []
    for idx, r in enumerate(regions, 1):
        if not isinstance(r, dict):
            raise ValueError(f'第 {idx} 个选区格式不正确')
        try:
            page = int(r['page'])
            x = float(r['x'])
            y = float(r['y'])
            w = float(r['w'])
            h = float(r['h'])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f'第 {idx} 个选区缺少有效坐标 page/x/y/w/h')
        if page < 1 or (page_count and page > page_count):
            raise ValueError(f'选区页码越界：{page}')
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.01 <= w <= 1.0 and 0.01 <= h <= 1.0):
            raise ValueError(f'选区归一化坐标必须在 0~1 内且宽高 ≥ 0.01')
        x2 = min(1.0, x + w)
        y2 = min(1.0, y + h)
        cleaned.append({
            'page': page,
            'x': round(x, 4),
            'y': round(y, 4),
            'w': round(max(0.01, x2 - x), 4),
            'h': round(max(0.01, y2 - y), 4),
            'note': str(r.get('note') or '').strip()[:500],
        })
    return cleaned


def render_annotated_regions(base_preview_dir, regions, out_dir):
    """Draw high-visibility red selection boxes onto copies of base slide PNGs."""
    base_preview_dir = Path(base_preview_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    by_page = {}
    for reg in regions:
        by_page.setdefault(reg['page'], []).append(reg)
    generated = []
    for page, items in sorted(by_page.items()):
        src = base_preview_dir / f'{page:03}.png'
        if not src.is_file():
            continue
        with Image.open(src) as im:
            base = im.convert('RGBA')
        w, h = base.size
        overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        stroke = max(3, int(round(min(w, h) * 0.0045)))
        for idx, reg in enumerate(items, 1):
            x0 = int(round(reg['x'] * w))
            y0 = int(round(reg['y'] * h))
            x1 = min(w - 1, int(round((reg['x'] + reg['w']) * w)))
            y1 = min(h - 1, int(round((reg['y'] + reg['h']) * h)))
            draw.rectangle([x0, y0, x1, y1], fill=(230, 57, 70, 36), outline=(230, 57, 70, 240), width=stroke)
            tag = f'#{idx} ({int(reg["x"]*100)}%,{int(reg["y"]*100)}% {int(reg["w"]*100)}%x{int(reg["h"]*100)}%)'
            ty = max(4, y0 - 26)
            draw.rectangle([x0, ty, min(w - 4, x0 + max(180, len(tag) * 7 + 16)), ty + 22], fill=(230, 57, 70, 230))
            draw.text((x0 + 8, ty + 4), tag, fill=(255, 255, 255, 255))
        merged = Image.alpha_composite(base, overlay).convert('RGB')
        dest = out_dir / f'annotated-p{page:03}.png'
        tmp = dest.with_suffix('.tmp.png')
        merged.save(tmp, format='PNG', optimize=True)
        tmp.replace(dest)
        generated.append({'page': page, 'file': dest.name, 'path': str(dest), 'regions': items})
    return generated


def check_unchanged_pages(base_preview_dir, new_preview_dir, page_count, target_pages, mae_threshold=DEFAULT_UNCHANGED_MAE_THRESHOLD):
    """Verify non-targeted slides did not drift visually after a targeted revision/repair."""
    base_dir = Path(base_preview_dir)
    new_dir = Path(new_preview_dir)
    target_set = {int(p) for p in (target_pages or []) if 1 <= int(p) <= page_count}
    checked_pages = [p for p in range(1, page_count + 1) if p not in target_set]
    details = []
    unexpected = []
    for pno in checked_pages:
        b_path = base_dir / f'{pno:03}.png'
        n_path = new_dir / f'{pno:03}.png'
        if not b_path.is_file() or not n_path.is_file():
            details.append({'page': pno, 'mae': None, 'exact_match': False, 'changed': True, 'error': '缺少对比渲染图'})
            unexpected.append(pno)
            continue
        b_bytes = b_path.read_bytes()
        n_bytes = n_path.read_bytes()
        if hashlib.sha256(b_bytes).hexdigest() == hashlib.sha256(n_bytes).hexdigest():
            details.append({'page': pno, 'mae': 0.0, 'exact_match': True, 'changed': False})
            continue
        with Image.open(b_path) as ib, Image.open(n_path) as inew:
            sb = ib.convert('RGB').resize((320, 180), Image.Resampling.BILINEAR)
            sn = inew.convert('RGB').resize((320, 180), Image.Resampling.BILINEAR)
            pb = sb.tobytes()
            pn = sn.tobytes()
            mae = sum(abs(a - b) for a, b in zip(pb, pn)) / max(1, len(pb))
        changed = mae > mae_threshold
        details.append({'page': pno, 'mae': round(mae, 3), 'exact_match': False, 'changed': changed})
        if changed:
            unexpected.append(pno)
    return {
        'base_preview': str(base_dir),
        'target_pages': sorted(target_set),
        'checked_pages': checked_pages,
        'mae_threshold': mae_threshold,
        'passed': len(unexpected) == 0,
        'changed_unexpected': unexpected,
        'details': details,
    }


def validate_scorecard(scorecard, page_count=None):
    """Validate structured 5-dimension deduction scorecard and normalize computed totals."""
    if not isinstance(scorecard, dict):
        raise ValueError('scorecard 必须是 JSON 对象')
    dims = scorecard.get('dimensions')
    if not isinstance(dims, dict):
        raise ValueError('scorecard 缺少 dimensions 5 维评分')
    norm_dims = {}
    for key in DIMENSION_KEYS:
        if key not in dims:
            raise ValueError(f'scorecard 缺少评分维度：{key}')
        val = dims[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f'评分维度 {key} 必须是数字')
        ival = int(round(val))
        if ival < 0 or ival > 20:
            raise ValueError(f'评分维度 {key} 必须在 0~20 之间')
        norm_dims[key] = ival

    vetoes = scorecard.get('vetoes', [])
    if not isinstance(vetoes, list):
        raise ValueError('scorecard.vetoes 必须是列表')
    norm_vetoes = []
    for v in vetoes:
        if not isinstance(v, dict) or not str(v.get('detail') or '').strip():
            raise ValueError('每条 P0 否决项必须包含 detail 说明')
        page = v.get('page')
        if page is not None:
            page = int(page)
            if page_count and not (1 <= page <= page_count):
                raise ValueError(f'否决项页码越界：{page}')
        norm_vetoes.append({
            'code': str(v.get('code') or 'p0_veto').strip(),
            'page': page,
            'area': str(v.get('area') or '整页').strip(),
            'detail': str(v['detail']).strip(),
        })

    issues = scorecard.get('issues', [])
    if not isinstance(issues, list):
        raise ValueError('scorecard.issues 必须是列表')
    norm_issues = []
    for it in issues:
        if not isinstance(it, dict):
            raise ValueError('scorecard.issues 各项必须是对象')
        fix = str(it.get('fix') or it.get('detail') or '').strip()
        if not fix:
            raise ValueError('每条扣分项必须写出具体修改建议 fix')
        op = str(it.get('op_type') or 'auto').strip()
        if op not in OP_TYPES:
            raise ValueError(f'不支持的操作级别 op_type：{op}')
        pno = it.get('page')
        if pno is not None:
            pno = int(pno)
            if page_count and not (1 <= pno <= page_count):
                raise ValueError(f'扣分项页码越界：{pno}')
        norm_issues.append({
            'page': pno,
            'area': str(it.get('area') or '整页').strip(),
            'dimension': str(it.get('dimension') or '').strip(),
            'deduction': int(round(it.get('deduction', 0) or 0)),
            'op_type': op,
            'fix': fix,
        })

    raw_total = sum(norm_dims.values())
    if raw_total < 100 and not norm_issues and not norm_vetoes:
        raise ValueError('总分低于 100 时，必须至少在 issues 中给出具体扣分证据与位置')
    effective_total = min(raw_total, 59) if norm_vetoes else raw_total
    min_dim = min(norm_dims.values())

    page_scores = scorecard.get('page_scores', [])
    norm_pages = []
    if isinstance(page_scores, list) and page_scores:
        for ps in page_scores:
            if not isinstance(ps, dict) or 'page' not in ps or 'score' not in ps:
                raise ValueError('page_scores 每项必须包含 page 和 score')
            pno = int(ps['page'])
            if page_count and not (1 <= pno <= page_count):
                raise ValueError(f'page_scores 页码越界：{pno}')
            op = str(ps.get('op_type') or 'auto').strip()
            if op not in OP_TYPES:
                op = 'auto'
            norm_pages.append({
                'page': pno,
                'score': max(0, min(100, int(round(ps['score'])))),
                'op_type': op,
                'summary': str(ps.get('summary') or '').strip(),
            })

    weakest_pages = [ps['page'] for ps in sorted(norm_pages, key=lambda x: (x['score'], x['page']))[:2]]
    if not weakest_pages:
        issue_pages = []
        for it in norm_issues:
            if it['page'] is not None and it['page'] not in issue_pages:
                issue_pages.append(it['page'])
        weakest_pages = issue_pages[:2]

    return {
        'round': int(scorecard.get('round', 0)),
        'raw_total': raw_total,
        'total': effective_total,
        'min_dimension': min_dim,
        'dimensions': norm_dims,
        'vetoes': norm_vetoes,
        'issues': norm_issues,
        'page_scores': norm_pages,
        'weakest_pages': weakest_pages,
        'summary': str(scorecard.get('summary') or '').strip(),
        'respect_user_anchors': bool(scorecard.get('respect_user_anchors', True)),
        'proof_checked': bool(scorecard.get('proof_checked', True)),
    }


def pick_best_round(entries):
    if not entries:
        return None
    clean = [e for e in entries if not e.get('scorecard', {}).get('vetoes')]
    pool = clean if clean else entries
    return max(pool, key=lambda e: (e.get('scorecard', {}).get('total', -1), e.get('round', 0)))


def decide_next_step(history, current_entry, optimize_rounds, target_score=DEFAULT_TARGET_SCORE, force_all_rounds=False):
    """Decide whether to continue repairing, stop early, stop at budget, or rollback to best round."""
    all_entries = list(history) + [current_entry]
    cur_sc = current_entry['scorecard']
    cur_round = int(current_entry.get('round', len(history)))
    cur_total = cur_sc['total']
    has_veto = bool(cur_sc['vetoes'])
    min_dim = cur_sc['min_dimension']

    prev_best = pick_best_round(history) if history else None
    best = pick_best_round(all_entries)
    remaining = max(0, int(optimize_rounds) - cur_round)

    regressed = False
    if prev_best is not None:
        pb_sc = prev_best['scorecard']
        if (not pb_sc['vetoes']) and has_veto:
            regressed = True
        elif cur_total < pb_sc['total']:
            regressed = True

    met_target = (not has_veto) and cur_total >= int(target_score) and min_dim >= 16

    if regressed and remaining == 0:
        action = 'rollback_to_best'
        reason = f'第 {cur_round} 轮得分 ({cur_total}) 低于历史最优第 {best["round"]} 轮 ({best["scorecard"]["total"]})，已自动锁定回历史最优版本'
    elif regressed and prev_best is not None and (not prev_best['scorecard']['vetoes']) and prev_best['scorecard']['total'] >= int(target_score):
        action = 'rollback_to_best'
        reason = f'第 {cur_round} 轮退化 ({cur_total} < {prev_best["scorecard"]["total"]}) 且历史最优已达标，回滚到第 {best["round"]} 轮'
    elif met_target and not force_all_rounds:
        action = 'stop_passed'
        reason = f'第 {cur_round} 轮无 P0 否决、总分 {cur_total} ≥ {target_score} 且最低单维 {min_dim} ≥ 16，达标提前结束'
    elif remaining <= 0:
        if best and best['round'] != cur_round:
            action = 'rollback_to_best'
            reason = f'已达最大优化轮次 ({optimize_rounds})，历史第 {best["round"]} 轮得分更高 ({best["scorecard"]["total"]} > {cur_total})，锁定历史最优版本'
        else:
            action = 'stop_max_rounds'
            reason = f'已达设定优化轮次上限 ({optimize_rounds} 轮)，采用第 {cur_round} 轮（{cur_total} 分）'
    elif (not force_all_rounds) and history and (not has_veto):
        prev_total = history[-1]['scorecard']['total']
        if (cur_total - prev_total) < 3 and cur_round >= 1:
            if best and best['round'] != cur_round:
                action = 'rollback_to_best'
                reason = f'连续优化净提升不足 3 分，回滚锁定最优第 {best["round"]} 轮（{best["scorecard"]["total"]} 分）'
            else:
                action = 'stop_stalled'
                reason = f'第 {cur_round} 轮净提升仅 {cur_total - prev_total:+d} 分（< 3 分）且无 P0 缺陷，自动止损避免过度修改'
        else:
            action = 'continue_repair'
            reason = f'第 {cur_round} 轮得分 {cur_total}（目标 {target_score}），聚焦最弱页进入第 {cur_round + 1} 轮定向优化'
    else:
        action = 'continue_repair'
        if force_all_rounds and met_target:
            reason = f'已开启强制跑满轮次，聚焦最弱页进入第 {cur_round + 1}/{optimize_rounds} 轮精修'
        else:
            reason = f'第 {cur_round} 轮得分 {cur_total}（目标 {target_score}），聚焦最弱页进入第 {cur_round + 1} 轮定向优化'

    focus_pages = cur_sc.get('weakest_pages', [])
    recommended_ops = {}
    for ps in cur_sc.get('page_scores', []):
        if ps['page'] in focus_pages:
            recommended_ops[ps['page']] = ps.get('op_type', 'auto')
    for it in cur_sc.get('issues', []):
        if it.get('page') in focus_pages and it['page'] not in recommended_ops:
            recommended_ops[it['page']] = it.get('op_type', 'auto')
    if cur_round >= 1:
        # Round 2+ narrows scope to localized refinement unless a P0 veto demands restructuring.
        veto_pages = {v['page'] for v in cur_sc.get('vetoes', []) if v.get('page')}
        for pno, op in list(recommended_ops.items()):
            if op == 'restructure' and pno not in veto_pages:
                recommended_ops[pno] = 'overlay_native'

    return {
        'action': action,
        'reason': reason,
        'current_round': cur_round,
        'current_score': cur_total,
        'best_round': best['round'] if best else cur_round,
        'best_score': best['scorecard']['total'] if best else cur_total,
        'best_output': best.get('output') if best else current_entry.get('output'),
        'best_version_id': best.get('version_id') if best else current_entry.get('version_id'),
        'rollback_recommended': action == 'rollback_to_best',
        'remaining_rounds': remaining,
        'focus_pages': focus_pages,
        'recommended_ops': recommended_ops,
        'allow_restructure': cur_round == 0 or has_veto,
    }


def record_project_version(folder, p, entry):
    """Upsert a version snapshot into projects/<pid>/versions.json and return updated summary list."""
    folder = Path(folder)
    vpath = folder / 'versions.json'
    versions = []
    if vpath.is_file():
        try:
            versions = json.loads(vpath.read_text(encoding='utf-8'))
        except Exception:
            versions = []
    if not isinstance(versions, list):
        versions = []

    # Backfill existing active output if this project predates v0.4.0 versions tracking
    if not versions and p.get('output') and p.get('output_preview'):
        old_out = folder / p['output']
        old_sha = hashlib.sha256(old_out.read_bytes()).hexdigest() if old_out.is_file() else ''
        if old_sha and old_sha != entry.get('output_sha256'):
            versions.append({
                'id': 'v00-' + old_sha[:8],
                'label': '历史版本',
                'stage': 'deck',
                'job_id': None,
                'round': 0,
                'output': p['output'],
                'output_sha256': old_sha,
                'output_preview': p['output_preview'],
                'contact_sheet': f"{p['output_preview']}/proofs/contact-sheet.png" if (folder / p['output_preview'] / 'proofs/contact-sheet.png').is_file() else None,
                'low_contrast_proof': f"{p['output_preview']}/proofs/low-contrast-proof.png" if (folder / p['output_preview'] / 'proofs/low-contrast-proof.png').is_file() else None,
                'score': None,
                'vetoes': 0,
                'is_best': False,
                'host': p.get('last_host'),
                'image_engine': p.get('last_image_engine'),
                'review_status': p.get('review_status'),
                'created_at': p.get('updated_at', time.time()),
            })

    sha = entry['output_sha256']
    existing = next((v for v in versions if v.get('output_sha256') == sha and v.get('job_id') == entry.get('job_id')), None)
    if existing:
        for k, val in entry.items():
            if val is not None or k in ('is_best',):
                existing[k] = val
        vid = existing['id']
    else:
        idx = len(versions) + 1
        vid = entry.get('id') or f'v{idx:02d}-{sha[:8]}'
        record = {
            'id': vid,
            'label': entry.get('label') or (f"Round {entry.get('round', 0)}" if entry.get('stage') == 'deck' else f"修订 #{idx}"),
            'stage': entry.get('stage', 'deck'),
            'job_id': entry.get('job_id'),
            'round': entry.get('round', 0),
            'output': entry['output'],
            'output_sha256': sha,
            'output_preview': entry['output_preview'],
            'contact_sheet': entry.get('contact_sheet'),
            'low_contrast_proof': entry.get('low_contrast_proof'),
            'before_after': entry.get('before_after'),
            'score': entry.get('score'),
            'vetoes': entry.get('vetoes', 0),
            'dimensions': entry.get('dimensions'),
            'is_best': bool(entry.get('is_best', False)),
            'host': entry.get('host'),
            'image_engine': entry.get('image_engine'),
            'review_status': entry.get('review_status'),
            'change_verification': entry.get('change_verification'),
            'unchanged_pages_check': entry.get('unchanged_pages_check'),
            'created_at': entry.get('created_at', time.time()),
        }
        versions.append(record)

    # Mark single best version among scored entries if any scored
    scored = [v for v in versions if isinstance(v.get('score'), (int, float))]
    if scored:
        clean_scored = [v for v in scored if not v.get('vetoes')]
        pool = clean_scored or scored
        best_v = max(pool, key=lambda v: (v['score'], v.get('created_at', 0)))
        for v in versions:
            v['is_best'] = (v['id'] == best_v['id'])

    tmp = vpath.with_suffix('.tmp')
    tmp.write_text(json.dumps(versions, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(vpath)
    return vid, versions
