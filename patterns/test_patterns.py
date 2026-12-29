#!/usr/bin/env python3
"""Tests the pattern library.  python3 patterns/test_patterns.py

The JavaScript examples run in test.mjs, each on its own "## Test". The Python and Racket examples of the construct patterns run here,
both on the same cases: (what is there, the reasons it must give, a look at what is stored afterwards).
"""
import copy, glob, json, os, re, shutil, subprocess, sys
from types import SimpleNamespace
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ask, for_spec

r = lambda i: {'ref': i}
todo = lambda **k: {'title': 'a', 'status': 'open', 'list': r('l'), 'day': 1, **k}
visits = {'v1': {'status': 'planned', 'when': {'start': 0, 'end': 9}}, 'v2': {'status': 'planned', 'when': {'start': 10, 'end': 20}},
          'v3': {'status': 'cancelled', 'when': {'start': 0, 'end': 99}}}
parts = {'a': {'parent': None}, 'b': {'parent': r('a')}, 'c': {'parent': r('b')}, 'x': {'parent': r('y')}, 'y': {'parent': r('x')}}
visit = lambda s, e: {'state': {'Visit': visits}, 'inputs': {'visit': r('v1'), 'when': {'start': s, 'end': e}}}
move = lambda p, to: {'state': {'Part': parts}, 'inputs': {'part': r(p), 'to': r(to)}}
at = lambda now, m: {'now': now, 'settings': {'max_days': 1}, 'inputs': {'at': m}}
CASES = {
    'known-thing': [({'state': s, 'inputs': {'todo': ref}}, why) for s, ref, why in [
        ({'Todo': {'t1': todo()}}, r('t1'), []), ({'Todo': {'t1': todo(status='done')}}, r('t1'), ['not_open']), ({'Todo': {'t1': todo()}}, r('x'), ['unknown_todo']),
        ({'Todo': {'t1': todo()}}, None, ['unknown_todo']), ({'Todo': {'t1': todo()}}, r('constructor'), ['unknown_todo']), ({}, r('t1'), ['unknown_todo'])]],
    'new-thing': [({'state': {}, 'inputs': {'id': r('t1'), 'title': 'n'}}, [], {'Todo': {'t1': {'title': 'n', 'owner': r('p'), 'taker': None, 'status': 'open'}}}),
                  ({'state': {'Todo': {'t1': {'title': 'old'}}}, 'inputs': {'id': r('t1'), 'title': 'n'}}, ['duplicate_todo'], {'Todo': {'t1': {'title': 'old'}}})],
    'by-role': [({'actor': 'boss'}, []), ({'actor': 'p'}, ['forbidden'])],
    'all-reasons': [({'todo': None, 'inputs': {'day': 1}}, ['in_past', 'unknown_todo']), ({'todo': todo(status='done'), 'inputs': {'day': 1}}, ['in_past', 'not_open']),
                    ({'todo': todo(), 'inputs': {'day': 6}}, [])],
    'same-thing': [({'todo': {'taker': t}}, why) for t, why in [(r('p'), []), (r('q'), ['not_yours']), (None, ['not_yours'])]],
    'days-and-minutes': [(at(1439, 2879), []), (at(1439, 2880), ['too_far'])],
    'overlap': [(visit(1, 10), []), (visit(20, 30), []), (visit(12, 13), ['conflict']), (visit(5, 11), ['conflict'])],
    'change-many': [({'state': {'Todo': {'a': todo(), 'b': todo(status='done'), 'c': todo(list=r('m'))}}, 'inputs': {'list': r('l')}}, [],
                     {'Todo': {'a': todo(status='removed'), 'b': todo(status='done'), 'c': todo(list=r('m'))}})],
    'inside-tree': [(move('a', 'c'), ['circle']), (move('c', 'a'), []), (move('a', 'a'), ['circle']), (move('a', 'x'), [])],
}
BASE = {'state': {}, 'inputs': {}, 'actor': 'p', 'lists': {'admins': ['boss']}, 'now': 0, 'settings': {}, 'todo': None}
RACKET = '''#lang racket/base
(require json racket/list)
(define (open v) (cond [(hash? v) (make-hash (for/list ([(k x) v]) (cons (symbol->string k) (open x))))] [(list? v) (map open v)] [else v]))
(define (shut v) (cond [(hash? v) (for/hasheq ([(k x) v]) (values (string->symbol k) (shut x)))] [(list? v) (map shut v)] [else v]))
(write-json (for/list ([raw (read-json)])
  (define c (open raw))
  (define world (hash 'state (hash-ref c "state") 'actor (hash-ref c "actor") 'lists (hash-ref c "lists") 'now (hash-ref c "now")
                      'settings (hash-ref c "settings") 'emit void))
  (define inputs (hash-ref c "inputs"))
  (define todo* (hash-ref c "todo"))
  (define today* 5)
  (define reasons '())
  (define (refuse why) (set! reasons (cons why reasons)))
  (list (let () BEFORE CODE
          reasons) (shut (hash-ref c "state")))))
'''


def python(id, code):
    names = '' if id != 'all-reasons' else '    today = 5\n'
    scope = {}
    exec('def go(world, inputs, todo, reasons):\n' + names + '\n'.join('    ' + l for l in code.split('\n')) + '\n    return reasons', scope)
    out = []
    for c in cases(id):
        world = SimpleNamespace(**{k: c[k] for k in ('state', 'actor', 'lists', 'now', 'settings')}, emit=lambda *a: None)
        out.append([scope['go'](world, c['inputs'], c['todo'], []), c['state']])
    return out


def racket(id, code):
    before = ('(define todo (if (hash? todo*) todo* #f))' if id in ('all-reasons', 'same-thing') else '') + ('(define today today*)' if id == 'all-reasons' else '')
    if id == 'inside-tree':                                  # its Racket example is only the walk
        code += '\n(when (or (same2 "to" "part" inputs) (inside? world (hash-ref inputs "to") (hash-ref inputs "part"))) (refuse "circle"))'
        before += '(define (same2 a b i) (equal? (hash-ref i a) (hash-ref i b)))'
    path = os.path.join(os.environ.get('TMPDIR', '/tmp'), f'pattern-{os.getpid()}.rkt')
    with open(path, 'w') as h:
        h.write(RACKET.replace('BEFORE', before).replace('CODE', code))
    try:
        got = subprocess.run(['racket', path], input=json.dumps(cases(id)), capture_output=True, text=True)
    finally:
        os.remove(path)
    if got.returncode:
        raise RuntimeError(got.stderr.strip()[:300])
    return json.loads(got.stdout)


cases = lambda id: [copy.deepcopy({**BASE, **c[0]}) for c in CASES[id]]


def main():
    lib, failed, ran = for_spec.library(), [], 0
    has_racket = shutil.which('racket')
    if not has_racket:
        print('skipped: the Racket examples (racket is not installed here)')
    constructs = [i for i, p in lib.items() if p['status'] == 'construct']
    failed += [f'{i}: no cases' for i in constructs if i not in CASES]
    for id in CASES:
        for lang, run in [('Python', python)] + ([('Racket', racket)] if has_racket else []):
            code = re.search(r'```\w+\n(.*?)\n```', lib[id]['parts'][lang], re.S).group(1)
            try:
                for n, (case, (why, after)) in enumerate(zip(CASES[id], run(id, code))):
                    ran += 1
                    if sorted(why) != sorted(case[1]) or (len(case) > 2 and after != case[2]):
                        failed.append(f'{id} {lang} case {n + 1}: gives {sorted(why)} {after if len(case) > 2 else ""}')
            except Exception as e:
                failed.append(f'{id} {lang}: {type(e).__name__} {e}')
    # the link: every construct pattern is found in a spec of this repository, and only what the spec uses is given
    specs = {f: open(f).read() for f in glob.glob(os.path.join(HERE, '..', '**', '*.fll'), recursive=True)}
    seen = {i for t in specs.values() for i in for_spec.used(t, lib)}
    failed += [f'{i}: no spec has what it is for' for i in lib if i not in seen and lib[i]['status'] == 'construct']
    text, maybe = for_spec.for_spec(open(os.path.join(HERE, '..', 'examples', 'pantry.fll')).read(), 'js')
    if '# Look a thing up' not in text or 'Two periods overlap' in text or '```python' in text:
        failed.append('for_spec: wrong patterns for pantry')
    if maybe != {'proven': ['person-gate', 'take-back'], 'candidate': []}:
        failed.append(f'for_spec: wrong ideas for pantry: {maybe}')
    if '# Money in cents' not in for_spec.for_spec('', 'js', ['money'])[0]:
        failed.append('for_spec: --with is not used')
    # the questions for who writes a story: only of what it speaks of, the proven ideas first, and always the general ones
    titles = [t for t, _, _ in ask.questions('A member can remove a list, and undo it.')]
    if titles != ['Take back what was done', 'Throw away in two steps', None]:
        failed.append(f'ask: {titles}')
    if any(not q.endswith('?') for _, _, qs in ask.questions(' '.join(['undo price approve expires private removed assistant alert match twice'])) for q in qs):
        failed.append('ask: a question without a question mark')
    if shutil.which('node'):
        got = subprocess.run(['node', os.path.join(HERE, 'test.mjs')], capture_output=True, text=True)
        print(got.stdout.strip())
        if got.returncode:
            failed.append('test.mjs')
    else:
        print('skipped: the JavaScript examples (node is not installed here)')
    print('\n'.join(failed + [f'{ran} cases on the Python and Racket examples, {len(failed)} failed']))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
