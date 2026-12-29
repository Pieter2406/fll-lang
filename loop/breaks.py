#!/usr/bin/env python3
"""How much do the tests of a story hold? Every small mistake in the CODE of a product, one at a time: does a test fail?

  python3 loop/breaks.py PRODUCT DIR/tests.json [OTHER/tests.json …] [-o breaks.json]

A mistake is one side of an `&&` or `||` forgotten, or `<` for `<=` (`>` for `>=`) and back, in a file of PRODUCT/commands. It is
made in the text of the code, so this does not lean on what story.py takes for a mistake. A mistake that no test shows often makes
no difference (`b != null` before `a.ref === b.ref`): read them before you count them. With several files of tests: one count for each."""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
PLAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'play.mjs')
NO_CODE = re.compile(r"""//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`[^`]*`""", re.S)
SIGN = re.compile(r'&&|\|\||(?<![=<>])[<>]=?(?![=<>])')
ENDS = {sign: re.compile(re.escape(sign) + r'|\|\||=>|return\b|[;,:]|(?<![=!<>])=(?!=)|\?(?!\.)|(?<=[;{}])\n')           # where a side of it ends;
        for sign in ('&&', '||')}                                                                             # `a && b` is one side of an `||`


def side(code, at, step, ends):
    """where the side of an `&&` or `||` that begins at `at` ends (step 1), or where the one that ends there begins (step -1)"""
    ends = {m.start() if step > 0 else m.end() for m in ends.finditer(code)}
    depth, i = 0, at
    while 0 <= i <= len(code) and not (depth == 0 and i in ends):
        ch = code[i:i + 1] if step > 0 else code[max(0, i - 1):i]
        if not ch or depth == 0 and ch in (')]}' if step > 0 else '([{'):
            break
        depth += step * ((ch in '([{') - (ch in ')]}'))
        i += step
    return i


def mistakes(source):
    """[(line, what, the source with that mistake)]"""
    code = NO_CODE.sub(lambda m: '_' * len(m.group()), source)
    out = {}
    for m in SIGN.finditer(code):
        a, b, line = m.start(), m.end(), source.count('\n', 0, m.start()) + 1
        if m.group() in ('&&', '||'):
            begin, end = side(code, a, -1, ENDS[m.group()]), side(code, b, 1, ENDS[m.group()])
            end = b + len(code[b:end].rstrip())
            its = [(f'without {source[b:end].strip()}', source[:a].rstrip() + source[end:]),
                   (f'without {source[begin:a].strip()}', source[:begin] + ' ' + source[b:])]
        else:
            other = m.group()[0] if m.group()[1:] else m.group() + '='
            its = [(f'{other} for {m.group()} in {source.splitlines()[line - 1].strip()}', source[:a] + other + source[b:])]
        for what, bent in its:
            out[bent] = line, what
    return [(line, what, bent) for bent, (line, what) in out.items()]


def failed(command, code, tests):
    """how many of these tests fail when the command is this code"""
    with tempfile.TemporaryDirectory() as d:
        os.mkdir(os.path.join(d, 'commands'))
        for name, text in ((os.path.join('commands', f'{command}.mjs'), code), ('tests.json', json.dumps(tests))):
            with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                f.write(text)
        p = subprocess.run(['node', PLAY, d, os.path.join(d, 'tests.json')], capture_output=True, text=True)
    return json.loads(p.stdout.splitlines()[-1])['failed']


def measure(product, *sets):
    """[{command, line, what, failed: [for each set of tests how many fail]}], a mistake each"""
    folder, jobs = os.path.join(product, 'commands'), []
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            source, command = f.read(), name.removesuffix('.mjs')
        its = [[t for t in tests if t['when']['command'] == command] for tests in sets]
        if any(failed(command, source, t) for t in its):
            raise SystemExit(f'{name} fails its tests as it is')
        jobs += [(command, line, what, bent, its) for line, what, bent in mistakes(source)]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        counts = pool.map(lambda j: [failed(j[0], j[3], t) for t in j[4]], jobs)
        return [{'command': c, 'line': line, 'what': what, 'failed': n} for (c, line, what, *_), n in zip(jobs, counts)]


def main():
    args = sys.argv[1:]
    out = args.pop(args.index('-o') + 1) if '-o' in args else None
    product, *files = [a for a in args if a != '-o']
    sets = []
    for path in files:
        with open(path, encoding='utf-8') as f:
            sets.append(json.load(f))
    got = measure(product, *sets)
    for i, path in enumerate(files):
        print(f'{sum(g["failed"][i] > 0 for g in got)} of {len(got)} mistakes fail a test of {path} ({len(sets[i])} tests)')
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(got, f, indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
