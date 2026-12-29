#!/usr/bin/env python3
"""The story loop on a product built as CONTRACT.md says: what to build again for a story, and does it pass the first time?

  python3 loop/loop.py tests spec.fll out.json          the tests of all commands of a spec (for the first build, and to look
                                                        whether the code that was kept still does what the new spec says)
  python3 loop/loop.py brief old.fll|- new.fll DIR      DIR/brief.md for who builds (a person or an AI), DIR/tests.json and
                                                        DIR/story.json for who checks; who builds must not see the tests
                                                        with --patterns js|python|racket also DIR/patterns.md: how the
                                                        constructs of this spec are built (patterns/README.md)
  node loop/play.mjs PRODUCT DIR/tests.json             plays them
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'checker'), os.path.join(HERE, '..', 'patterns')]
import fllc, for_spec, story


def read(path):
    return fllc.read_spec(path)                          # self-contained: with the words of other contexts it uses


def write(path, data):
    with open(path, 'w') as f:
        f.write(data if isinstance(data, str) else json.dumps(data, indent=1, ensure_ascii=False))


def all_tests(text):
    made = story.tests_for([(text, None, c) for c in fllc.Spec(text).commands])
    for c, _, slip in made:
        if slip:
            print(f'! {c}: no test shows this mistake (it makes no difference with three things of a kind, unless more is said): ' + '; '.join(slip), file=sys.stderr)
    return [t for _, ts, _ in made for t in ts]


def lines(text, cmd):
    """the rules of a command as they are written"""
    spec = fllc.Spec(text)
    say = lambda r: ' '.join(str(r.get(k)) for k in ('reason', 'cond', 'unless', 'body') if r.get(k))
    return {r['id'] if not r.get('tmpl') else r['reason']: say(r) for r in spec.rules if r['cmd'] == cmd}


def differs(old, new, cmd):
    x, y = lines(old, cmd), lines(new, cmd)
    said = [('new', [i for i in y if i not in x]), ('changed', [i for i in y if i in x and x[i] != y[i]]), ('gone', [i for i in x if i not in y])]
    return ['rules ' + w + ': ' + ', '.join(ids) for w, ids in said if ids]


def may_be_empty(text):
    """{command: [input]}: an input called after an optional field is optional too, which its line does not show"""
    ch, out = fllc.Checker(fllc.Spec(text)), {}
    for c, d in ch.s.commands.items():
        ch.prepare(c)
        written = {name for name, typ in d['args'] if typ}
        must = {r['T'].lower() for r in ch.s.rules if r['cmd'] == c and r.get('tmpl') == 'Exists'}       # `known todo`: refused when empty
        need = {m.group(1) for r in ch.s.rules if r['cmd'] == c for m in [re.match(r'requires (\w+) is given else', r.get('text', ''))] if m}
        must |= need                                         # refused by a rule of its own
        out[c] = [(n, any(r['cmd'] == c and r.get('tmpl') == 'ExistsInput' and r['cond'].startswith(n + ' ') for r in ch.s.rules)) for n, (ft, _) in ch.input_types[c].items() if ft.get('opt') and n not in written and n not in must]
    return out


def brief(old, new):
    """what to build, in words; and the story (see story.py)"""
    if old is None:
        s = {'commands': {c: {'do': 'new', 'why': []} for c in fllc.Spec(new).commands}, 'queries': {}, 'data': [], 'tests': all_tests(new)}
    else:
        s = story.story(old, new)
        if 'errors' in s:
            sys.exit('\n'.join(s['errors']))
    out = ['# What to build', '', 'Follow CONTRACT.md. The spec is spec.fll, as it is after this story.', '']
    empty = may_be_empty(new)
    for c, d in s['commands'].items():
        if d['do'] != 'keep':
            out.append({'new': f'- `commands/{c}.mjs`: write it', 'gone': f'- `commands/{c}.mjs`: delete it',
                        'rebuild': f'- `commands/{c}.mjs`: bring it in line with the spec'}[d['do']]
                       + ''.join(f'\n  - {w}' for w in (differs(old, new, c) if d['do'] == 'rebuild' else [])
                                 + [w for w in d['why'] if not re.search('for this case|no longer refused|afterwards|not proved', w)]
                                 + [f'`{n}` may be empty (`null`), as the field it is called after' + (
                                    ': then nothing is looked up and no `unknown_` reason is given' if looked_up else '')
                                    for n, looked_up in empty.get(c, [])]))
    if s['data']:
        out += ['', 'What is stored changed: ' + '; '.join(s['data']) + '.']
    if s.get('ask'):                                          # answered outside the commands: see CONTRACT.md
        out += ['', 'Open questions, not yours to decide: build what the spec says, without a fallback in a command.']
        out += [f'- {q}' for q in s['ask']]
    return '\n'.join(out + ['', 'Leave all other files as they are: they are proved to do what this spec says.', '']), s


def main():
    try:
        mode, *args = sys.argv[1:]
        lang = None
        if '--patterns' in args:
            i = args.index('--patterns')
            lang = args[i + 1] if len(args) > i + 1 else None
            if lang not in for_spec.LANG:
                raise ValueError
            del args[i:i + 2]
        if mode == 'tests':
            write(args[1], all_tests(read(args[0])))
        elif mode == 'brief':
            old, new, folder = args
            os.makedirs(folder, exist_ok=True)
            words, s = brief(None if old == '-' else read(old), read(new))
            if lang:
                words = words.replace('Follow CONTRACT.md.', 'Follow CONTRACT.md, and patterns.md for how a construct is built.', 1)
                write(os.path.join(folder, 'patterns.md'), for_spec.for_spec(read(new), lang)[0])
            write(os.path.join(folder, 'brief.md'), words)
            write(os.path.join(folder, 'tests.json'), s.pop('tests'))
            write(os.path.join(folder, 'story.json'), s)
        else:
            raise ValueError
    except ValueError:
        print(__doc__, file=sys.stderr); sys.exit(2)


if __name__ == '__main__':
    main()
