#!/usr/bin/env python3
"""Builds the rules explorer: one page with a map of any set of FLL files, from the whole app down to one rule.

  python3 viz/explorer.py examples/*.fll -o page.html [--home ../]

explorer.html is the page, fll-parse.js reads the files, structure.js finds the hierarchy, explorer.js draws it. The files named here
stand in the page as examples; a visitor opens their own files in the browser. Nothing is proved here: that is the visualizer's part.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'checker'))
from core import ends  # noqa: E402, F401  (an error is told in one line)
from core.whole import page as save  # noqa: E402
PARTS = {'PARSE': 'fll-parse.js', 'STRUCTURE': 'structure.js', 'EXPLORER': 'explorer.js'}


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def shown(path):
    """how a file is called on the page: from the repository down, or from where one stands when it is not in there"""
    path = os.path.abspath(path)
    inside = path.startswith(ROOT + os.sep)
    return os.path.relpath(path, ROOT if inside else os.getcwd()).replace(os.sep, '/')


def page(paths, home='../'):
    data = {'specs': [{'path': shown(p), 'source': read(p)} for p in paths]}
    put = {'DATA*/null': json.dumps(data, ensure_ascii=False).replace('</', '<\\/'), 'HOME*/': home}
    put.update({k + '*/': read(os.path.join(HERE, f)).replace('</script', '<\\/script') for k, f in PARTS.items()})
    return re.sub(r'/\*(DATA\*/null|HOME\*/|PARSE\*/|STRUCTURE\*/|EXPLORER\*/)', lambda m: put[m.group(1)], read(os.path.join(HERE, 'explorer.html')))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('specs', nargs='+')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--home', default='../')
    a = ap.parse_args()
    text = page(a.specs, a.home)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    save(a.out, text)
    print(f'wrote {os.path.relpath(a.out)} ({len(text) // 1024} KB, {len(a.specs)} specs)')


if __name__ == '__main__':
    main()
