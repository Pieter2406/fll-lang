"""The mistakes that somebody can make who builds one command of a spec, each written down as a spec with that mistake in it.
story.py looks for a test that tells each of them from the spec itself: a build with that mistake then fails a test.

  of(text, cmd)            all of them, by the rule or the word they are in: these three together
  in_rules(text, cmd)      a rule of the command, a part of its condition or an effect forgotten; a comparison that is one off
  in_roles(text, cmd)      who may do it forgotten, or one of them
  in_words(text, cmd)      the same in what a word of the glossary means, for each word that the command leans on
  leans(spec, cmd)         which words that are, by rule
  misread(said, …)         one sentence with one mistake in it, as the grammar cuts it into parts
"""
import re
import fllc, grammar, increments, reader
from fllc import SpecError


OFF = {'<': '≤', '≤': '<', '>': '≥', '≥': '>', '<=': '<', '>=': '>'}


def nodes(said, names, *rules):
    """the parts of a sentence as the grammar finds them, in the order of the text. names: the words of the spec that are written with a
    space: `Open item` is one word to the grammar, as long as it was, so every part stays where it is"""
    for n in sorted(names, key=len, reverse=True):
        said = re.sub(rf'\b{n}\b', n.replace(' ', '·'), said)
    todo = [reader.sentence(said, *rules)[1]]
    while todo:
        n = todo.pop(0)
        todo = n.kids + todo
        yield n


def misread(said, names, given, *rules):
    """[(what, said)]: a sentence with one mistake in it, as a builder may read it: a comparison that is one off, or a part that is
    forgotten, at any depth: one next to an `and` or an `or`, one of `x is late or lost`, the `when …,` of an effect, the `if …` of a
    `requires`, the `with …` of a `for every`, and `docked` of `some docked Stay`. The grammar says what the parts are.
    given: the inputs of the command or the word (see `inputs`): in `x is late or quick` such a `quick` is a condition of its own"""
    text_of = lambda n: said[n.start:n.end].strip()
    alone = [k for n in nodes(said, names, *rules) if n.rule == 'OneOf' for k in n.kids[1:]
             if text_of(k) in given and text_of(n.kids[0]) not in given[text_of(k)]]
    for k in reversed(alone):
        said = f'{said[:k.start]}({text_of(k)}){said[k.end:]}'
    off, less = [], []

    def without(a, b, what):
        left, right = said[:a].rstrip(), said[b:].lstrip()
        less.append((f'without "{what.strip()}"', left + ('' if left[-1:] in '(' or right[:1] in ',;:)' else ' ') + right))

    for n in nodes(said, names, *rules):
        text, kids, asks = text_of(n), n.kids, [k for k in n.kids if k.rule == 'Condition']
        if n.rule == 'Compare' and text in OFF:
            off.append((f'with {OFF[text]} for {text}', said[:n.start] + said[n.start:n.end].replace(text, OFF[text]) + said[n.end:]))
        elif n.rule in ('Condition', 'And', 'OneOf') and len(kids) > 1:
            for i, k in enumerate(kids):                        # with the `and` or `or` behind it; the last with the one before it
                a, b = (k.start, kids[i + 1].start) if i + 1 < len(kids) else (kids[i - 1].end, k.end)
                without(a, b, said[k.start:k.end])
        elif n.rule == 'Requires' and len(asks) > 1 or n.rule == 'ForEvery' and asks:      # `if …`, `with …`
            a, b = kids[kids.index(asks[-1]) - 1].end, asks[-1].end
            without(a, b, said[a:b])
        elif n.rule == 'Effects' and asks or n.rule == 'Kind' and len(kids) > 1:           # `when …,`, `docked`
            without(n.start, kids[1].start, said[n.start:kids[1].start])
    return off + less


def inputs(spec, names):
    """{name: the values that a field can have which can also be `name`}. In `loan.state is late or lost` the checker takes `lost` as such a
    value first, and only then as the input that is called so"""
    values = [ft['vals'] for d in spec.records.values() for ft in d['fields'].values() if 'vals' in ft]
    return {n: {v for vals in values if n in vals for v in vals} for n in names}


def leans(spec, cmd):
    """{rule: the words of the glossary that say when it holds or what it does}, each as its place in `spec.says`, with the words that
    these lean on in turn. 'by': those that say who may do the command"""
    funcs = {m['function']: n for n, m in enumerate(spec.says) if 'function' in m}
    phrases = {tuple(m['word'].lower().split()): n for n, m in enumerate(spec.says) if 'word' in m}
    word = lambda ws: {phrases[w] for w in [tuple(x.lower() for x in ws)] if w in phrases}

    def by(role):
        """`actor is a Clerk`, or `actor is clerk` when there is no such word: as Checker.roles_rule reads it"""
        return word((('an' if role[0] in 'AEIOU' else 'a'), role)) or (set() if spec.records.get(role, {}).get('person') else word((role,)))

    def asked(x):
        """the words that a condition, a value or an effect asks, in the tuples of reader.py"""
        if not isinstance(x, (tuple, list)) or not x or x[0] in ('path', 'num', 'text'):
            return set()
        head, inner, out = x[0], x, set()
        if head == 'words':
            return word(x[1])                                   # one after `or` is a value, or an input
        if head == 'inside':
            inner, out = x[1:2], word(x[2] or ())
        elif head == 'call':
            inner, out = x[2], {funcs[x[1]]} if x[1] in funcs else set()
        elif head in ('q', 'count', 'sum'):                     # `some late Loan l: …`: a word, when it is no value of a Loan
            status, T = x[1:3] if head == 'count' else x[2:4]
            fields = spec.records[T]['fields'] if T in spec.records else {}
            is_value = any(status in ft.get('vals', ()) for ft in fields.values())
            inner, out = (x[1], x[-1]), word((status,)) if status and not is_value else set()
        elif head == 'becomes':
            inner = x[2:]
        elif head == 'emits':
            inner = [v for _, v in x[2]]
        elif head == 'create':
            inner = [v for *_, v in x[3]]
        elif head == 'forevery':
            inner = x[3:]
        return out.union(*[asked(y) for y in inner])

    own = [asked(reader.value(m['body'])) if m.get('how', 'means') == 'means' else set() for m in spec.says]

    def all_of(ns):
        todo, got = list(ns), set()
        while todo:
            n = todo.pop()
            if n not in got:
                got.add(n)
                todo += own[n]
        return got
    out = {r['id']: all_of(asked(reader.cond(r['cond'])) if r['kind'] == 'reject' else asked(reader.effects(r['then']))) for r in spec.rules if r['cmd'] == cmd}
    out['by'] = all_of(set().union(*map(by, spec.commands[cmd]['roles'])))
    return out


def numbered(place, its):
    """[(what, spec)] as it is said: with the rule or word it is about in front, and (2), (3) … behind what was said before"""
    seen, out = {}, []
    for what, bent in its:
        seen[what] = seen.get(what, 0) + 1
        out.append((f'{place} {what}' + (f' ({seen[what]})' if seen[what] > 1 else ''), bent))
    return out


def in_rules(text, cmd):
    """{rule: [(what, spec)]}: the spec with one mistake in a rule of this command, as a builder may make it: the rule, a part of
    its condition or one of its effects forgotten, or a comparison that is one off. No spec: it cannot be written down as one"""
    out, names, spec, doc = {}, grammar.several(text), fllc.Spec(text), increments.Doc(text)
    kinds, given = [d['fields'] for d in spec.records.values()], inputs(spec, [n for n, _ in spec.commands[cmd]['args']])
    for n, it in enumerate(doc.section('rules')[2]):
        if cmd not in it['block'].lstrip('+').split(', ') or increments.item_text(it).startswith('apply '):
            continue
        said, its = increments.item_text(it), []

        def put(what, line):
            if line is False:
                its.append((what, None))
                return
            bent = increments.Doc(text)
            rules = bent.section('rules')[2]
            if line is None:
                rules.pop(n)
                for o in rules:                                # what it was the exception to, holds always now
                    o['lines'] = [re.sub(rf'\s+unless {it["key"]}\b', '', l) for l in o['lines']]
            else:
                rules[n]['lines'] = [' ' * it['indent'] + line]
            its.append((what, bent.text()))
        put('forgotten', None)
        for what, line in misread(said, names, given, 'Rule'):
            put(what, line)
        fields = increments.fields_of('rules', it)
        if 'unless' in fields:
            v, a, b = fields['unless']
            put(f'without "unless {v}"', re.sub(r'\s+unless\s+$', '', said[:a]) + said[b:])
        v, a, b = fields.get('then', ('', 0, 0))
        guard = fllc.split_when(v)
        if guard:                                              # `when …,` is about all that follows
            a += v.rindex(guard[1]) if v.endswith(guard[1]) else 0
            v = said[a:b]
        parts = fllc.split_top(v, ';')
        for i, part in enumerate(parts if len(parts) > 1 else []):
            head = re.match(r'for every [A-Z][\w ]*? ([a-z]\w*)(?= with |:)[^:]*: ', part)       # what follows may be about the same things
            if head and i + 1 < len(parts) and not parts[i + 1].startswith('for every') and re.search(rf'\b{head.group(1)}\b', parts[i + 1]):
                f, _, v = part[head.end():].partition(' becomes ')         # such a line cannot do without an effect: a wrong one
                types = [d[f.split('.')[-1]] for d in kinds if f.split('.')[-1] in d]
                other = {'yes': 'no', 'no': 'yes'}.get(v) or next((x for d in types for x in d.get('vals', []) if x != v and v in d['vals']), None) \
                    or (f'{v} + 1' if types and all(d['k'] == 'int' for d in types) else None)
                if other:
                    put(f'with "{f} becomes {other}"', said[:a] + '; '.join(parts[:i] + [part[:len(part) - len(v)] + other] + parts[i + 1:]) + said[b:])
                else:
                    put(f'without "{part[head.end():]}"', False)
                continue
            put(f'without "{part}"', said[:a] + '; '.join(parts[:i] + parts[i + 1:]) + said[b:])
        out[it['key']] = numbered(it['key'], its)
    return out


def in_roles(text, cmd):
    """{'by': [(what, spec)]}: the spec in which anybody may do this command, and those without one of the roles in `by Clerk, Manager`"""
    doc = increments.Doc(text)
    it = next(it for it in doc.section('commands')[2] if it['block'] == cmd)
    said = increments.item_text({'lines': [l for l in it['lines'] if l.strip()]})
    roles = [n for n in nodes(said, grammar.several(text), 'Head') if n.rule == 'Term' and n.start > said.rindex(')')]
    if not roles:
        return {}
    lines = [(f'without "{said[n.start:n.end].strip()}"', [k for k in roles if k is not n]) for n in roles if len(roles) > 1] + [('forgotten', [])]
    its = []
    for what, left in lines:
        it['lines'] = [' ' * it['indent'] + said[:said.rindex(')') + 1] + (' by ' + ', '.join(said[k.start:k.end].strip() for k in left) if left else '')]
        its.append((what, doc.text()))
    return {'by': numbered('by', its)}


def word_of(m):
    """how a word of the glossary is called in what is said of a mistake in it, which no rule can be called"""
    return f'{m["function"]}(…)' if 'function' in m else f'"is {m["word"]}"'


def sentence(text, m):
    """a sentence of `spec.says` as the glossary has it, on one line or more: (the sentence, a function that gives the spec with another one
    in its place)"""
    same_one = lambda t: re.sub(r'\s', '', t).lower()                                 # `Open item` is OpenItem there
    doc = increments.Doc(text)
    for it in [it for name, _, its in doc.sections if name == 'glossary' for it in its]:
        lines = it['lines']
        code = [increments.strip_comment(l) for l in lines]
        deep = [len(c) - len(c.lstrip()) if c.strip() else None for c in code]
        under = min((d for d in deep[1:] if d is not None), default=0)
        starts = [n for n in range(1, len(code)) if deep[n] == under] + [len(code)]
        for a, b in zip(starts, starts[1:]):
            said = reader.outside_quotes(' '.join(code[a:b]), lambda t: re.sub(r'\s+', ' ', t)).strip()
            if same_one(said) == same_one(m['text']):
                def put(by):
                    it['lines'] = lines[:a] + [' ' * under + by] + lines[b:]
                    return doc.text()
                return said, put
    raise SpecError(f'the glossary has no line "{m["text"]}"')


def in_words(text, cmd):
    """{word: [(what, spec)]}: the spec with one mistake in what a word of the glossary means, for each word that a rule of this
    command leans on, or who may do it. Not a word that is taken from another file: that is built there"""
    spec, names, out = fllc.Spec(text), grammar.several(text), {}
    for m in [spec.says[n] for n in sorted(set().union(*leans(spec, cmd).values()))]:
        if m.get('how', 'means') != 'means' or 'from' in spec.terms[m['term']]:
            continue
        said, put = sentence(text, m)
        head, means, body = said.partition(' means ')
        given = inputs(spec, [n for n, *_ in m['params']] if 'params' in m else [m['param']])
        its = [(what, put(head + means + wrong)) for what, wrong in misread(body, names, given, 'Condition', 'Expression')]
        out[word_of(m)] = numbered(word_of(m), its)
    return out


def of(text, cmd):
    """{rule, 'by' or word: [(what, spec)]}: the spec with one mistake in it that a builder of this command may make"""
    return {**in_rules(text, cmd), **in_roles(text, cmd), **in_words(text, cmd)}
