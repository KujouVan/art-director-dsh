"""Local font assets, glyph coverage, system installation detection, and user-scope font installation."""
from pathlib import Path
import ctypes
import hashlib
import io
import json
import os
import re
import shutil
from PIL import Image, ImageChops, ImageDraw, ImageFont
from fontTools.ttLib import TTFont, TTCollection

_INSTALLED_CACHE = {'stamp': None, 'sizes': {}, 'names': set()}

FONT_TIERS = [
    {'id': 'ppt_content', 'label': '写 PPT 用字', 'desc': '用于实际页面内容：封面主标、内页小标题、正文阅读与中文引文（清晰可读）'},
    {'id': 'decor_only', 'label': '表现型字体', 'desc': '适合海报主标题、破型文字、大号编号、签名与特效短词'},
]

FONT_ROLES = [
    {'id': 'english_title', 'tier': 'ppt_content', 'label': '英文标题', 'desc': '封面英文标题、章节名与节目字标'},
    {'id': 'hero_title', 'tier': 'ppt_content', 'label': '封面大标 / 章节主视觉', 'desc': '强视觉冲击主标题（2–10字），用于封面、章节开幕与核心展示大字'},
    {'id': 'section_subhead', 'tier': 'ppt_content', 'label': '内页小标题 / 栏目标签', 'desc': '中等性格、辨识度高，用于内页标题、分栏抬头、重点卡片锚点'},
    {'id': 'body_reading', 'tier': 'ppt_content', 'label': '正文阅读 / 数据说明', 'desc': '清晰克制、久读不累，用于段落正文、要点清单、图表与表格标签'},
    {'id': 'quote_editorial', 'tier': 'ppt_content', 'label': '中文引文 / 轻叙事批注', 'desc': '书卷气与叙事感，用于中文引文块、文化注释与轻手写眉批'},
    {'id': 'metric_index', 'tier': 'decor_only', 'label': '大号编号 / 英文机能眉标', 'desc': '专攻超大序号（01/04）、KPI指标、侧栏英文微排版与破型背底编号'},
    {'id': 'latin_display_decor', 'tier': 'decor_only', 'label': '英文古典副标 / 刊物残印', 'desc': '用于双语英文副标、复古页码、拱脚铭文与上虚下实底图残字'},
    {'id': 'decor_accent', 'tier': 'decor_only', 'label': '破型残字 / 签名与特效', 'desc': '可用于海报主标题、背景残影、手写签名与主题特效短词'},
]

FONT_SCENES = [
    '工业 / 终末地 / 科幻',
    '浅色编辑 / 通用正文',
    '报刊复古 / 暗调古典',
    '夏日拼贴 / 二次元 / 潮流',
    '国风山水 / 文化叙事',
    '暗黑 / 主题特效',
]

FONT_CATEGORIES = FONT_ROLES

_TIER_LABEL = {t['id']: t['label'] for t in FONT_TIERS}
_TIER_ORDER = {t['id']: i for i, t in enumerate(FONT_TIERS)}
_ROLE_LABEL = {r['id']: r['label'] for r in FONT_ROLES}
_ROLE_ORDER = {r['id']: i for i, r in enumerate(FONT_ROLES)}
_ROLE_TIER = {r['id']: r['tier'] for r in FONT_ROLES}

_CJK_ALIAS_MAP = {
    'source han serif cn': '思源宋体 SemiBold',
    'noto serif sc': '思源宋体 ExtraLight',
    'noto sans sc': '思源黑体 Thin',
    'hywenhei': '汉仪文黑 85W',
    'youshebiaotihei': '优设标题黑',
    'unbounded sans': '无界黑体 Unbounded',
    'stzhongsong': '华文中宋',
    'stkaiti': '华文楷体',
    'fzshuti': '方正舒体',
    'wenyuetype gutifangsong (non-commercial use)': '文悦古体仿宋',
    'fzlantinghei-l-gbk': '方正兰亭细黑 GBK',
    'fzlantingheis-b-gb': '方正兰亭粗黑简',
    'fzlantingheis-hc-gb': '方正兰亭特黑扁简',
    'fzzhengheis-b-gb': '方正正粗黑简体',
    'fzyihei-m20s': '方正艺黑简体',
    'fzfangsong-z02s': '方正仿宋简体',
    'fznew shusong-z10t': '方正新书宋繁体',
    'fzxianyishutijf': '方正献逸简繁',
    'fzyingbixingshu-s16_ys': '方正硬笔行书',
    'fzsj-duindxcbz-ys': '方正小爱心体',
    'hyshangweishoushuw': '汉仪尚魏手书',
    'hyguoqiangxingshuw': '汉仪国强行书',
    'hylizhengenxiaokaiw': '汉仪萤火虫小楷',
    'hyxiaosongjilangti': '汉仪小宋',
    'hy yiyqxj': '汉仪易烊千玺体',
    'hypxiaoqhjf': '汉仪小情话',
    'aajianhaoti': 'Aa 剑豪体',
    'slidefont-boom': '潮酷重磅 Boom',
    'baotuxiaobaiti': '包图小白体',
    'qtxiaotu': '千图小兔体',
    'elmerfont': '日系豆豆体',
    'poprumcute': '可爱少女体',
    'miaoxiaojiej': '喵小姐体',
    'chenfengjw': '晨风体',
    'cktkingkong': '金刚粗黑',
    'iekie-weilaiti': '义启未来体',
    'iekie xinsongti': '义启新宋体',
    'iekie xingkongzhiyi': '义启星空之翼',
    'inpin nanzhengbeizhannzbzti': '印品南征北战体',
    'mf qingshu (noncommercial)': '造字工房情书体',
    'hatian-jingzhi': '神韵哈天精致体',
    'kfhimaji': 'KF 手写体',
    'wangzhenongyaoti': '王泽农妖体（火）',
    'zihun24hao-zhenhunshoushu': '字魂镇魂手书',
    'zihun39hao-feizhaikuaileti': '字魂肥宅快乐体',
    'zihun48hao-bantianyunmeiheishoushu': '字魂半天云魅黑手书',
    'reeji-chao-haoxiagbt-flash': '潮字社豪侠手书',
    '3dkirieji': '3D 剪纸体',
    'ankokuzombic': '暗黑僵尸体',
    'nsqk': '南山秋楷',
}


def _clean_source_cn(entry):
    for src in reversed(entry.get('sources') or []):
        stem = Path(src).stem
        stem = re.sub(r'\.(ttf|otf|ttc)$', '', stem, flags=re.IGNORECASE)
        stem = re.sub(r'\(\d+\)$', '', stem).strip(' ._-')
        if any('\u4e00' <= ch <= '\u9fff' for ch in stem):
            return stem
    return ''


def _infer_cjk_roles_and_traits(low, blob, weight, role):
    traits = []
    if any(k in low for k in ('hc-gb', '扁')):
        traits.extend(['特粗', '扁宽', '硬朗'])
    elif low in ('inpin nanzhengbeizhannzbzti', 'youshebiaotihei'):
        traits.extend(['粗重', '前倾', '切角'])
    elif low in ('slidefont-boom', 'cktkingkong'):
        traits.extend(['超粗', '块面张力', '醒目'])
    elif low == 'hywenhei':
        traits.extend(['粗重', '宽字面', '几何黑体'])
    elif low == 'source han serif cn':
        traits.extend(['半粗', '高反差衬线', '端庄'])
    elif any(k in blob for k in ('shoushu', 'xingshu', 'jianhao', 'haoxia', '手书', '行书', '剑豪')):
        traits.extend(['毛笔飞白', '锋利动势', '强情绪'])
    elif low in ('fzzhengheis-b-gb', 'fzlantingheis-b-gb'):
        traits.extend(['中粗', '平直干练', '高扫读'])
    elif low in ('fzyihei-m20s', 'iekie-weilaiti'):
        traits.extend(['几何切角', '现代科技'])
    elif low in ('baotuxiaobaiti', 'qtxiaotu', 'elmerfont', 'poprumcute', 'miaoxiaojiej'):
        traits.extend(['圆润亲和', '轻松活泼'])
    elif any(k in blob for k in ('fangsong', 'shusong', 'xiaosong', 'zhongsong', 'xinsong', '宋', '仿宋')):
        traits.extend(['修长衬线', '书卷气'])
    elif any(k in blob for k in ('kaiti', 'shuti', 'xiaokai', 'xianyishuti', 'yingbi', '楷', '舒体')):
        traits.extend(['清秀手写', '人文温度'])
    elif weight < 300:
        traits.extend(['极细轻量', '通透残影'])
    else:
        traits.extend(['匀称细黑', '清爽易读'])

    roles = [role]
    if low in ('hywenhei', 'fzlantingheis-hc-gb', 'cktkingkong', 'inpin nanzhengbeizhannzbzti'):
        roles = ['hero_title', 'section_subhead']
    elif low == 'source han serif cn':
        roles = ['hero_title', 'section_subhead', 'quote_editorial']
    elif low in ('youshebiaotihei', 'slidefont-boom', 'hyshangweishoushuw', 'hyguoqiangxingshuw', 'aajianhaoti', 'zihun24hao-zhenhunshoushu', 'zihun48hao-bantianyunmeiheishoushu', 'reeji-chao-haoxiagbt-flash'):
        roles = ['hero_title', 'section_subhead', 'decor_accent'] if low in ('youshebiaotihei', 'inpin nanzhengbeizhannzbzti') else ['hero_title', 'decor_accent']
    elif low in ('fzzhengheis-b-gb', 'fzlantingheis-b-gb', 'fzyihei-m20s', 'iekie-weilaiti', 'hyxiaosongjilangti', 'stzhongsong', 'baotuxiaobaiti', 'qtxiaotu'):
        roles = ['section_subhead', 'hero_title']
    elif role == 'quote_editorial':
        roles = ['quote_editorial', 'section_subhead']
    elif role == 'decor_accent' and weight >= 300:
        roles = ['decor_accent', 'hero_title']
    return roles, traits


def _infer_latin_roles_and_traits(low, sub, weight, role):
    traits = []
    if any(k in low for k in ('bebas', 'morganite')) or 'condensed' in sub or 'compressed' in sub:
        traits.extend(['窄长高挑', '大写紧凑'])
    elif any(k in low for k in ('aldrich', 'machine56', 'posterama', 'stencil', 'pixel', 'ubuntu mono')):
        traits.extend(['方正机能', '科技折角'])
    elif any(k in low for k in ('abril', 'baskerville', 'almendra', 'ancient', 'chomsky')):
        traits.extend(['高反差衬线', '古典刊头'])
    elif role == 'decor_accent':
        traits.extend(['连笔手写' if 'script' in low or 'signature' in low else '强风格装饰'])
    else:
        traits.extend(['现代几何', '粗重醒目' if weight >= 600 else '干净克制'])

    roles = [role]
    if role == 'english_title':
        roles = ['english_title', 'metric_index']
        if low in ('abril fatface',):
            roles.append('latin_display_decor')
    elif low in ('almendra', 'open baskerville 0.0.53'):
        roles = ['body_reading', 'latin_display_decor']
    elif role == 'metric_index':
        roles = ['metric_index', 'english_title']
    elif role == 'latin_display_decor':
        roles = ['latin_display_decor', 'english_title']
    return roles, traits


def classify_font(entry):
    """Classify a font by PPT placement/role, applicable scenes, and usage tip."""
    fam = (entry.get('family') or '').strip()
    full = (entry.get('full_name') or fam).strip()
    sub = (entry.get('subfamily') or '').strip().lower()
    low = fam.lower()
    src_cn = _clean_source_cn(entry)
    blob = f'{low} {full.lower()} {sub} {src_cn.lower()}'
    cjk = int(entry.get('cjk_glyphs') or 0)
    weight = int(entry.get('weight') or 400)

    if cjk >= 500:
        alias = _CJK_ALIAS_MAP.get(low) or src_cn
        if low == 'hywenhei' and '原神' in src_cn:
            alias = '原神字体 · 汉仪文黑 85W'
        display = f'{alias} ({full})' if alias and alias.lower() not in full.lower() else full

        # 1. Body reading Chinese fonts (clear, balanced, comfortable for paragraphs/data)
        if low in (
            'fzlantinghei-l-gbk', 'unbounded sans', 'wenyuetype gutifangsong (non-commercial use)',
            'fzfangsong-z02s', 'fznew shusong-z10t', 'iekie xinsongti',
        ):
            role = 'body_reading'
            if 'fangsong' in low or 'shusong' in low or 'song' in low:
                scenes = ['报刊复古 / 暗调古典', '国风山水 / 文化叙事', '浅色编辑 / 通用正文']
                tip = '位置：正文段落、档案说明与文化叙事页；自带出版刊物书卷感，适合中长段阅读'
            else:
                scenes = ['浅色编辑 / 通用正文', '工业 / 终末地 / 科幻', '报刊复古 / 暗调古典']
                tip = '位置：内页正文、要点清单与数据图注主力；字形清爽干净、字库全，久读不累'
        # 2. Ultra-thin CJK fonts -> background/oversized decor only
        elif low in ('noto sans sc', 'noto serif sc') and weight < 300:
            role = 'decor_accent'
            scenes = ['浅色编辑 / 通用正文', '报刊复古 / 暗调古典']
            tip = f'当前文件仅含 {weight} 极细字重：适合超大号浅灰背景残字或轻盈副标，勿用于小字号正文'
        # 3. Hero display Chinese headlines (strong punchy cover / chapter titles)
        elif low in (
            'hywenhei', 'fzlantingheis-hc-gb', 'source han serif cn', 'youshebiaotihei',
            'slidefont-boom', 'cktkingkong', 'inpin nanzhengbeizhannzbzti',
            'hyshangweishoushuw', 'hyguoqiangxingshuw', 'aajianhaoti',
            'zihun24hao-zhenhunshoushu', 'zihun48hao-bantianyunmeiheishoushu',
            'reeji-chao-haoxiagbt-flash',
        ):
            role = 'hero_title'
            if low == 'source han serif cn':
                scenes = ['报刊复古 / 暗调古典', '国风山水 / 文化叙事', '浅色编辑 / 通用正文']
                tip = '位置：封面主标题与章节大字；半粗高反差宋体（2万+全字），压得住复古/暗场/纪实大画面'
            elif low in ('hywenhei', 'fzlantingheis-hc-gb', 'cktkingkong', 'inpin nanzhengbeizhannzbzti'):
                scenes = ['工业 / 终末地 / 科幻', '夏日拼贴 / 二次元 / 潮流']
                tip = '位置：封面大标题、核心结论与粗重工业标语；笔画扎实醒目，勿用来排长段正文'
            elif low in ('youshebiaotihei', 'slidefont-boom'):
                scenes = ['夏日拼贴 / 二次元 / 潮流', '工业 / 终末地 / 科幻']
                tip = '位置：高动势封面主标与二次元/活动大标题；自带速度与张力，建议配 2–8 字短标题'
            else:
                scenes = ['国风山水 / 文化叙事', '暗黑 / 主题特效', '报刊复古 / 暗调古典']
                tip = '位置：国风/戏剧章节开幕主标与情绪大字；毛笔锋芒感极强，严格限于 2–6 字短标题'
        # 4. Inner-slide subheads & section callouts
        elif low in (
            'fzzhengheis-b-gb', 'fzlantingheis-b-gb', 'fzyihei-m20s', 'iekie-weilaiti',
            'hyxiaosongjilangti', 'stzhongsong', 'baotuxiaobaiti', 'qtxiaotu',
        ):
            role = 'section_subhead'
            if low in ('fzzhengheis-b-gb', 'fzlantingheis-b-gb', 'iekie-weilaiti'):
                scenes = ['工业 / 终末地 / 科幻', '浅色编辑 / 通用正文']
                tip = '位置：内页页面标题、分栏小标题与机能卡片抬头；比正文重一档、清晰利落不抢风头'
            elif low in ('hyxiaosongjilangti', 'stzhongsong'):
                scenes = ['报刊复古 / 暗调古典', '国风山水 / 文化叙事']
                tip = '位置：刊物/文化类内页小标与章节导语；稳重优雅，与正文细黑形成衬线/无衬线反差'
            else:
                scenes = ['夏日拼贴 / 二次元 / 潮流', '浅色编辑 / 通用正文']
                tip = '位置：轻松主题、二次元与年轻品牌内页小标题/标签；自带亲和艺术感'
        # 5. Editorial quotes, poetic notes & refined handwriting
        elif low in (
            'stkaiti', 'fzshuti', 'fzxianyishutijf', 'fzyingbixingshu-s16_ys',
            'hylizhengenxiaokaiw', '汉仪柏青体简', 'chenfengjw', 'mf qingshu (noncommercial)',
            'hatian-jingzhi', 'hy yiyqxj', 'kfhimaji', 'nsqk',
        ):
            role = 'quote_editorial'
            scenes = ['国风山水 / 文化叙事', '报刊复古 / 暗调古典', '夏日拼贴 / 二次元 / 潮流']
            tip = '位置：引文金句、文化批注、轻手写眉批与故事化小标题；点到为止，避免整页密集长段落'
        # 6. Playful / horror / strong-style display accents
        else:
            role = 'decor_accent'
            if any(k in blob for k in ('zombic', 'kirieji', 'wangzhe', '火')):
                scenes = ['暗黑 / 主题特效', '夏日拼贴 / 二次元 / 潮流']
                tip = '位置：强主题特效封面词、破型装饰字或怪谈/视觉张力点缀；严禁用于常规正文'
            else:
                scenes = ['夏日拼贴 / 二次元 / 潮流']
                tip = '位置：二次元/萌趣贴纸短词、弹幕标签与视觉彩蛋；仅作局部趣味点缀'

        roles, traits = _infer_cjk_roles_and_traits(low, blob, weight, role)
        tier = _ROLE_TIER[role]
        return {
            'usage_tier': tier,
            'usage_tier_label': _TIER_LABEL[tier],
            'role': role,
            'role_label': _ROLE_LABEL[role],
            'roles': roles,
            'role_labels': [_ROLE_LABEL[r] for r in roles if r in _ROLE_LABEL],
            'traits': traits,
            'category': role,
            'category_label': _ROLE_LABEL[role],
            'suggested_roles': roles,
            'scenes': scenes,
            'usage_tip': tip,
            'script': 'cjk',
            'display_name': display,
        }

    # --- Latin-only fonts (cjk_glyphs < 500) ---
    display = full
    sans = {'montserrat', 'outfit', 'coolvetica', 'trip sans'}
    title_faces = {'bebas neue', 'abril fatface', 'aldrich', 'morganite', 'tipo press',
                   'posterama2001w04-bold', 'coiny', '429-cai978', 'broshk', 'zqkfreefont'}
    if low in title_faces or (low in sans and (weight >= 600 or 'condensed' in sub or 'crammed' in sub)):
        role = 'english_title'
        scenes = []
        tip = '适合英文主标题、章节名和短句。'
    elif low in sans or low.startswith('open baskerville') or low in {'almendra', 'ubuntu mono'}:
        role = 'body_reading'
        scenes = []
        tip = '适合英文段落、图注与数据说明。'
    elif any(k in low for k in ('machine56', 'stencil', 'pixel', 'facon', 'edix', 'codystar', 'yorstat', '连筋')):
        role = 'metric_index'
        scenes = []
        tip = '适合短编号、科技风标签与局部强调。'
    elif low in {'ancient', 'chomsky', 'ulminost trial', 'matgard', 'tragicastle', 'ghelisyah free version'}:
        role = 'latin_display_decor'
        scenes = []
        tip = '适合复古副标、铭文和海报局部用字。'
    # 4. Signature scripts, horror & special-effect display accents
    else:
        role = 'decor_accent'
        if any(k in blob for k in ('horror', 'zombie', 'blood', 'slaughter', 'halloween', 'vampire', 'gore', 'defiler', 'grave', 'spook', 'pumpkin', 'danger', 'eater', 'mortified', 'rock slayers')):
            scenes = ['暗黑 / 主题特效']
            tip = '装饰用途：暗黑/恐怖/摇滚主题封面英文特效词；仅限强风格主题装饰，禁用常规汇报页'
        else:
            scenes = ['夏日拼贴 / 二次元 / 潮流', '报刊复古 / 暗调古典']
            tip = '装饰用途：海报角落手写英文签名、情绪短词叠压与杂志点缀；仅限 1–3 个装饰词，禁排长句'

    roles, traits = _infer_latin_roles_and_traits(low, sub, weight, role)
    tier = _ROLE_TIER[role]
    return {
        'usage_tier': tier,
        'usage_tier_label': _TIER_LABEL[tier],
        'role': role,
        'role_label': _ROLE_LABEL[role],
        'roles': roles,
        'role_labels': [_ROLE_LABEL[r] for r in roles if r in _ROLE_LABEL],
        'traits': traits,
        'category': role,
        'category_label': _ROLE_LABEL[role],
        'suggested_roles': roles,
        'scenes': scenes,
        'usage_tip': tip,
        'script': 'latin',
        'display_name': display,
    }


def _default_system_font_dirs():
    dirs = []
    windir = os.environ.get('WINDIR')
    if windir:
        dirs.append(Path(windir) / 'Fonts')
    localappdata = os.environ.get('LOCALAPPDATA')
    if localappdata:
        dirs.append(Path(localappdata) / 'Microsoft' / 'Windows' / 'Fonts')
    return [d for d in dirs if d.is_dir()]


def _registry_font_names():
    names = set()
    if os.name != 'nt':
        return names
    try:
        import winreg
    except ImportError:
        return names
    subkey = r'Software\Microsoft\Windows NT\CurrentVersion\Fonts'
    suffix_re = re.compile(r'\s*\((TrueType|OpenType|All res)\)\s*$', re.IGNORECASE)
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, subkey) as key:
                idx = 0
                while True:
                    try:
                        val_name, _, _ = winreg.EnumValue(key, idx)
                        idx += 1
                        cleaned = suffix_re.sub('', val_name).strip().lower()
                        if cleaned:
                            for part in cleaned.split('&'):
                                p = part.strip()
                                if p:
                                    names.add(p)
                    except OSError:
                        break
        except OSError:
            continue
    return names


def _installed_index(font_dirs=None, reg_names=None):
    if font_dirs is not None:
        sizes = {}
        for d in font_dirs:
            d = Path(d)
            if not d.is_dir():
                continue
            for f in d.iterdir():
                if f.is_file() and f.suffix.lower() in ('.ttf', '.otf', '.ttc'):
                    try:
                        sizes.setdefault(f.stat().st_size, []).append(f)
                    except OSError:
                        continue
        return {'sizes': sizes, 'names': {n.lower() for n in (reg_names or set())}}

    dirs = _default_system_font_dirs()
    stamp = tuple((str(d), d.stat().st_mtime_ns) for d in dirs)
    if _INSTALLED_CACHE['stamp'] == stamp:
        return _INSTALLED_CACHE
    sizes = {}
    for d in dirs:
        try:
            for f in d.iterdir():
                if f.is_file() and f.suffix.lower() in ('.ttf', '.otf', '.ttc'):
                    try:
                        sizes.setdefault(f.stat().st_size, []).append(f)
                    except OSError:
                        continue
        except OSError:
            continue
    names = _registry_font_names()
    _INSTALLED_CACHE.update(stamp=stamp, sizes=sizes, names=names)
    return _INSTALLED_CACHE


def invalidate_installed_cache():
    _INSTALLED_CACHE['stamp'] = None


def is_entry_installed(root, entry, font_dirs=None, reg_names=None):
    idx = _installed_index(font_dirs=font_dirs, reg_names=reg_names)
    rel_file = entry.get('file')
    if rel_file:
        try:
            lib_file = (Path(root).resolve() / rel_file).resolve()
            if lib_file.is_file():
                size = lib_file.stat().st_size
                for candidate in idx['sizes'].get(size, ()):
                    try:
                        if hashlib.sha256(candidate.read_bytes()).hexdigest() == entry.get('sha256'):
                            return True
                    except OSError:
                        continue
        except OSError:
            pass
    for key in ('full_name', 'family', 'postscript_name'):
        val = (entry.get(key) or '').strip().lower()
        if val and val in idx['names']:
            return True
    return False


def mark_representatives(fonts):
    groups = {}
    for f in fonts:
        family = f['family'].strip().casefold()
        style = f.get('subfamily', '').strip().casefold()
        weight = f.get('weight') or 400
        target = weight
        key = (family, f.get('full_name'), style, weight, f.get('cjk_glyphs'), f.get('variable'))
        if family in {'montserrat', 'outfit', 'morganite', 'trip sans'}:
            target = 300 if weight <= 300 else 400 if weight <= 500 else 800
            key = (family, 'italic' in style or 'oblique' in style, target)
        score = (abs(weight - target), not f.get('installed'), f['id'])
        groups.setdefault(key, []).append((score, f))
    for group in groups.values():
        representative = min(group, key=lambda pair: pair[0])[1]['id']
        for _, font in group:
            font['representative_id'] = representative


def verify_font_render(path, face_index=0, cjk_glyphs=0):
    """Verify that a font file has intact core tables and actually draws visible ink pixels."""
    path = Path(path)
    table_warning = False
    try:
        with TTFont(path, fontNumber=face_index) as tt:
            for tag in ('head', 'hhea', 'maxp', 'cmap'):
                if tag in tt:
                    _ = tt[tag]
            cmap = tt.getBestCmap() or {}
    except Exception:
        table_warning = True
        cmap = {}

    if cjk_glyphs >= 500:
        sample = '平面设计阿米娅123'
    else:
        ascii_chars = ''.join(chr(c) for c in sorted(cmap) if 33 <= c <= 126)[:10]
        sample = ascii_chars or 'AMIYA 0123'

    bg_color = (237, 241, 238)
    try:
        bg_im = Image.new('RGB', (420, 120), bg_color)
        im = bg_im.copy()
        draw = ImageDraw.Draw(im)
        fnt = ImageFont.truetype(str(path), 48, index=face_index)
        draw.text((20, 30), sample, font=fnt, fill=(24, 43, 50))
        has_ink = ImageChops.difference(im, bg_im).getbbox() is not None
    except Exception:
        has_ink = False

    if not has_ink:
        note = '预览空白，无法画出实际文字；请先验证 PowerPoint 实际显示后再考虑用于成品'
    elif table_warning:
        note = '可画出文字，但字表头含非标准额外字节，成品建议核验 PowerPoint 实际显示'
    else:
        note = ''
    return {'render_ok': bool(has_ink), 'table_warning': table_warning, 'render_note': note}


def audit_catalog_renders(root):
    """Populate render_ok / table_warning / render_note into catalog.json entries."""
    root = Path(root).resolve()
    raw_path = root / 'catalog.json'
    if not raw_path.is_file():
        return {'checked': 0, 'render_failed': []}
    data = json.loads(raw_path.read_text(encoding='utf-8'))
    failed = []
    changed = False
    for entry in data.get('fonts', []):
        fpath = font_path(root, entry)
        status = verify_font_render(fpath, entry.get('face_index', 0), entry.get('cjk_glyphs', 0))
        for k, v in status.items():
            if entry.get(k) != v:
                entry[k] = v
                changed = True
        if not status['render_ok']:
            failed.append(entry.get('family') or entry['id'])
    if changed:
        tmp = root / 'catalog.tmp'
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp.replace(raw_path)
    return {'checked': len(data.get('fonts', [])), 'render_failed': failed}


def _read_overrides(root):
    ov_path = Path(root) / 'overrides.json'
    if not ov_path.is_file():
        return {}
    try:
        data = json.loads(ov_path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_font_override(root, fid, roles=None, traits=None, usable_override=None):
    """Save user-curated multi-role tags, visual traits, or usability override for a font."""
    root = Path(root).resolve()
    cat_before = catalog(root)
    target = next((f for f in cat_before['fonts'] if f['id'] == fid), None)
    if target is None:
        raise ValueError('未知字体')
    overrides = _read_overrides(root)
    cur = dict(overrides.get(fid, {}))

    if roles is not None:
        if not isinstance(roles, list) or not roles or not all(isinstance(r, str) and r in _ROLE_LABEL for r in roles):
            raise ValueError('请至少保留一个有效的用途标签')
        dedup_roles = list(dict.fromkeys(roles))
        cur['roles'] = dedup_roles
    if traits is not None:
        if not isinstance(traits, list) or not all(isinstance(t, str) for t in traits):
            raise ValueError('字形特点须为文字列表')
        cur['traits'] = [t.strip() for t in traits if t.strip()][:8]
    if usable_override is not None:
        if usable_override == 'auto':
            cur.pop('usable_override', None)
        else:
            cur['usable_override'] = bool(usable_override)

    overrides[fid] = cur
    tmp = root / 'overrides.tmp'
    tmp.write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(root / 'overrides.json')
    updated = catalog(root)
    return next(f for f in updated['fonts'] if f['id'] == fid)


def catalog(root, font_dirs=None, reg_names=None):
    root = Path(root)
    path = root / 'catalog.json'
    data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'schema': 1, 'fonts': [], 'errors': []}
    overrides = _read_overrides(root)
    fonts = []
    for f in data.get('fonts', []):
        item = dict(f)
        item.setdefault('render_ok', True)
        item.setdefault('table_warning', False)
        item.setdefault('render_note', '')
        item['installed'] = is_entry_installed(root, item, font_dirs=font_dirs, reg_names=reg_names)
        info = classify_font(item)
        item.update(info)
        fonts.append(item)
    mark_representatives(fonts)
    for item in fonts:
        ov = overrides.get(item['id']) or overrides.get(item.get('representative_id', ''))
        if not ov:
            item['user_overridden'] = False
            continue
        item['user_overridden'] = True
        if ov.get('roles'):
            valid_roles = [r for r in ov['roles'] if r in _ROLE_LABEL]
            if valid_roles:
                primary = valid_roles[0]
                tier = 'ppt_content' if any(_ROLE_TIER.get(r) == 'ppt_content' for r in valid_roles) else 'decor_only'
                item['role'] = primary
                item['role_label'] = _ROLE_LABEL[primary]
                item['category'] = primary
                item['category_label'] = _ROLE_LABEL[primary]
                item['roles'] = valid_roles
                item['role_labels'] = [_ROLE_LABEL[r] for r in valid_roles]
                item['suggested_roles'] = valid_roles
                item['usage_tier'] = tier
                item['usage_tier_label'] = _TIER_LABEL[tier]
        if 'traits' in ov:
            item['traits'] = ov['traits']
        if 'usable_override' in ov:
            item['render_ok'] = bool(ov['usable_override'])

    fonts.sort(key=lambda x: (0 if x.get('render_ok', True) else 1, _TIER_ORDER.get(x['usage_tier'], 99), _ROLE_ORDER.get(x['role'], 99), 0 if x['script'] == 'cjk' else 1, x['display_name'].lower(), x.get('weight') or 400))
    rep_ok = [f for f in fonts if f.get('installed') and f.get('render_ok', True) and f['representative_id'] == f['id']]
    return {
        **data,
        'tiers': FONT_TIERS,
        'roles': FONT_ROLES,
        'scenes': FONT_SCENES,
        'categories': FONT_ROLES,
        'content_font_ids': [f['id'] for f in rep_ok if any(_ROLE_TIER.get(r) == 'ppt_content' for r in f.get('roles', [f['role']]))],
        'decor_font_ids': [f['id'] for f in rep_ok if any(_ROLE_TIER.get(r) == 'decor_only' for r in f.get('roles', [f['role']]))],
        'fonts': fonts,
    }


def font_path(root, entry):
    root = Path(root).resolve()
    path = (root / entry['file']).resolve()
    if not path.is_relative_to(root / 'files') or not path.is_file():
        raise ValueError('字体文件不在库内或已缺失')
    if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
        raise ValueError('字体文件已改变，请重新导入')
    return path


def inspect_file(path):
    collection = TTCollection(path) if path.suffix.lower() == '.ttc' else None
    fonts = collection.fonts if collection else [TTFont(path)]
    try:
        for index, font in enumerate(fonts):
            name = font['name']
            cmap = font.getBestCmap() or {}
            family = name.getDebugName(16) or name.getDebugName(1) or path.stem
            yield {'face_index': index, 'family': family,
                   'subfamily': name.getDebugName(17) or name.getDebugName(2),
                   'full_name': name.getDebugName(4) or family,
                   'postscript_name': name.getDebugName(6),
                   'weight': font['OS/2'].usWeightClass if 'OS/2' in font else None,
                   'embedding_fsType': font['OS/2'].fsType if 'OS/2' in font else None,
                   'cjk_glyphs': sum(0x4E00 <= c <= 0x9FFF for c in cmap),
                   'latin_basic': all(ord(c) in cmap for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'),
                   'variable': 'fvar' in font,
                   'license_text': name.getDebugName(13), 'license_url': name.getDebugName(14),
                   'rights_status': 'unverified', 'suggested_roles': []}
    finally:
        for font in fonts:
            font.close()
        if collection:
            collection.close()


def import_fonts(source, root):
    source, root = Path(source).resolve(), Path(root).resolve()
    if not source.is_dir() or source == root or source.is_relative_to(root):
        raise ValueError('请选择库外的字体来源目录')
    raw_path = root / 'catalog.json'
    result = json.loads(raw_path.read_text(encoding='utf-8')) if raw_path.exists() else {'schema': 1, 'fonts': [], 'errors': []}
    known = {f['id']: f for f in result['fonts']}
    errors = []
    for path in sorted(source.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in ('.ttf', '.otf', '.ttc'):
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        try:
            faces = list(inspect_file(path))
            target = root / 'files' / (digest + path.suffix.lower())
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(path, target)
            for face in faces:
                fid = digest + '-' + str(face['face_index'])
                if fid in known:
                    entry = known[fid]
                else:
                    health = verify_font_render(target, face['face_index'], face['cjk_glyphs'])
                    entry = dict(face, **health, id=fid, sha256=digest, file=target.relative_to(root).as_posix(), sources=[])
                    known[fid] = entry
                if str(path) not in entry['sources']:
                    entry['sources'].append(str(path))
        except Exception as exc:
            errors.append({'source': str(path), 'error': str(exc)})
    result.update(fonts=list(known.values()), errors=errors)
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / 'catalog.tmp'
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(root / 'catalog.json')
    return catalog(root)


def install_font(root, fid, user_fonts_dir=None, register_system=None):
    """Install a cataloged font into the current user's Windows Fonts directory (no admin required)."""
    entries = catalog(root, font_dirs=[user_fonts_dir] if user_fonts_dir else None)['fonts']
    entry = next((f for f in entries if f['id'] == fid), None)
    if entry is None:
        raise ValueError('未知字体')
    src = font_path(root, entry)
    if user_fonts_dir is None:
        if os.name != 'nt':
            raise ValueError('仅支持在 Windows 上安装用户级字体')
        localappdata = os.environ.get('LOCALAPPDATA')
        if not localappdata:
            raise ValueError('未找到 LOCALAPPDATA 目录，无法安装用户级字体')
        dest_dir = Path(localappdata) / 'Microsoft' / 'Windows' / 'Fonts'
    else:
        dest_dir = Path(user_fonts_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    safe_stem = re.sub(r'[^A-Za-z0-9._-]+', '_', entry.get('postscript_name') or entry.get('family') or 'font').strip('_') or 'font'
    dest = dest_dir / f"{safe_stem}-{entry['sha256'][:12]}{src.suffix.lower()}"
    if not dest.exists():
        tmp = dest.with_suffix(dest.suffix + '.tmp')
        shutil.copy2(src, tmp)
        tmp.replace(dest)

    do_register = (os.name == 'nt' and user_fonts_dir is None) if register_system is None else bool(register_system)
    if do_register:
        import winreg
        label_kind = 'OpenType' if src.suffix.lower() in ('.otf', '.ttc') else 'TrueType'
        reg_label = f"{entry.get('full_name') or entry['family']} ({label_kind})"
        subkey = r'Software\Microsoft\Windows NT\CurrentVersion\Fonts'
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            winreg.SetValueEx(key, reg_label, 0, winreg.REG_SZ, str(dest))
        try:
            ctypes.windll.gdi32.AddFontResourceW(str(dest))
            HWND_BROADCAST = 0xFFFF
            WM_FONTCHANGE = 0x001D
            SMTO_ABORTIFHUNG = 0x0002
            result_ptr = ctypes.c_ulong()
            ctypes.windll.user32.SendMessageTimeoutW(
                HWND_BROADCAST, WM_FONTCHANGE, 0, 0, SMTO_ABORTIFHUNG, 1000, ctypes.byref(result_ptr)
            )
        except Exception:
            pass
    invalidate_installed_cache()
    return {
        'id': fid,
        'family': entry['family'],
        'full_name': entry.get('full_name') or entry['family'],
        'installed': True,
        'installed_path': str(dest),
    }


def install_all_fonts(root, user_fonts_dir=None, register_system=None):
    """Install all uninstalled cataloged fonts into the current user's Windows Fonts directory."""
    entries = catalog(root, font_dirs=[user_fonts_dir] if user_fonts_dir else None)['fonts']
    installed_ids = []
    seen_files = set()
    for entry in entries:
        if entry.get('installed'):
            continue
        key = entry.get('file') or entry['id']
        if key in seen_files:
            installed_ids.append(entry['id'])
            continue
        install_font(root, entry['id'], user_fonts_dir=user_fonts_dir, register_system=register_system)
        seen_files.add(key)
        installed_ids.append(entry['id'])
    return {'installed_count': len(installed_ids), 'installed_ids': installed_ids}


def check_text(root, fid, text, font_dirs=None, reg_names=None):
    entry = next((f for f in catalog(root, font_dirs=font_dirs, reg_names=reg_names)['fonts'] if f['id'] == fid), None)
    if entry is None:
        raise ValueError('未知字体')
    path = font_path(root, entry)
    with TTFont(path, fontNumber=entry['face_index']) as font:
        cmap = font.getBestCmap() or {}
        missing = ''.join(sorted({c for c in text if not c.isspace() and ord(c) not in cmap}))
    installed = bool(entry.get('installed'))
    return {
        'id': fid,
        'family': entry['family'],
        'full_name': entry.get('full_name') or entry['family'],
        'missing': missing,
        'covered': not missing,
        'installed': installed,
        'installed_verified': installed,
    }


def preview(root, fid):
    entry = next((f for f in catalog(root)['fonts'] if f['id'] == fid), None)
    if entry is None:
        raise ValueError('未知字体')
    path = font_path(root, entry)
    sample = '平面设计 · 阿米娅' if entry['cjk_glyphs'] else 'AMIYA / RHODES ISLAND'
    im = Image.new('RGB', (1000, 160), '#edf1ee')
    draw = ImageDraw.Draw(im)
    size = 64
    font = ImageFont.truetype(str(path), size, index=entry['face_index'])
    while draw.textlength(sample, font=font) > 920 and size > 20:
        size -= 2
        font = ImageFont.truetype(str(path), size, index=entry['face_index'])
    draw.text((40, 48), sample, font=font, fill='#182b32')
    out = io.BytesIO()
    im.save(out, format='PNG')
    return out.getvalue()
