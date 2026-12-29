"""All specs of a folder in one SQLite index: every rule, word, limit and command is an item, and links say which speaks of which."""
import collections, os, re
import fllc, increments, sqlite3
from .reading import Ask, Reader, parts, spaced, specs


TABLES = """
create table item(id integer primary key, app text, context text, kind text, name text, rank text, text text, file text, line int);
create table link(src int, dst int, primary key(src, dst)) without rowid;
create index named on item(name);
create index back on link(dst);
create virtual table words using fts5(body);
"""


def build(root, dst=':memory:', changed=None):
    if dst != ':memory:' and os.path.exists(dst):
        os.remove(dst)
    db = sqlite3.connect(dst)
    db.executescript(TABLES)
    read = specs(root, changed)
    double = [c for c, n in collections.Counter(s.context for _, _, s, _ in read).items() if n > 1]
    if double:
        raise Ask(f'two specs are called {double[0]}')
    index = Index(db, os.path.abspath(root))
    for app, f, s, text in read:
        index.items(app, os.path.relpath(os.path.abspath(f), index.base), s, text)
    for _, _, s, _ in read:                                # once every item has its number
        Links(index, s).all()
    db.commit()
    return db


class Index:
    def __init__(self, db, base):
        self.db, self.base, self.ids = db, base, {}        # (context, kind, name) -> the number of the item

    def items(self, app, f, s, text):
        """every item of one spec"""
        def add(kind, name, rank, text, line=0):
            k = (s.context, kind, name)
            if k not in self.ids:
                self.ids[k] = self.db.execute('insert into item(app, context, kind, name, rank, text, file, line) values(?,?,?,?,?,?,?,?)',
                                              (app, s.context, kind, name, rank, text, f, line)).lastrowid
                self.db.execute('insert into words(rowid, body) values(?,?)', (self.ids[k], spaced(f'{name} {text}')))
        add('context', s.context, None, 'uses ' + ', '.join(s.uses) if s.uses else '', 1)
        rank = {x['id']: x['rank'] for x in s.rules + s.undone + s.invariants + s.promises + s.axioms + s.obligations}
        for kind, name, body, line, _ in parts(text):
            add(kind, fllc.one_word(name) if kind == 'word' else name, rank.get(name), body, line)
        own = increments.Doc(text).section('settings')
        have = {p.split()[0] for i in (own[2] if own else []) for p in fllc.split_top(increments.item_text(i)) if p.strip()}
        for n in [*s.settings, *sorted(s.list_settings)]:
            if n in have:
                v = s.settings.get(n)
                shown = '' if v is None else f' {v["default"] // 60}:{v["default"] % 60:02}' if v['clock'] else f' {v["default"]}'
                add('limit', n, None, n + (shown or ' (a list of people)'))
        for _, ph, b, T in s.preds:
            if not s.terms[T].get('from'):
                add('meaning', ' '.join(ph), None, f'is {" ".join(ph)} means {b}')
        for n, d in s.funcs.items():
            if not s.terms[d['term']].get('from'):
                add('function', n, None, f'{n}({", ".join(" ".join(p) for p in d["params"])}) {d["how"]} {d["body"]}')


class Links:
    """what the items of one spec speak of"""
    def __init__(self, index, s):
        self.db, self.ids, self.s, self.r = index.db, index.ids, s, Reader(s)
        self.taken = {T: d['from'] for T, d in s.terms.items() if d.get('from')}      # the words of other contexts, and whose they are

    def at(self, kind, name):
        """the item a name stands for: in this spec, or in the one that owns the word"""
        got = self.ids.get((self.s.context, kind, name))
        for owner in dict.fromkeys(self.taken.values()) if got is None else ():
            got = got or self.ids.get((owner, kind, name))
        return got

    def link(self, src, names):
        self.to(src, [self.at(kind, n) for kind, n in names])

    def to(self, src, items):
        for dst in items:
            if dst and dst != src:
                self.db.execute('insert or ignore into link values(?,?)', (src, dst))

    def all(self):
        s, r, at, link = self.s, self.r, self.at, self.link
        self.context()
        for c in s.commands:
            self.command(c)
        for x in s.invariants + s.promises:
            link(at('invariant', x['id']) or at('promise', x['id']), r.through(x['text']))
        for x in s.axioms:
            if not x.get('inherited'):
                about = {(k, n) for n in x['about'] or [] for k in ('word', 'limit') if at(k, n)}
                rules = {('rule', n) for n in re.findall(r'\b[A-Z]\w*\d\w*\b', x['text'])}
                link(at('axiom', x['id']), r.direct(x['text'], prose=True) | about | rules)
        for _, ph, b, T in s.preds:
            if T not in self.taken:
                link(at('meaning', ' '.join(ph)), r.through(b, [('word', T)]))
        for n, d in s.funcs.items():
            if d['term'] not in self.taken:
                link(at('function', n), r.through(' '.join([d['body']] + [' '.join(p) for p in d['params']])))
        for T, d in s.terms.items():
            if T not in self.taken:
                link(at('word', T), {('word', ft['T']) for ft in d['fields'].values() if ft.get('T')})
        for q in s.queries:
            m = re.match(r'(\w+)', q)
            if m:
                link(at('query', m.group(1)), r.through(q))

    def context(self):
        """the contexts that this one uses, the obligations that bind it, the words that it takes"""
        s, me = self.s, self.ids[self.s.context, 'context', self.s.context]
        self.to(me, [self.ids.get((u, 'context', u)) for u in s.uses])
        self.to(me, [self.ids.get((o['inherited'], 'obligation', o['id'][len(o['inherited']) + 1:])) for o in s.inherited])
        self.link(me, [('word', T) for T in self.taken])

    def command(self, c):
        s, r, at, link, d = self.s, self.r, self.at, self.link, self.s.commands[c]
        rules = [x for x in s.rules if x['cmd'] == c]
        head = r.through(' '.join([a + ' ' + str(t or '') for a, t in d['args']] + d['roles']))
        things = {n for k, n in head if k == 'word'}
        link(at('command', c), head)
        # what an input is: said in the command, or by the field of the thing that keeps it
        made = {T for x in rules for k, T in r.through(str(x.get('T') or '') + ' ' + str(x.get('body') or '')) if k == 'word'} | things
        kind = {a: str(t) if t else ' '.join(s.terms[T]['fields'][a].get('T') or '' for T in sorted(made) if a in s.terms[T]['fields'])
                for a, t in d['args']}
        for x in rules:
            said = ' '.join(str(x.get(k) or '') for k in ('cond', 'body', 'T', 'arg'))
            names = r.through(said, [('word', T) for T in things])
            src = at('rule', x['id'])
            if src:                                                   # a field of an input counts, an input it does not name does not
                named = r.direct(said + ' ' + ' '.join(kind[a] for a in kind if re.search(rf'\b{a}\b', said)))
                link(src, named | {n for n in names if n not in head})
            link(at('command', c), names | ({('rule', x['id'])} if src else set()))
        for u in [x for x in s.undone if x['cmd'] == c]:                  # the other command, a limit in `within`, what it sends and leaves
            names = r.through(u['text'], [('word', T) for T in things]) | {('command', u['by'])}
            link(at('rule', u['id']), names)
            link(at('command', c), {('rule', u['id'])})
