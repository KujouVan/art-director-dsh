"""Import fonts, check actual slide text, or install a cataloged font for the current user."""
from pathlib import Path
import sys
import argparse
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pad_fonts as font_library
from font_specimen import add_specimen_arguments, print_specimen

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1] / 'library/fonts')
    sub = parser.add_subparsers(dest='command', required=True)
    imp = sub.add_parser('import')
    imp.add_argument('source', type=Path)
    lst = sub.add_parser('list')
    lst.add_argument('--installed-only', action='store_true')
    check = sub.add_parser('check')
    check.add_argument('id')
    check.add_argument('text')
    inst = sub.add_parser('install')
    inst.add_argument('id')
    specimen = sub.add_parser('specimen', help='Render the original text on the slide colors')
    add_specimen_arguments(specimen)
    args = parser.parse_args()
    if args.command == 'import':
        result = font_library.import_fonts(args.source, args.root)
        print(json.dumps({'faces': len(result['fonts']), 'errors': result['errors']}, ensure_ascii=False))
    elif args.command == 'specimen':
        print_specimen(args, specimen)
    elif args.command == 'check':
        result = font_library.check_text(args.root, args.id, args.text)
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(0 if result['covered'] else 2)
    elif args.command == 'install':
        result = font_library.install_font(args.root, args.id)
        print(json.dumps(result, ensure_ascii=False))
    else:
        cat = font_library.catalog(args.root)
        if args.installed_only:
            cat = {**cat, 'fonts': [f for f in cat['fonts'] if f.get('installed')]}
        print(json.dumps(cat, ensure_ascii=False, indent=2))
