"""Validate visual-review evidence, optional 5-dimension scorecard, and targeted revision verification."""
import hashlib
import json
from pathlib import Path
from PIL import Image

from scripts.quality_rounds import validate_scorecard


def validate_review(folder, output, count, review_path, require_change_verification=False):
    folder = Path(folder).resolve()
    output = Path(output)
    review = json.loads(Path(review_path).read_text(encoding='utf-8'))
    if review.get('output_sha256') != hashlib.sha256(output.read_bytes()).hexdigest():
        raise ValueError('视觉检查不属于当前 PPTX，请重新渲染并检查')
    if not isinstance(review.get('deck_review'), str) or not review['deck_review'].strip():
        raise ValueError('缺少整套视觉质量比较')
    if review.get('unresolved') != []:
        raise ValueError('美术检查仍有未解决问题')
    pages = review.get('pages', [])
    if not isinstance(pages, list) or len(pages) != count or sorted(p.get('page', 0) for p in pages) != list(range(1, count + 1)):
        raise ValueError('视觉检查必须覆盖全部页面且不可重复')
    seen = set()
    for page in pages:
        if page.get('verdict') != 'pass':
            raise ValueError('存在未通过视觉检查的页面')
        for field in ('observation', 'anchor_relation', 'semantic_review'):
            if not isinstance(page.get(field), str) or not page[field].strip():
                raise ValueError('缺少逐页视觉或内容核对')
        if not isinstance(page.get('repairs'), list):
            raise ValueError('缺少修复记录')
        relative = Path(page.get('render', ''))
        render = (folder / relative).resolve()
        if relative.is_absolute() or not render.is_relative_to(folder) or render in seen or render.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'):
            raise ValueError('最终页预览路径无效或重复')
        seen.add(render)
        if not render.is_file() or hashlib.sha256(render.read_bytes()).hexdigest() != page.get('render_sha256'):
            raise ValueError('预览已改变或缺失，请重新检查')
        with Image.open(render) as image:
            image.verify()

    if 'scorecard' in review and review['scorecard'] is not None:
        review['scorecard'] = validate_scorecard(review['scorecard'], page_count=count)

    cv = review.get('change_verification')
    if require_change_verification:
        valid_str = isinstance(cv, str) and bool(cv.strip())
        valid_list = isinstance(cv, list) and len(cv) > 0 and all(
            (isinstance(x, str) and bool(x.strip()))
            or (isinstance(x, dict) and bool(str(x.get('observed_change') or x.get('detail') or '').strip()))
            for x in cv
        )
        if not (valid_str or valid_list):
            raise ValueError('定向修订必须填写对应用户原话的 change_verification 实渲染核验说明')

    return review
