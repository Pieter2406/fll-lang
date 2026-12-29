"""Texts in a test: one that is sent with white space around it or too long, where the spec says `trimmed` or `cut at 80`."""
import json, re
import examples, fllc
from .situation import CANNOT, _told, as_before, expected, inputs_of


def other_text(P, n):
    """the situation with another text for input n: one that is nowhere else in it and is not empty, as a text with spaces around it
    is for code that reads it as it was typed. Every function of the glossary answers its `else` for it"""
    Q = json.loads(json.dumps(P))
    i = Q['sizes']['Text']
    Q['sizes']['Text'], Q['inputs'][n] = i + 1, {'el': 'Text', 'i': i}
    if n + '?' in Q['inputs']:                                 # an input that may be left out: now it is given
        Q['inputs'][n + '?'] = True
    if 'empty' in Q['opaque']:
        Q['opaque']['empty']['entries'].append([[{'el': 'Text', 'i': i}], False])
    return Q


def new_text(P, n):
    """the situation with a new text in the place of the one that input n holds, wherever that one stands: in what is stored, in
    what is sent, and in what the functions of the glossary are asked and answer (asked about the new text they answer what they
    answered for the old one). A text that the spec writes between quotes stays where it is, so what hangs on that very text no
    longer holds"""
    Q = json.loads(json.dumps(P))
    i, j = Q['inputs'][n]['i'], Q['sizes']['Text']
    Q['sizes']['Text'] = j + 1

    def swap(v):
        if isinstance(v, dict):
            return {'el': 'Text', 'i': j} if v.get('el') == 'Text' and v.get('i') == i else {k: swap(x) for k, x in v.items()}
        return [swap(x) for x in v] if isinstance(v, list) else v
    Q['state'], Q['inputs'] = swap(Q['state']), swap(Q['inputs'])
    for f in Q['opaque'].values():                             # one answer for each question: a row about the old text stays beside the new one
        f['entries'] = [r for r in f['entries'] if swap(r[0]) != r[0]] + swap(f['entries'])
        f['else'] = swap(f['else'])
    return Q


SPACES, BLANK, MORE = ' \t{}\n ', ' \t\n', 'xx'                # what a text is sent with, where it must be trimmed or cut
LONGEST = 10000                                                # no test sends a text of more characters than this


def strings(v):
    if isinstance(v, dict):
        return {k for x in v.values() for k in strings(x)}
    return {k for x in v for k in strings(x)} if isinstance(v, list) else {v} if isinstance(v, str) else set()


def retold(t, v, new, quoted):
    """the test with the made-up text v under another name, everywhere in it: the name of such a text means nothing. None when it
    cannot be done: a text that the spec writes itself cannot be another one, and two texts of the test must stay two"""
    def renamed(x):
        if isinstance(x, dict):
            return {k: renamed(y) for k, y in x.items()}
        return [renamed(y) for y in x] if isinstance(x, list) else new if x == v and isinstance(x, str) else x
    if not re.fullmatch(r'(some text |text)\d+', v) or v in quoted or new in strings(t) | quoted:
        return None
    return {**t, **{k: renamed(t[k]) for k in ('given', 'functions', 'when', 'then') if k in t}}


def of_length(t, n, size, quoted, most=False):
    """a test with a text of `size` characters for the one that input n holds (of at most so many, with `most`)"""
    v = t['when']['inputs'][n]
    if len(v) == size or most and len(v) < size:
        return t
    stem = re.sub(r'[^A-Za-z0-9]', '', v)
    return retold(t, v, stem[-size:] if len(stem) > size else stem + 'x' * (size - len(stem)), quoted)


def sendable(t, types, quoted):
    """the test as it can be sent: a text that is cut at N has at most N characters in it. None for a test that no product can pass:
    what it sends is never what the rules read (a text with white space at its end, or a longer one that cannot be a shorter one)"""
    for n, (ft, _) in sorted(types.items(), key=lambda x: x[1][0].get('cut') or float('inf')):
        v = t['when']['inputs'].get(n)                         # (the shortest cut first: one text can be sent for two inputs)
        if isinstance(v, str) and ft['k'] == 'text':
            t = None if ft.get('trimmed') and v != fllc.sent({'trimmed': True}, v) else \
                of_length(t, n, ft['cut'], quoted, most=True) if ft.get('cut') else t
        if t is None:
            return None
    return t


def before_it(t, P, want, before, cmd, types, old, quoted):
    """the test with what happened before the story, where that differs (`was`), or `new_situation` when the spec from before has
    no answer in it. old: the inputs of the command before the story. Where the code from before read a text that is sent
    otherwise (it was trimmed or cut otherwise then), it read another text: one that is nowhere else in the test"""
    t = {k: v for k, v in t.items() if k not in ('was', 'new_situation')}
    if not before:
        return t
    Q = P
    for n, (ft, _) in types.items():
        v, was = t['when']['inputs'].get(n), (old or {}).get(n, ({},))[0]
        if isinstance(v, str) and was.get('k') == 'text' and (read := fllc.sent(was, v)) != fllc.sent(ft, v):
            rest = [t.get('given'), t.get('functions'), t['then'], {m: x for m, x in t['when']['inputs'].items() if m != n}]
            if read == '' or read in strings(rest) | quoted:   # a text that the test has already: not told here
                return dict(t, new_situation=True)
            Q = other_text(Q, n)
    try:
        then = expected(examples.concrete(before, Q), Q)
        if then is not None and not as_before(then, want, Q):
            t['was'] = then if 'rejected' in then else {'accepted': True}
    except CANNOT:
        t['new_situation'] = True                             # it could not be written down before the story (a new field or value)
    return t


def shaped(tests, text, before, cmd):
    """for every input of a command that is `trimmed` or `cut at N`: tests of it again with a text as it must not be read. With white
    space around it, with white space only where it was empty, and with more than N characters. One for every answer that the tests
    of the command have (accepted, or refused for these reasons). What is sent is trimmed and cut before any rule reads it, so the
    answer stays the same; code that reads the text as it was typed stores or compares another one.
    tests: [(test, situation, answer)]. Gives (the tests, what they do not show)"""
    types, old = inputs_of(text, cmd), inputs_of(before, cmd)
    quoted = set(re.findall(r'"([^"]*)"', text))
    out, notes = [], []
    put = lambda t, n, v: dict(t, when={**t['when'], 'inputs': {**t['when']['inputs'], n: v}})

    def spaces(t, n, ft):
        """white space around the text; where it is a made-up one, first with two spaces inside it too, which stay"""
        v = t['when']['inputs'][n]
        wide = v[:2] + '  ' + v[2:]
        two = retold(t, v, wide, quoted) if len(v) > 2 and len(wide) <= ft.get('cut', len(wide)) else None
        return [put(u, n, SPACES.format(u['when']['inputs'][n])) for u in (two, t) if u]

    def long(t, n, ft):
        """a text of exactly so many characters for this one, and that text with more behind it as what is sent"""
        t = of_length(t, n, ft['cut'], quoted)
        more = t and t['when']['inputs'][n] + MORE
        return [put(t, n, SPACES.format(more) if ft.get('trimmed') else more)] if t else []

    def another(t, P, n, answer):
        """the test with a made-up text where it has one that the spec writes, when its answer does not hang on that very text"""
        try:
            got = _told(text, before, cmd, t['id'], t['about'], new_text(P, n))
        except CANNOT:
            return None
        same = got and (tuple(got[0]['then'].get('rejected', ())) or ('accepted',)) == answer
        return same and (u := sendable(got[0], types, quoted)) and (u, new_text(P, n), got[2]) or None

    for n, (ft, _) in types.items():
        if ft['k'] != 'text' or not (ft.get('trimmed') or ft.get('cut')):
            continue
        ways = [('spaces', spaces, lambda v: v != '', f'and `{n}` is sent with white space around it'),
                ('blank', lambda t, n, ft: [put(t, n, BLANK)], lambda v: v == '', f'and `{n}` is sent as white space only')] if ft.get('trimmed') else []
        if ft.get('cut') and ft['cut'] <= LONGEST:
            ways.append(('long', long, lambda v: v != '', f'and `{n}` is sent with more than {ft["cut"]} characters'))
        elif ft.get('cut'):
            notes.append(f'`{n}` not cut at {ft["cut"]} (no test sends a text that long)')
        for kind, make, fits, about in ways:
            seen, tried = set(), set()
            for base in tests + [None]:                        # at the end: once more, for the answers that got none
                for t, P, want in ([base] if base else [u for u in tests if isinstance(u[0]['when']['inputs'].get(n), str)]):
                    v, answer = t['when']['inputs'].get(n), tuple(t['then'].get('rejected', ())) or ('accepted',)
                    if not isinstance(v, str) or not fits(v) or answer in seen:
                        continue
                    if base is None:                           # only a text that the spec writes was sent for this answer
                        if kind != 'long' or (t['id'], answer) in tried or not (got := another(t, P, n, answer)):
                            tried.add((t['id'], answer))
                            continue
                        t, P, want = got
                    twin = next((u for u in make(t, n, ft) if all(fllc.sent(f, x) == x for m, (f, _) in types.items()
                                                                  if m != n and isinstance(x := u['when']['inputs'].get(m), str))), None)
                    if twin is None:                           # another input would get a text that it does not read as it is sent
                        continue
                    seen.add(answer)
                    twin = {**twin, 'id': f'{t["id"]}-{n}-{kind}', 'about': f'{t["about"]}, {about}'}
                    if twin.get('functions'):                  # no function of the glossary is asked about the text as it was sent
                        twin['unread'] = [twin['when']['inputs'][n]]
                    out.append(before_it(twin, P, want, before, cmd, types, old, quoted))
            if kind != 'blank' and not seen:
                notes.append(f'`{n}` read as it was typed (no test sends it with white space around it)' if kind == 'spaces' else
                             f'`{n}` not cut at {ft["cut"]} (no test sends a longer text)')
    return out, notes
