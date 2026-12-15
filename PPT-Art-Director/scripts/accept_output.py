"""Verify actual output, repair <a:ea> font slots, render via PowerPoint, generate proof sheets, and archive version."""
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from scripts.fix_pptx_fonts import repair_pptx_east_asian_fonts
from scripts.quality_rounds import (
    build_before_after_sheet,
    build_proof_sheets,
    check_unchanged_pages,
    record_project_version,
)
from scripts.visual_review import validate_review


def _discover_font_hints(folder, job_dir, req):
    opts = (req or {}).get('design_options') or {}
    major_cjk = (opts.get('title_font') or '').strip()
    minor_cjk = (opts.get('body_font') or '').strip()
    art_dir = None
    for cand in (
        (job_dir / 'art-direction.json') if job_dir else None,
        (folder / 'art-direction.json') if folder else None,
    ):
        if cand is not None and cand.is_file():
            art_dir = cand
            break
    return major_cjk, minor_cjk, art_dir


def _check_native_animation(inventory, strategy):
    """Verify OOXML <p:timing> animation presence when strategy requires native animations."""
    pages = inventory.get('pages') or []
    summary = inventory.get('animation_summary') or {}
    total_effects = int(summary.get('total_effects', sum(int(pg.get('animation_effects', 0)) for pg in pages)))
    animated_pages = list(summary.get('animated_pages', [pg['page'] for pg in pages if pg.get('animation_effects', 0) > 0]))
    transition_pages = list(summary.get('transition_pages', [pg['page'] for pg in pages if pg.get('has_transition')]))
    missing_pages = list(summary.get('missing_animation_pages', [pg['page'] for pg in pages if pg.get('animation_effects', 0) == 0]))
    eff_strategy = (strategy or '').strip()
    required = eff_strategy == 'native'
    warnings = []
    if required and total_effects == 0:
        raise ValueError(
            '当前项目动态策略为 native（PowerPoint 原生动画），但输出 PPTX 中未检测到任何原生对象动画'
            '（<p:timing> presetClass=entr/emph/path/exit 数量为 0）。'
            '请通过 PPT Master animation_config.py 编写并校验 animations.json 后重新导出，'
            '或将项目策略显式切为 static 后再提交。'
        )
    if required and missing_pages:
        warnings.append(f'以下页面未写入页内对象动画（允许有意留静，请在放映中确认）：第 {", ".join(str(x) for x in missing_pages)} 页')
    elif eff_strategy in ('hybrid', 'comfyui_first') and total_effects == 0:
        warnings.append('当前底座尚未写入原生对象动画，后续动态导出或精修阶段需补齐')
    return {
        'strategy': eff_strategy or 'unspecified',
        'required': required,
        'passed': (not required) or (total_effects > 0),
        'total_effects': total_effects,
        'animated_pages': animated_pages,
        'transition_pages': transition_pages,
        'missing_animation_pages': missing_pages,
        'warnings': warnings,
    }


def _repair_fonts(path, catalog, major_cjk='', minor_cjk='', art_direction_path=None):
    if not catalog.is_file():
        return {'skipped': True}
    kwargs = {}
    if major_cjk:
        kwargs['major_cjk'] = major_cjk
    if minor_cjk:
        kwargs['minor_cjk'] = minor_cjk
    if art_direction_path is not None:
        kwargs['art_direction_path'] = art_direction_path
    for delay in (0.1, 0.2, 0.4, None):
        try:
            return repair_pptx_east_asian_fonts(path, catalog, **kwargs)
        except OSError as exc:
            code = getattr(exc, 'winerror', None)
            # Windows can report ACCESS_DENIED when replacing an open destination.
            target = getattr(exc, 'filename2', None)
            locked_replace = code == 5 and target is not None and Path(target) == path
            if delay is None or not (code in (32, 33) or locked_replace):
                raise
            time.sleep(delay)


def accept(pid, filename, review_path=None, host=None, image_engine=None, round_index=None, label=None):
    p = app.project(pid)
    folder = app.PROJECTS / pid
    path = app.safe(folder / 'output', filename)
    if path.resolve() == (folder / 'original/source.pptx').resolve():
        raise ValueError('输入与输出不能指向同一文件')
    if path.suffix.lower() != '.pptx' or not path.is_file():
        raise ValueError('需要 output 中真实的 PPTX')
    if hashlib.sha256((folder / 'original/source.pptx').read_bytes()).hexdigest() != p['source_sha256']:
        raise ValueError('原稿散列改变')

    active_jid = p.get('active_job')
    job_dir = (folder / 'jobs' / active_jid) if active_jid else None
    req = app.read_json(job_dir / 'request.json', {}) if job_dir and (job_dir / 'request.json').is_file() else {}
    major_cjk, minor_cjk, art_dir_path = _discover_font_hints(folder, job_dir, req)
    ea_font_fix = _repair_fonts(
        path,
        app.LIBRARY / 'fonts/catalog.json',
        major_cjk=major_cjk,
        minor_cjk=minor_cjk,
        art_direction_path=art_dir_path,
    )
    result = app.subprocess.run(
        [sys.executable, '-X', 'utf8', str(app.SKILL / 'scripts/art_audit.py'), 'inspect', str(path)],
        capture_output=True, text=True, encoding='utf-8', check=True,
    )
    inventory = json.loads(result.stdout)
    if len(inventory['pages']) != p['pages']:
        raise ValueError('输出页数改变，需明确授权后单独处理')
    eff_strategy = (req.get('motion') or {}).get('strategy') or p.get('motion_strategy') or ''
    native_animation_check = _check_native_animation(inventory, eff_strategy)

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    version = digest[:12]
    preview_dir = folder / 'previews' / version
    expected_imgs = [preview_dir / f'{i:03}.png' for i in range(1, p['pages'] + 1)]
    allowed_proofs = {preview_dir / 'contact-sheet.png', preview_dir / 'low-contrast-proof.png'}

    if preview_dir.is_dir() and all(img.is_file() for img in expected_imgs):
        if review_path is None:
            for extra in preview_dir.iterdir():
                if extra.is_file() and extra not in expected_imgs and extra not in allowed_proofs:
                    extra.unlink()
        for img in expected_imgs:
            app.image_info(img)
        count = len(expected_imgs)
    else:
        count = app.render_pptx(path, preview_dir)

    if count != p['pages']:
        raise ValueError('输出实际渲染页数不一致')
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('核验期间输出文件发生变化，请重新核验')
    if hashlib.sha256((folder / 'original/source.pptx').read_bytes()).hexdigest() != p['source_sha256']:
        raise ValueError('核验期间原稿发生变化')

    # Generate contact-sheet.png and low-contrast-proof.png for visual critic & user lightbox
    proofs = build_proof_sheets(preview_dir, count)
    cs_rel = proofs['contact_sheet'].relative_to(folder).as_posix() if proofs['contact_sheet'] else None
    lc_rel = proofs['low_contrast_proof'].relative_to(folder).as_posix() if proofs['low_contrast_proof'] else None

    # Inspect active job for revision_target (unchanged-page guard + before/after proof + change_verification gate)
    rev_target = req.get('revision_target') or {}
    unchanged_check = None
    before_after_rel = None
    base_preview_rel = rev_target.get('base_preview')
    if base_preview_rel:
        base_preview_dir = app.safe(folder, base_preview_rel)
        if base_preview_dir.is_dir():
            target_pages = rev_target.get('target_pages') or []
            if target_pages:
                unchanged_check = check_unchanged_pages(base_preview_dir, preview_dir, count, target_pages)
            if job_dir:
                ba_out = build_before_after_sheet(
                    base_preview_dir, preview_dir, count,
                    job_dir / f'before-after-{version}.png',
                    pages=target_pages or None,
                )
                if ba_out:
                    before_after_rel = ba_out.relative_to(folder).as_posix()

    require_cv = bool(rev_target.get('require_change_verification'))
    report = {
        'package_valid': True,
        'rendered_pages': count,
        'output_sha256': digest,
        'inventory': inventory,
        'ea_font_fix': ea_font_fix,
        'native_animation_check': native_animation_check,
        'previews': [img.relative_to(folder).as_posix() for img in expected_imgs],
        'contact_sheet': cs_rel,
        'low_contrast_proof': lc_rel,
        'before_after': before_after_rel,
        'unchanged_pages_check': unchanged_check,
        'semantic_review': 'pending',
        'visual_review': 'pending',
        'original_preserved': True,
    }

    review = None
    if review_path is not None:
        review = validate_review(folder, path, count, review_path, require_change_verification=require_cv)
        for page in review['pages']:
            expected = expected_imgs[page['page'] - 1]
            if hashlib.sha256(expected.read_bytes()).hexdigest() != page['render_sha256']:
                raise ValueError(f"第 {page['page']} 页的检查截图与最终渲染不一致")

    p.update(
        status='technical_verified',
        output=path.relative_to(folder).as_posix(),
        output_preview=f'previews/{version}',
        contact_sheet=cs_rel,
        low_contrast_proof=lc_rel,
        unchanged_pages_check=unchanged_check,
        native_animation_check=native_animation_check,
        review_status='技术检查已通过；内容与美术检查待完成',
    )
    score_val = None
    veto_count = 0
    dims = None
    change_ver = None
    if review is not None:
        app.write_json(folder / 'visual-check.json', review)
        app.write_json(preview_dir / 'proofs/visual-check.json', review)
        sc = review.get('scorecard')
        if sc:
            score_val = sc.get('total')
            veto_count = len(sc.get('vetoes') or [])
            dims = sc.get('dimensions')
            p['latest_scorecard'] = sc
        change_ver = review.get('change_verification')
        if change_ver is not None:
            p['latest_change_verification'] = change_ver
        anim_suffix = (
            f"；原生动画已写入 {len(native_animation_check['animated_pages'])}/{count} 页"
            f"（共 {native_animation_check['total_effects']} 条）"
            if native_animation_check['total_effects'] > 0 else ''
        )
        review_note = f'静态画面与内容已有逐页检查{anim_suffix}；实际放映未验证'
        if score_val is not None:
            review_note = f'静态画面已核验（自检 {score_val} 分{anim_suffix}）；实际放映未验证'
        p.update(status='static_reviewed', error=None, review_status=review_note)

    stage_name = req.get('stage', 'deck')
    eff_round = round_index if round_index is not None else (review.get('scorecard', {}).get('round', 0) if review and review.get('scorecard') else 0)
    eff_label = label or (
        f'Round {eff_round}' if stage_name == 'deck'
        else (f'修订 · 第{",".join(str(x) for x in rev_target.get("target_pages", []))}页' if rev_target.get('target_pages') else '局部修订')
    )
    vid, versions = record_project_version(folder, p, {
        'label': eff_label,
        'stage': stage_name,
        'job_id': active_jid,
        'round': eff_round,
        'output': p['output'],
        'output_sha256': digest,
        'output_preview': p['output_preview'],
        'contact_sheet': cs_rel,
        'low_contrast_proof': lc_rel,
        'before_after': before_after_rel,
        'score': score_val,
        'vetoes': veto_count,
        'dimensions': dims,
        'host': host or p.get('last_host'),
        'image_engine': image_engine or p.get('last_image_engine'),
        'review_status': p.get('review_status'),
        'change_verification': change_ver,
        'unchanged_pages_check': unchanged_check,
    })
    p['active_version_id'] = vid
    p['versions'] = versions
    report['version_id'] = vid
    app.write_json(folder / 'technical-check.json', report)
    app.save_project(p)
    return report


if __name__ == '__main__':
    print(json.dumps(accept(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=2))
