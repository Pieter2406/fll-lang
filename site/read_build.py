#!/usr/bin/env python3
"""Builds the page that shows FLL next to its plain English (docs/read/index.html) from site/read.html: for each example spec what
`fll read` writes, part by part beside the lines it comes from, and for one story what it changes. And the page that `fll page` makes for
that story (docs/read/story/index.html). checker/test_english.py checks that no line of either is left out."""
import os, re, sys
from html import escape
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'checker'))
import changes, english, storypage

SPECS = {'docking.fll': 'A docking desk', 'room-booking.fll': 'Booking rooms', 'leave.fll': 'Asking for leave', 'screen-parts.fll': 'Parts of a screen'}
STORY = 'docking.fll', 'docking.DOCK-7.fli'
PARTS = {'glossary': ('Words',), 'settings': ('What can be set',), 'invariants': ('What always holds',), 'promises': ('What happens in time',),
         'axioms': ('What else counts',), 'obligations': ('What else counts',), 'queries': ('What can be looked up',)}
example = lambda name: os.path.join(ROOT, 'examples', name)


def source(text):
    """[(section, lines)] of a spec, the commands one by one; what stands above a section belongs to it"""
    out = [['', []]]
    for line in text.rstrip().split('\n'):
        if re.match(r'[a-z]+\s*(#.*)?$', line):
            out.append([line.split()[0], []])
        elif out[-1][0].startswith('commands') and re.match(r'  \w+\(', line):
            above = []
            while out[-1][1] and out[-1][1][-1].lstrip().startswith('#'):           # a remark above a command is about that command
                above.insert(0, out[-1][1].pop())
            out.append([f'commands {re.match(r"  (\w+)", line)[1]}', above])
        out[-1][1].append(line)
    return [(name, '\n'.join(lines).rstrip()) for name, lines in out]


def pairs(name):
    """[(the lines of the spec, their plain English)]"""
    with open(example(name), encoding='utf-8') as f:
        text = f.read()
    plain = english.read(example(name))
    parts = re.split(r'(?m)^(?=#{1,3} )', plain)
    said = {re.match(r'#+ (.*)', p)[1]: p for p in parts if p}
    out, used = [], set()
    for section, lines in source(text):
        if section.startswith('commands '):
            heads = (english.sentence(english.low(section.split()[1])),)
        else:
            heads = PARTS.get(section, ()) if section not in ('', 'commands') else ('What can be done',) if section else (next(iter(said)),)
        mine = [said[h] for h in heads if h in said and h not in used]
        used |= set(heads)
        out.append((lines, '\n'.join(mine)))
    rest = [said[h] for h in said if h not in used]
    return out + ([('', '\n'.join(rest))] if rest else [])


def beside(lines, plain):
    left = f'<pre tabindex="0" aria-label="FLL"><code>{escape(lines)}</code></pre>' if lines else ''
    return f'<div class="pair"><div class="fll">{left}</div><div class="plain">{storypage.marked(plain)}</div></div>'


def page():
    views = [(title, name, '\n'.join(beside(*p) for p in pairs(name))) for name, title in SPECS.items()]
    with open(example(STORY[1]), encoding='utf-8') as f:
        views.append(('A story', STORY[1], beside(f.read().rstrip(), changes.read([example(n) for n in STORY]))))
    tabs = ''.join(f'<a href="#v{n}" data-v="v{n}">{escape(title)}</a>' for n, (title, _, _) in enumerate(views))
    body = ''.join(f'<section class="view" id="v{n}" aria-label="{escape(title)}"><p class="m">{escape(name)}: what the checker reads, next to what <code>fll read</code> '
                   f'makes of it.</p>{shown}</section>' for n, (title, name, shown) in enumerate(views))
    with open(os.path.join(ROOT, 'site', 'read.html'), encoding='utf-8') as f:
        shell = f.read()
    put = {'TABS': tabs, 'VIEWS': re.sub(r'(</?)h([1-4])\b', lambda m: f'{m[1]}h{int(m[2]) + 1}', body)}
    return re.sub('%(TABS|VIEWS)%', lambda m: put[m[1]], shell)


def main():
    out = os.path.join(ROOT, 'docs', 'read')
    os.makedirs(os.path.join(out, 'story'), exist_ok=True)
    for where, text in (('index.html', page()), ('story/index.html', storypage.page([example(n) for n in STORY])[0])):
        with open(os.path.join(out, where), 'w', encoding='utf-8') as f:
            f.write(text)
    print(f'wrote docs/read ({len(SPECS)} specs, a story and its page to approve)')


if __name__ == '__main__':
    main()
