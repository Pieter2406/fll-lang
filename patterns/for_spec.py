#!/usr/bin/env python3
"""The patterns that a spec needs, as one text for who builds.

  python3 patterns/for_spec.py SPEC.fll [--lang js|python|racket] [--with take-back,money] [-o patterns.md]

Construct patterns (known x, new X id, by Role, ...) are added by themselves when the spec uses the construct. The others (an idea that
several apps share) are only named, on stderr: add the ones that fit with --with. Proven ones come first: builders went wrong without them.
"""
import argparse, glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANG = {'js': 'JavaScript', 'python': 'Python', 'racket': 'Racket'}


def library():
    """{id: pattern}, a pattern being its header fields, its title and its parts"""
    out = {}
    for f in sorted(glob.glob(os.path.join(HERE, '*.md'))):
        if os.path.basename(f) == 'README.md':
            continue
        with open(f) as h:
            text = h.read()
        _, head, body = text.split('---\n', 2)
        p = dict(re.findall(r'^([\w ]+): (.*)$', head, re.M))
        p['title'] = re.search(r'^# (.*)$', body, re.M).group(1)
        p['parts'] = {k: v.strip() for k, v in re.findall(r'^## ([^\n]*)\n(.*?)(?=^## |\Z)', body, re.S | re.M)}
        out[p['id']] = p
    return out


def used(spec, lib):
    """the ids of the patterns whose construct or words are in the spec; what is said in comments does not count"""
    text = re.sub(r'#.*', '', spec)
    return [i for i, p in lib.items() if re.search(p['match'], text, re.M)]


def text_for(ids, lib, lang):
    out = [f'# Patterns\nHow parts of this spec are built in {LANG[lang]}. Follow them; the names come from another app. Where a pattern and the spec '
           'differ, the spec is right.\n']
    for p in (lib[i] for i in ids):
        example = p['parts'].get(LANG[lang])
        out.append(f"## {p['title']}\nFor: {p['for']}\n\n{p['parts']['What must hold']}\n\nSteps: {p['parts']['Steps']}\n\n"
                   f"Must pass:\n{p['parts']['Checks']}\n" + (f'\n{example}\n' if example else ''))
    return '\n'.join(out)


def for_spec(spec, lang, extra=()):
    """(the text, {status: the ideas that may fit but were not asked for})"""
    lib = library()
    unknown = [i for i in extra if i not in lib]
    if unknown:
        sys.exit('no such pattern: ' + ', '.join(unknown))
    found = used(spec, lib)
    ids = [i for i in lib if (i in found and lib[i]['status'] == 'construct') or i in extra]
    return text_for(ids, lib, lang), {s: [i for i in found if i not in ids and lib[i]['status'] == s] for s in ('proven', 'candidate')}


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('spec'); a.add_argument('--lang', choices=LANG, default='js')
    a.add_argument('--with', dest='extra', default=''); a.add_argument('-o', dest='out')
    a = a.parse_args()
    sys.path.insert(0, os.path.join(HERE, '..', 'checker'))
    import fllc
    text, maybe = for_spec(fllc.read_spec(a.spec), a.lang, [i for i in a.extra.split(',') if i])
    for status, say in (('proven', 'may fit, and builders go wrong without it; add with --with: '), ('candidate', 'may fit, mostly built right without it: ')):
        if maybe[status]:
            print(say + ', '.join(maybe[status]), file=sys.stderr)
    if a.out:
        with open(a.out, 'w') as h:
            h.write(text)
    else:
        print(text)
