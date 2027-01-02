#!/usr/bin/env python3
"""Writes a spec out in plain English, for the person who approves it and does not read FLL. This is `fll read`.

Usage: python3 english.py app.fll             the whole spec
       python3 english.py app.fll book pay    only these commands
       python3 english.py app.fll -o app.md   in a file (it is Markdown)
       python3 english.py app.fll ONE.fli     a story: what it makes new, changes and takes away (changes.py)
       python3 english.py --since main        what the specs say otherwise since a version or a branch (since.py)

No AI writes this: every sentence comes from one line of the spec, so the same spec gives the same text. Each rule, setting, word and query is in
it, with its id, so that a remark leads back to its line. It says what the spec says; whether that is right is for `fll check`.
"""
import os, re, sys, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, increments, reader
from core import ends
from core.whole import page as save
from core.plain import will_not
from core.texts import low, many, sentence

SIGN = {'=': 'is', '≠': 'is other than', '<': 'is less than', '≤': 'is at most', '>': 'is more than', '≥': 'is at least'}
TIME = {**SIGN, '<': 'is before', '≤': 'is at or before', '>': 'is after', '≥': 'is at or after'}
SUM = {'+': 'plus', '-': 'minus', '×': 'times', '÷': 'divided by'}
BUILTIN = {'date': 'the day of', 'minute': 'the time of day of', 'weekday': 'the weekday of', 'min': 'the smallest of', 'max': 'the largest of'}
KIND = {'count': 'a whole number', 'number': 'a number', 'money': 'an amount of money', 'percent': 'a percentage', 'date': 'a day', 'moment': 'a day and time',
        'yes/no': 'yes or no', 'text': 'a text', 'period': 'from one time to another'}
FIXED = {'invariant', 'integrity', 'mandatory'}
RANK = {'technical': ['technical'], 'business': ['business'], 'mandatory': ['fixed', 'mandatory']}       # what stands behind the id; a rank of `functional` says nothing
RANKS = {'technical': 'about how it is made, and weighs least', 'business': 'weighs more than one without a word behind it',
         'fixed': 'is changed only by an owner of the spec', 'mandatory': 'weighs most: no other line goes before it'}
MINUTES = {1440: 'day', 60: 'hour', 1: 'minute'}


def called(name):
    """the name of a function, before `of`: year_of -> year"""
    return re.sub(r' of$', '', low(name))


def kinds(word):
    return 'number' if word in ('count', 'number') else low(word)


def a(word):
    return f'{"an" if re.match(r"[aeiou](?!ni|se|ne)", word) else "a"} {word}'


def row(words, last='and'):
    words = list(words)
    return f'{", ".join(words[:-1])} {last} {words[-1]}' if len(words) > 1 else ''.join(words)


class English:
    """conditions, values and effects (the tuples of reader.py) in words. names: {name: (what it is called, its type)}"""
    def __init__(self, spec, names):
        self.spec, self.names = spec, names

    def within(self, more):
        return English(self.spec, {**self.names, **more})

    # ------------------------------------------------------------ conditions
    def cond(self, c, inner=False):
        """inner: it stands inside another sentence, so what has several parts is put between brackets"""
        ways = c[1]
        said = [' and '.join(self.test(t, last=i == len(w) - 1 and len(ways) == 1 and not inner) for i, t in enumerate(w)) for w in ways]
        text = 'either ' + ', or '.join(said) if len(said) > 1 else said[0]
        return f'({text})' if inner and (len(said) > 1 or len(ways[0]) > 1) else text

    def test(self, t, no=False, last=True):
        """one test. no: it says the opposite. last: nothing comes behind it, so a sentence that goes on can do without brackets"""
        k = t[0]
        if k == 'not':
            return self.test(t[1], not no, last)
        if k == 'paren':
            if len(t[1][1]) == 1 and len(t[1][1][0]) == 1:
                return self.test(t[1][1][0][0], no, last)
            return ('it is not so that ' if no else '') + self.cond(t[1], inner=True)
        if k == 'q':
            text = self.quantified(no, *t[1:])
            return text if last else f'({text})'
        if k == 'truth':
            return self.truth(t[1], no)
        if k == 'cmp':
            timed = {'date', 'moment'} & {self.type(t[2]).get('word'), self.type(t[3]).get('word')}
            sign = (TIME if timed else SIGN)[t[1]]
            return f'{self.expr(t[2])} {sign.replace("is", "is not", 1) if no else sign} {self.expr(t[3])}'
        if k == 'overlaps':
            return f'{self.expr(t[1])} {"does not overlap" if no else "overlaps"} {self.expr(t[2])}'
        if k == 'in':
            return f'{self.expr(t[1])} is {"not " if no else ""}in the list “{low(t[2])}”'
        return f'{self.expr(t[1])} is {"not " if no != t[2] else ""}{self.what(t[3], t[1])}'

    def what(self, what, left):
        if what[0] == 'inside':
            return f'inside {self.expr(what[1])}'
        if what[0] == 'expr':
            return self.expr(what[1])
        first, more = ' '.join(what[1]), what[2]
        own = first in self.type(left).get('vals', ()) and (first in ('none', 'known', 'empty') or first in self.names)      # a value that is called so
        word = f'“{first}”' if own else {'none': 'left open', 'known': 'there', 'empty': 'empty', 'given': 'filled in' if left[0] == 'path' and len(left[1]) > 1 else 'sent along'}.get(first) or (self.expr(('path', what[1])) if first in self.names else low(first))
        return row([word, *map(low, more)], 'or')

    def truth(self, e, no):
        if e[0] == 'path' and len(e[1]) > 1:
            return f'{self.path(e[1][:-1])} is {"not " if no else ""}marked “{low(e[1][-1])}”'
        return f'{self.expr(e)} is {"not " if no else ""}yes'

    def quantified(self, no, how, status, T, names, c):
        inner, kind = self.bound(status, T, names)
        body = inner.cond(c)
        if how == 'every':
            return f'{"not " if no else ""}for every {kind[0]}: {body}'
        there = (how == 'some') != no
        if len(names) > 1:
            return f'there are {"" if there else "no "}{kind[1]} for which {body}'
        return f'there is {a(kind[0]) if there else "no " + kind[0]} for which {body}'

    def bound(self, status, T, names):
        """(the words with these names in them, what the things are called: one, and two of them)"""
        t, kind = {'k': 'ref', 'T': T}, f'{low(status)} {low(T)}' if status else low(T)
        if len(names) == 1 and not any(what.startswith((f'that {low(T)}', f'{low(T)} “')) for what, _ in self.names.values()):
            return self.within({names[0]: (f'that {low(T)}', t)}), (kind, '')
        return self.within({n: (f'{low(T)} “{n}”', t) for n in names}), (f'{kind} “{names[0]}”', f'two {many(kind)} {row(f"“{n}”" for n in names)}')

    # ------------------------------------------------------------ values
    def setting(self, name):
        return f'the setting “{low(name)}”'

    def expr(self, e):
        k = e[0]
        if k in ('num', 'text'):
            return str(e[1])
        if k == 'path':
            return self.path(e[1])
        if k == 'neg':
            return f'minus {self.expr(e[1])}'
        if k == 'sum2':
            if e[1] == 'mod':
                return f'what is left of {self.part(e[2])} after dividing it by {self.part(e[3])}'
            return f'{self.part(e[2])} {SUM[e[1]]} {self.part(e[3])}'
        if k == 'range':
            return f'the time from {self.part(e[1])} to {self.part(e[2])}'
        if k == 'call':
            given = row(self.part(x) for x in e[2])
            return f'{BUILTIN.get(e[1]) or f"the “{called(e[1])}” of"} {given}' if given else f'the “{called(e[1])}”'
        status, T, names, c = e[-4:]
        inner, kind = self.bound(status, T, names)
        if k == 'count':
            return f'(how many {many(kind[0]) if "“" not in kind[0] else kind[0]} there are for which {inner.cond(c)})'
        return f'(the total of {inner.expr(e[1])}, over every {kind[0]} for which {inner.cond(c)})'

    def part(self, e):
        """a piece of a larger sum"""
        return f'({self.expr(e)})' if e[0] in ('sum2', 'range', 'neg') or e[0] == 'call' and len(e[2]) > 1 else self.expr(e)

    def path(self, parts):
        n = parts[0]
        if len(parts) == 1 or n not in self.names:
            whole = '.'.join(parts)
            fixed = {'actor': 'the person who does this', 'now': 'now', 'today': 'today', 'yes': 'yes', 'no': 'no', 'none': 'nothing', 'id': 'the new one'}
            if n not in self.names and n != 'actor':
                return self.setting(n) if whole in self.spec.settings else fixed.get(n) or f'“{low(whole)}”'
        text, t = self.names.get(n) or ('the person who does this', {'k': 'ref', 'T': 'Person'})
        for i, f in enumerate(parts[1:]):
            text = f'the {low(f)} of {text}' if i or t.get('k') == 'period' or text.startswith('the person who') or '“' in text else f'{text}’s {low(f)}'
            t = self.field(t, f)
        return text

    def field(self, t, f):
        if t.get('k') == 'period':
            return {'k': 'int', 'word': 'moment'}
        return (self.spec.records.get(t.get('T')) or {'fields': {}})['fields'].get(f, {})

    def type(self, e):
        """what kind of value this is, as far as it matters for the words"""
        if e[0] == 'path':
            if e[1][0] in ('now', 'today'):
                return {'word': 'moment'}
            t = self.names.get(e[1][0], ('', {}))[1]
            for f in e[1][1:]:
                t = self.field(t, f)
            return t
        if e[0] == 'sum2' and e[1] in '+-':
            both = [self.type(x).get('word') in ('date', 'moment') for x in e[2:4]]
            return {'word': 'moment'} if any(both) and not (e[1] == '-' and all(both)) else {}
        return {'word': 'date'} if e[0] == 'call' and e[1] == 'date' else {}

    # ------------------------------------------------------------ what a command changes
    def effects(self, text):
        when, effects = reader.effects(text)
        said, e = [], self
        for x in effects:
            said.append(e.effect(x))
            if x[0] == 'forevery':                      # what is told behind it is about each of those things
                e = self.bound(None, x[1], (x[2],))[0]
        return (f'if {self.cond(when)}: ' if when else '') + '; '.join(said)

    def effect(self, e):
        if e[0] == 'emits':
            sent = [f'{low(n)}: {self.value(v)}' if n else self.value(v) for n, v in e[2]]
            return f'others are told “{low(e[1].replace(".", " "))}”' + (f', with {row(sent)}' if sent else '')
        if e[0] == 'create':
            same = [low(f) for f, how, _ in e[3] if how == 'same']
            other = [f'its {low(f)} is {self.word(e[1], f, v) if how == "word" else self.value(v)}' for f, how, v in e[3] if how != 'same']
            text = f'there is a new {low(e[1])}' + (f' with the {row(same)} that {"was" if len(same) == 1 else "were"} given' if same else '')
            return ', and '.join([text, *([row(other)] if other else [])])
        if e[0] == 'becomes':
            return f'{self.path(e[1])} becomes {self.value(e[2], e[1])}'
        inner, kind = self.bound(None, e[1], (e[2],))
        return f'for every {kind[0]}' + (f' for which {inner.cond(e[3], inner=True)}' if e[3] else '') + f', {inner.effect(e[4])}'

    def word(self, T, f, v):
        """what a field starts with: one of its values, or a word that the spec knows"""
        if v in self.field({'T': T}, f).get('vals', ()):
            return f'“{low(v)}”'
        return 'empty' if v == 'none' else self.expr(('path', (v,)))

    def value(self, v, to=None):
        """the value that is sent or kept. to: the field that gets it"""
        cond, expr = v[1:3]
        if to and expr and expr[0] == 'path' and len(expr[1]) == 1 and expr[1][0] in self.type(('path', to)).get('vals', ()):
            return f'“{low(expr[1][0])}”'
        if expr is not None:
            return self.expr(expr) if expr != ('path', ('none',)) else 'empty'
        return f'yes when {self.cond(cond)}, and no otherwise'


class Page:
    """a whole spec as lines of Markdown"""
    def __init__(self, spec, path):
        self.spec, self.path, self.top = spec, path, English(spec, {})

    def lines(self, only=()):
        s = self.spec
        if not only:
            taken = [line for _, line in self.others()]
            yield from [*taken, ''] if taken else []
            yield from self.chapter('Words', [line for _, line in self.words()])
            yield from self.chapter('What can be set', [line for _, line in self.settings()])
            yield from self.chapter('Which no comes first', self.order())
        yield from self.chapter('What can be done', [l for c in s.commands if not only or c in only for l in self.command(c)])
        if only:
            return
        for title, said in self.statements():
            yield from self.chapter(title, [line for _, line in said])
        taken = [i['id'] for i in s.axioms + s.obligations if i.get('inherited')]
        if taken:
            yield fold(f'Taken from other specs, and written there: {", ".join(taken)}.', '')
            yield ''
        yield from self.chapter('What can be looked up', [line for _, line in self.queries()])
        yield from self.legend({w for x in s.invariants + s.promises + s.axioms + s.obligations + s.rules + s.undone if not x.get('tmpl') and not x.get('inherited') for w in marks(x)})

    def legend(self, used):
        if used:
            yield 'Behind a line: ' + '; '.join(f'“{w}” {what}' for w, what in RANKS.items() if w in used) + '.'

    def others(self):
        """the words that come from other specs, and those that other specs may use"""
        s = self.spec
        if s.uses:
            yield 'uses', fold(f'Builds on these specs: {row(s.uses)}.', '')
        if s.publishes:
            yield 'publishes', fold('Other specs may use: ' + '; '.join(T + (f' (its {row(map(low, fields))})' if fields else ' (that it is there, and nothing of it)') for T, fields in s.publishes.items()) + '.', '')

    def statements(self):
        """[(title, [(id, line)])]"""
        s = self.spec
        return [('What always holds', [(i['id'], item(sentence(self.top.cond(reader.cond(i['text']))), i)) for i in s.invariants]),
                ('What happens in time', [(i['id'], item(i['text'], i)) for i in s.promises]),
                ('What else counts', [(i['id'], item(self.counts(i), i)) for i in s.axioms + s.obligations if not i.get('inherited') and not will_not(i['text'])]),
                ('What it does not do, on purpose', [(i['id'], item(self.counts({**i, 'text': sentence(will_not(i['text']))}), i)) for i in s.axioms if not i.get('inherited') and will_not(i['text'])])]

    def queries(self):
        return [(reader.query(q)[0], fold(self.query(q), '- ')) for q in self.spec.queries]

    def counts(self, i):
        """a sentence of the axioms or obligations, and what it is about"""
        about = i.get('about')
        kind = {'behaviour': 'For what the app does: ', 'build': 'For how the app is built: '}.get(i.get('kind'), '')
        return kind + i['text'] + (f' It is about: {", ".join(x if x in self.spec.terms else low(x) for x in about)}.' if about else '')

    def chapter(self, title, lines):
        if lines:
            yield from [f'## {title}', '', *lines]
            if lines[-1]:
                yield ''

    # ------------------------------------------------------------ words and numbers
    def order(self):
        return [fold('When more than one of these holds, the first one is told: ' + ', '.join(f'“{low(r)}”' for r in self.spec.refusals) + '.', '')] if self.spec.refusals else []

    def words(self):
        """[(what it is about: (word,) or (word, field), line)]"""
        out = []
        for name, d in self.spec.terms.items():
            out.append(((name,), fold(f'**{name}**: {d["def"]}' + (' This is a person.' if d['person'] and name != 'Person' else ''), '- ')))
            for f, t in d.get('fields', {}).items():
                out.append(((name, f), fold(f'{low(f)}: {self.kind(t)}', '  - ')))
        for param, phrase, body, term in self.spec.preds:
            T = term if isinstance(term, str) else None
            who = T and low(" ".join(phrase)) == a(low(T))      # `p is a Friend means p in friends`: somebody is a friend, not a friend
            e = self.top.within({param: ('that person' if who else low(T) if T else param, {'k': 'ref', 'T': T})})
            out.append(((f'{T} is {" ".join(phrase)}',), fold(f'{"Somebody" if who else sentence(low(T) if T else param)} is **{low(" ".join(phrase))}** when {e.cond(reader.cond(body))}.', '- ')))
        for name, d in self.spec.funcs.items():
            out.append(((f'{name}()',), fold(self.function(name, d), '- ')))
        return out

    def kind(self, t):
        what = (row(map(low, t['vals']), 'or') if t['k'] == 'enum' else a(low(t['T'])) if t['k'] == 'ref' else KIND.get(t.get('word'), 'a number'))
        return what + (', may be left open' if t.get('opt') else '') + (', and none is ever inside itself' if t.get('tree') else '') + (', never changes' if t.get('fixed') else '')

    def function(self, name, d):
        given = {p[0]: (f'{kinds(p[1])} “{p[0]}”' if len(d['params']) > 1 else f'the {kinds(p[1])}', self.input(p[1])) for p in d['params']}
        head = f'The **{called(name)}** of {row(what for what, _ in given.values())}' if given else f'The **{called(name)}**'
        if d['how'] != 'means':
            return f'{head} is {KIND.get(d["body"]) or a(low(d["body"]))}. How it is worked out is not said here.'
        return f'{head} is {self.top.within(given).value(reader.value(d["body"]))}.'

    def input(self, word):
        return {'k': 'ref', 'T': word} if word in self.spec.terms else {'k': 'period'} if word == 'period' else {'word': word}

    def settings(self):
        s = self.spec
        out = [(n, fold(f'{low(n)}: {v.strip("[]") or "nobody yet"}', '- ')) for n, v in s.values.items()]
        return out + [(f'where {r}', fold(f'always: {self.top.cond(reader.cond(r))}', '- ')) for r in s.relations]

    # ------------------------------------------------------------ one command
    def command(self, name):
        head, told = self.told(name)
        yield f'### {sentence(low(name))}'
        yield ''
        yield from [line for _, line in head]
        yield ''
        for title, say in told:
            if say:
                yield from [title, *[line for _, line in say], '']

    def told(self, name):
        """([(what, line)] of who may do it and what is given, [(title, [(id, line)])] of its rules)"""
        s, c = self.spec, self.spec.commands[name]
        rules = [r for r in s.rules + s.undone if r['cmd'] == name]
        e = self.top.within(self.given(name, rules))
        sent = [self.asked(n, t, e.names[n], c['shapes'].get(n) or {}) for n, t in c['args']]
        id = lambda r: r['id'] if not r.get('tmpl') else f'{r["tmpl"]} {r["T"] or r["arg"]}'
        return ([('who', 'Who: ' + (row((low(r) for r in c['roles']), 'or') if c['roles'] else 'anybody')), ('given', fold('Given: ' + (row(sent) or 'nothing'), ''))],
                [('Only when:', [(id(r), self.needs(r, e)) for r in rules if r['kind'] == 'reject' and r.get('form') == 'requires']),
                 ('Not when:', [(id(r), self.refuses(r, e)) for r in rules if r['kind'] == 'reject' and r.get('form') != 'requires']),
                 ('Then:', [(id(r), item(e.effects(r['then']), r)) for r in rules if r['kind'] == 'does']),
                 ('Taken back:', [(id(r), self.undone(r, e)) for r in rules if r['kind'] == 'undone'])])

    def given(self, name, rules):
        """{input: (what it is called, its type)}"""
        s, out = self.spec, {}
        for n, t in s.commands[name]['args']:
            T = next((r['T'] for r in rules if r.get('tmpl') and (r['tmpl'] == 'Unique' and n == 'id' or r['tmpl'] == 'Exists' and r.get('arg') and low(r['T']) == low(n))), None)
            if n == 'id' and not T:
                T = next((ef[1] for r in rules if r['kind'] == 'does' for ef in reader.effects(r['then'])[1] if ef[0] == 'create' and ef[2] == 'id'), None)
            made = n == 'id' and T
            kind = self.input(T or t) if T or t else self.looked_up(name, n)
            out[n] = (f'the new {low(T)}' if made else f'the given {low(n)}', kind)
        return out

    def looked_up(self, name, n):
        """the type of an input that is written without one: that of a term or field called so"""
        T = next((T for T in self.spec.terms if low(T) == low(n)), None)
        if T:
            return {'k': 'ref', 'T': T}
        return next((d['fields'][n] for d in self.spec.records.values() if n in d['fields']), {})

    def asked(self, n, t, name, shape):
        what = name[0] if name[0].startswith('the new') else low(n)
        more = [w for w in (self.sort(n, t), re.search(r'\boptional\b', t or '') and 'may be left out', shape.get('trimmed') and 'without spaces around it',
                            shape.get('cut') and f'cut at {shape["cut"]} signs') if w]
        return what + (f' ({", ".join(more)})' if more else '')

    def sort(self, n, t):
        """the kind of an input, when the spec gives one that its name does not say"""
        t = re.sub(r'\b(optional|fixed)\b', '', t or '').strip()
        if '|' in t:
            return row((low(w.strip()) for w in t.split('|')), 'or')
        return KIND.get(t) or (a(low(t)) if t and low(t) != low(n) else '')

    def needs(self, r, e):
        cond = e.cond(reader.cond(r['need']))
        if r.get('if'):
            cond = f'if {e.cond(reader.cond(r["if"]))}: {cond}'
        return item(f'{cond}. {self.but(r, e)}Otherwise: “{low(r["reason"])}”', r)

    def refuses(self, r, e):
        if r.get('tmpl') in ('Unique', 'Exists'):
            there = f'there is {f"already such {a(low(r['T'] or r['arg']))}" if r["tmpl"] == "Unique" else f"no such {low(r['T'] or r['arg'])}"}'
            return item(f'{there}. Then: “{low(r["reason"])}”', r)
        return item(f'{e.cond(reader.cond(r["cond"]))}. {self.but(r, e)}Then: “{low(r["reason"])}”', r)

    def but(self, r, e):
        """`unless M1`: the case in which the rule does not count"""
        if not r.get('unless'):
            return ''
        other = next((x for x in self.spec.rules if x['id'] == r['unless'] and x['cmd'] == r['cmd']), None)
        when = (reader.effects(other['then'])[0] if other and other['kind'] == 'does' else reader.cond(other['cond']) if other else None)
        return f'This does not count when {r["unless"]} applies' + (f', so when {e.cond(when)}' if when else '') + '. '

    def undone(self, r, e):
        """`undone when …, by drop(room = new Room) within 10 minutes, leaving …`"""
        sent = [f'{low(n)} is ' + (e.path((n,)) if v is None else f'the new {low(v[1])}' if v[0] == 'new' else e.value(v)) for n, v in r['sent']]
        text = (f'when {e.cond(r["when"])}: ' if r['when'] else '') + f'it can be taken back with “{low(r["by"])}”'
        if r['within']:
            n, unit = r['within']
            text += f', within {n if isinstance(n, int) else e.setting(n) + " in"} {MINUTES[unit]}{"s" * (n != 1)}'
        text += f', where {row(sent)}' if sent else ''
        return item(text + '. Then everything is as it was' + (f', except {row(self.stays(x) for x in r["leaving"])}' if r['leaving'] else ''), r)

    def stays(self, x):
        """what an undo need not put back"""
        if x[0] == 'field':
            return f'the {low(x[2])} of {a(low(x[1]))}'
        _, status, T, name, cond = x
        if not name:
            return f'{a(low(status))} {low(T)}' if status else a(low(T))
        inner, kind = self.top.bound(status, T, (name,))
        return f'{a(kind[0])} for which {inner.cond(cond, inner=True)}'

    def query(self, q):
        name, inputs, gives, axiom = reader.query(q)
        head = sentence(low(name)) + (f', for {row(low(n) for n, _ in inputs)}' if inputs else '')
        behind = re.sub(r'.*\bis described by axiom \w+', '', q)
        return f'{head}: {gives}' if gives else f'{head}: see {axiom}{behind}'


def fold(text, first):
    return '\n'.join(textwrap.wrap(text, 116, initial_indent=first, subsequent_indent=' ' * len(first), break_long_words=False, break_on_hyphens=False))


def marks(x):
    return RANK.get(x['rank'], ['fixed'] * (x['rank'] in FIXED))


def item(text, x):
    """one line of a list, with the id of its rule. What a template says (`apply Exists(Dock)`) has no id"""
    mark = [] if x.get('tmpl') else [x['id']] + marks(x)
    return fold(re.sub(r'\s+', ' ', text) + (f'\u00a0\u00a0({", ".join(mark)})'.replace(', ', ',\u00a0') if mark else ''), '- ').replace('\u00a0', ' ')


def read(path, only=()):
    """the whole text, or SpecError"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    spec = fllc.whole(text, path)
    wrong = [c for c in only if c not in spec.commands]
    if wrong:
        from core.hints import meant
        raise fllc.SpecError(f'there is no command {wrong[0]}' + meant(wrong[0], spec.commands, many=30))
    return '\n'.join([f'# {spec.context}', '', *Page(spec, path).lines(only)]).rstrip() + '\n'


def warned(text, path):
    """the same text, with a line under its title when the quick checks find the spec wrong: then it may not say what is meant"""
    from stories.files import cut, mistakes
    with open(path, encoding='utf-8') as f:
        wrong = mistakes(f.read(), path)
    if not wrong:
        return text
    head, rest = text.split('\n', 1)
    note = f'**Not right yet.** The checker finds {len(wrong)} mistake{"s" * (len(wrong) > 1)} in this spec, so this may not be what is meant: {cut(wrong[0])}. `fll check {path}` tells what to do.'
    return f'{head}\n\n{fold(note, "")}\n{rest}'


def main(argv):
    out = None
    if '-o' in argv[:-1]:
        i = argv.index('-o')
        out, argv = argv[i + 1], argv[:i] + argv[i + 2:]
    if not argv or any(x.startswith('-') and x not in ('--from', '--others', '--since') for x in argv):
        ends.usage(__doc__)
    whole = True
    try:
        if '--since' in argv:
            import since
            text, whole = since.tell(argv)
        elif '--from' in argv or any(a.endswith('.fli') for a in argv):
            import changes
            text = changes.read(argv)
        else:
            text = warned(read(argv[0], argv[1:]), argv[0])
        if out:
            save(out, text)
    except (OSError, UnicodeDecodeError) as e:
        ends.stop(e)
    except fllc.SpecError as e:
        ends.stop(e, f'{argv[0]}: {e}. `fll check {argv[0]}` says more')
    except IndexError:
        ends.usage(__doc__)
    except increments.IncError as e:
        ends.stop(e)
    print(f'{out} is there' if out else text, end='\n' if out else '')
    return 0 if whole else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
