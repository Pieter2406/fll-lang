#!/usr/bin/env python3
"""The part of a spec that some commands need, so who builds them reads that and not the whole spec.

  python3 checker/slice.py spec.fll COMMAND … [-o part.fll]     the part, as a spec of its own (fllc reads it)
  python3 checker/slice.py spec.fll COMMAND … --prove           also: is it proved that each command does the same in it? exit 1 if not

What stays, by what the commands name (never by a search):
  - the commands, with every rule that stands under them, also the ones they share with others (a line `undone by put_back(…)`
    only when put_back is one of them);
  - the terms they speak of, and the terms that a field of those points to; of a term only the meanings that are used;
  - the settings that are named in what stays;
  - the invariants about a field that these commands set; with --prove also those that their code may lean on;
  - the obligations (through `uses`), and the axioms that name a rule or a command that stays.
What is left out is counted in a comment at the top, so a reader knows that there is more, and where.
--prove compares the part with the whole spec, with the prover of story.py: `keep` means that the code for a command is the
same, whichever of the two it was built from.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, increments, rules, story
from core.whole import page as save

WORDS = re.compile(r'[A-Za-z_]\w*')


def said(it):
    return ' '.join(' '.join(increments.strip_comment(l) for l in it['lines']).split())


def of_block(it, cmds):
    return [c for c in it['block'].lstrip('+').split(', ') if c in cmds]


def part(text, cmds, path=None, also=()):
    """(the part as a spec, {kind: [names left out]})"""
    spec = fllc.whole(text, path)
    miss = [c for c in cmds if c not in spec.commands]
    if miss:
        raise rules.Ask(f'there is no command {", ".join(miss)}')
    doc = increments.Doc(fllc.link(text, path))
    items = lambda name: (doc.section(name) or [0, 0, []])[2]
    heads = [h for h in items('commands') if of_block(h, cmds)]
    out_of_it = lambda x: increments.says_undo(x) and not any(u['by'] in cmds for u in spec.undone if u['id'] == x['key'])
    rows = [x for x in items('rules') if of_block(x, cmds) and not out_of_it(x)]
    kept = Kept(spec, cmds, ' '.join(said(x) for x in heads + rows), also)
    if any(increments.says_undo(x) for x in rows):             # that everything comes back can rest on any invariant about what stays
        about = lambda i: set(WORDS.findall(i['text'])) & set(spec.terms)
        kept = Kept(spec, cmds, ' '.join(said(x) for x in heads + rows), {*also, *(i['id'] for i in spec.invariants if about(i) <= kept.terms)})

    out = {'commands': [c for c in spec.commands if c not in cmds]}
    cut_commands(doc, heads, rows, cmds)
    out['terms'] = cut_glossary(items('glossary'), kept)
    ids = {x['id'] for x in spec.rules if x['cmd'] in cmds}
    for sec, keep in (('invariants', lambda it: it['key'] in kept.invariants),
                      ('axioms', lambda it: any(re.search(rf'\b{re.escape(n)}\b', said(it)) for n in [*ids, *cmds]))):
        now = items(sec)
        out[sec] = [it['key'] for it in now if not keep(it)]
        now[:] = [it for it in now if keep(it)]
    out['queries'] = [it['key'] for it in items('queries')]
    out['promises'] = [it['key'] for it in items('promises')]
    whole = ' '.join(kept.texts) + ' ' + ' '.join(said(it) for s in ('glossary', 'axioms', 'commands', 'rules') for it in items(s))
    out['settings'] = cut_settings(items('settings'), tied(items('settings'), set(WORDS.findall(whole))))
    fllc.keep_order(doc)
    empty = {'publishes', 'queries', 'promises', 'possible', 'obligations'}
    doc.sections[:] = [s for s in doc.sections if s[1] is None or s[2] and s[0] not in empty or s[0] in ('uses', 'context')]
    out = {k: v for k, v in out.items() if v}
    note = f'# Part of {spec.context}: what {", ".join(cmds)} need{"s" if len(cmds) == 1 else ""}. Left out: ' + (
        ', '.join(f'{len(v)} {k}' for k, v in out.items()) or 'nothing') + '.'
    body = [l for i, l in enumerate(doc.text().split('\n')) if not (l.startswith('#') and i < 40)]
    at = next((i for i, l in enumerate(body) if l.startswith('context ')), -1)
    body.insert(at + 1, note)
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(body)), out


class Kept:
    """what stays: the names of terms, meanings, functions and invariants. `texts` holds every text that stays and is read for more
    names: first the lines of the commands, then those of what they name. also: invariants that stay in any case"""
    def __init__(self, spec, cmds, lines, also):
        self.spec, self.r = spec, rules.Reader(spec)
        self.terms, self.meanings, self.functions, self.invariants = set(), set(), set(), []
        self.fields_of = {T: set(d['fields']) for T, d in spec.terms.items()}
        self.own = lines + ' ' + ' '.join(str(x.get(k) or '') for x in spec.rules if x['cmd'] in cmds for k in ('cond', 'body', 'T', 'arg'))
        self.texts = [self.own]
        words = {n for k, n in self.r.through(self.own) if k == 'word'}
        for c in cmds:                                     # an input without a type has the type of the field it is called after
            for a, t in spec.commands[c]['args']:
                if not t:
                    self.terms |= {T for T in spec.terms if a in self.fields_of[T] and T in words}
        self.grow()
        self.roles({w for c in cmds for w in spec.commands[c]['roles']})
        if not self.terms:                                 # a command that speaks of nothing: a spec has at least one term
            self.terms.add(next(iter(spec.terms)))
            self.grow()
        self.invariants_about(cmds, also)

    def grow(self):
        """everything the kept texts name, until nothing is added"""
        spec, r, before = self.spec, self.r, None
        while before != (before := (len(self.terms), len(self.meanings), len(self.functions), len(self.texts))):
            names = set().union(*[r.through(t) for t in self.texts])
            self.terms.update(n for k, n in names if k == 'word')
            for k, n in names:
                if k == 'meaning' and n not in self.meanings:
                    self.meanings.add(n)
                    self.texts.extend(b for ph, b, _ in r.meanings if ph == n)
                    self.terms.update(T for ph, _, T in r.meanings if ph == n)
                if k == 'function' and n not in self.functions:
                    self.functions.add(n)
                    d = spec.funcs[n]
                    self.terms.add(d['term'])
                    self.texts.append(' '.join([d['body']] + [' '.join(p) for p in d['params']]))
            for T in list(self.terms):
                self.terms.update(f['T'] for f in spec.terms[T]['fields'].values() if f.get('T') in spec.terms)

    def roles(self, roles):
        """who may give a command: said by a meaning that nobody names"""
        for role in roles:
            self.terms.add(role)
            self.meanings |= {ph for ph, _, T in self.r.meanings if T == role}
            self.texts.extend(b for _, b, T in self.r.meanings if T == role)
        self.grow()

    def invariants_about(self, cmds, also):
        """those about a field that these commands make or change"""
        spec, r = self.spec, self.r
        core = {n for k, n in r.through(self.own) if k == 'word'}
        does = ' '.join(x.get('text') or '' for x in spec.rules if x['cmd'] in cmds and x['kind'] != 'reject')
        sets = set(re.findall(r'(\w+) becomes\b', does))
        made = {T for T in core if re.search(rf'\bcreate {re.escape(T)}\b', does)}
        used = {(T, f) for T in core for f in self.fields_of[T] if f in sets or T in made}
        used |= {(T, v) for T, f in used for v in spec.terms[T]['fields'][f].get('vals', ())}        # `docked Stay s` is about its status
        for inv in spec.invariants:
            names = {n for k, n in r.through(inv['text']) if k == 'word'}
            body = ' '.join([inv['text']] + [b for ph, b, _ in r.meanings if ('meaning', ph) in r.direct(inv['text'])]
                            + [spec.funcs[n]['body'] for k, n in r.direct(inv['text']) if k == 'function'])
            if inv['id'] in also or any((T, f) in used for T in names for f in WORDS.findall(body)):
                self.invariants.append(inv['id'])
                self.texts.append(inv['text'])
        self.grow()


def cut_commands(doc, heads, rows, cmds):
    """only these commands and rules; of a line of shared rules (`put, shut`) only the commands that stay"""
    for name, its in (('commands', heads), ('rules', rows)):
        doc.section(name)[2][:] = its
    for h in heads:
        some = of_block(h, cmds)
        if h['block'].startswith('+') and h['block'] != '+' + ', '.join(some):
            old, new = h['block'], '+' + ', '.join(some)
            h['lines'][0] = h['lines'][0].replace(old[1:], new[1:], 1)
            if len(some) == 1:
                new = some[0]
            for x in rows:
                if x['block'] == old:
                    x['block'] = new
            h['block'] = None if len(some) == 1 or any(g is not h and g['block'] == new for g in heads) else new      # two lines may now say the same
    doc.section('commands')[2][:] = [h for h in heads if h['block'] is not None]


def cut_glossary(its, kept):
    """the terms that stay, with only the meanings that are used; gives the terms that go"""
    joined = lambda phrase: phrase.replace(' ', '').lower()             # `within Opening hours` is `within OpeningHours` to the checker
    gone, meanings = [], {joined(m) for m in kept.meanings}
    for it in list(its):
        T = fllc.one_word(it['key'])
        if T not in kept.terms:
            gone.append(T)
            its.remove(it)
            continue
        definition, fields, says = increments.term_model(it)
        want = {n: l for n, l in says.items() if (n[:-2] in kept.functions if n.endswith('()') else joined(n[3:]) in meanings)}
        if want != says:
            cut = {i for n, g in increments.term_body(it)[2] if n not in want for i in g}
            it['lines'] = [l for i, l in enumerate(it['lines']) if i not in cut]
            if increments.term_model(it) != (definition, fields, want):
                raise rules.Ask(f'{T}: its meanings could not be taken apart')
    return gone


def tied(its, names):
    """these names, and the settings that a line `where …` ties to them"""
    ties = [set(WORDS.findall(r)) for it in its for _, r in increments.relations(it)]
    while more := [t for t in ties if t & names and not t <= names]:
        names = names.union(*more)
    return names


def cut_settings(its, names):
    """the settings with one of these names; gives the names of the others"""
    gone = []
    for it in its[:]:
        parts = increments.setting_parts(it)
        gone = [p.text.split()[0] for p in parts if p.text.split()[0] not in names] + gone
        left = [p.text for p in parts if p.text.split()[0] in names]
        ties = [r for _, r in increments.relations(it) if not set(gone) & set(WORDS.findall(r))]
        it['lines'] = [' ' * it['indent'] + ', '.join(left), *(' ' * it['indent'] + r for r in ties), '']
        if not left:
            its.remove(it)
    return gone


def only(text, cmds):
    """the whole spec with these commands alone: the others don't matter for what these do"""
    doc = increments.Doc(text)
    heads, rows = doc.section('commands')[2], doc.section('rules')[2]
    rows[:] = [x for x in rows if of_block(x, cmds) and not increments.says_undo(x)]
    heads[:] = [h for h in heads if of_block(h, cmds)]
    return doc.text()


class Beside(story.Story):
    """the whole spec and a part of it. That a field of a thing points to something that exists (I0) is no loss when the thing
    itself is not in the part: with none of those things about it holds, so every situation of the part is one of the whole."""
    def leans(self, reads):
        self.loose = [r for r in self.loose if set(WORDS.findall(r)) & set(self.b.settings)]      # settings that are not in the part tie nothing there
        gone = lambda i: (m := re.match(r'I0\.(\w+)\.', i)) and m.group(1) not in self.b.terms
        return [i for i in super().leans(reads) if not gone(i)]


def proved(text, small, cmds):
    """{command: [why it is not proved to do the same]}"""
    was, now = fllc.Spec(text).settings, fllc.Spec(small).settings
    other = [f'setting {n} is not what it was' for n, d in now.items() if n not in was or was[n]['default'] != d['default']]
    out = {}
    for c in cmds:
        s = Beside(story.alone(text, c), story.alone(small, c)).run()
        do, why = s.commands.get(c, ('new', s.bad))
        out[c] = other + ([] if do == 'keep' else why or [do])
    return out


def undone(text, small):
    """({(a line `undone by …` of the part, its command)} proved in the whole spec and not in the part, the same the other way round)"""
    if not fllc.Spec(small).undone:
        return set(), set()
    whole, now = (fllc.check_text(t, keep=True)[1].proved for t in (text, small))
    return tuple({u for u in now if whole.get(u) == ok and now[u] != ok} for ok in (True, False))


def fitting(text, cmds, path=None):
    """(the part, what was left out, {command: [why it is not proved the same]}): with the invariants the prover asks for, and those
    that one of the part cannot be proved without"""
    text, also = fllc.link(text, path), set()
    spec = fllc.Spec(text)
    invs = {i['id']: i['text'] for i in spec.invariants}
    reach = lambda Ts: Ts | {f['T'] for T in Ts for f in spec.terms[T]['fields'].values() if f.get('T') in spec.terms}
    while True:
        small, out = part(text, cmds, also=also)
        why = proved(text, small, cmds)
        left, about = set(out.get('invariants', [])), lambda i: set(WORDS.findall(invs[i])) & set(spec.terms)
        told = [t for w in why.values() for t in w]
        more = {m.group(1) for t in told for m in [re.match(r'(\S+) no longer holds', t)] if m} & left
        for i in {m for t in told for m in re.findall(r'\[P3\] (\S+) can be broken', t)}:
            of = re.match(r'I0\.(\w+)\.', i)                              # that a field of a thing is given and exists: no line of the file
            if not of and i not in invs:
                continue
            near = reach({of.group(1)} if of else about(i))
            more |= {j for j in left if about(j) & near} or left          # what it leans on may stand further away: then all of them
        if not more:
            lost, won = undone(text, small)                              # won: a command that is not in the part puts such a text there
            more = left if lost else set()
            for u, c in sorted(lost | won) if not more else []:
                why[c].append(f'{u} is proved in ' + ('the whole spec, and not in the part' if (u, c) in lost else 'the part, and not in the whole spec'))
        if not more:
            return small, out, why
        also |= more


def main():
    args = sys.argv[1:]
    prove = '--prove' in args
    args = [a for a in args if a != '--prove']
    to = None
    if '-o' in args[:-1]:
        i = args.index('-o')
        to = args[i + 1]
        del args[i:i + 2]
    if len(args) < 2:
        ends.usage(__doc__)
    try:
        text = fllc.read_spec(args[0])
        small, _, why = fitting(text, args[1:]) if prove else (*part(text, args[1:]), {})
    except (rules.Ask, OSError, fllc.SpecError, increments.IncError) as e:
        sys.exit(f'✗ {e}')
    if to:
        save(to, small)
    else:
        print(small)
    for c, w in why.items():
        print(f'{c}: ' + ('proved the same' if not w else 'NOT proved the same: ' + '; '.join(w)), file=sys.stderr)
    sys.exit(1 if any(why.values()) else 0)


if __name__ == '__main__':
    main()
