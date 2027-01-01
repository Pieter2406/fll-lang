#!/usr/bin/env python3
"""Is this law carried out, article by article? The articles stand as data in the folder with the specs; an AI proposes which rules carry out
an article, a person approves, and only that counts.

  python3 checker/law.py show FOLDER LAW [APP] [--at TIME]   the level of every article, for each app
  python3 checker/law.py show FOLDER LAW APP ARTICLE         all there is to say of one: its text, the rules, who approved that and when
  python3 checker/law.py ask FOLDER LAW APP [CONTEXT …] -o ask.md       for an AI: the articles to look at, and the rules of the app, or only
                                                         those of these specs: `rules.py find` says which ones speak of the subject
  python3 checker/law.py propose FOLDER LAW APP answer.txt --ai NAME    writes down what it answered; that counts for nothing yet
  python3 checker/law.py approve FOLDER LAW APP ARTICLE … --by NAME     a person says that it is right; ARTICLE=RULE for one rule of it
  python3 checker/law.py reject FOLDER LAW APP ARTICLE … --by NAME      and that it is not: the proposal goes

A law is a file such as LAW-1.law.json (LAW is then LAW-1): {"title": …, "version": …, "source": …, "for": [apps], "articles": {"3.1.2":
{"title": …, "text": …}}}. "for" are the apps that it is about; without it, the apps that speak of it. An answer has a line for each article:
  3.1.2 <- RULE, RULE: why          3.1.2 no: why it does not apply          3.1.2 open: what no rule says yet

The levels: not looked at; not in the spec (no rule says it, and a person saw that); does not apply; in the spec (a rule says it); proved or tested (the checker proves it of every step, or an approved
example shows it, where a rule refuses or does something); live (and the spec that was deployed last says the same, see live.py). An article is as far as the weakest of its rules, and
`partly` when something is open. When the article, the rule, or a limit or meaning in that rule gets another text, the approval is void: look again.
A level says what the spec, its proofs and its record show. It is no legal advice.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collections, datetime, json, re
import approved, drift, fllc, increments, live, plainly
from core import ends
from core.whole import alone, page, put
from history import moment, shown, statements
from rulebook import beside, laws
from rulebook.reading import Ask, below

LEVELS = ('look again', 'not looked at', 'not in the spec', 'does not apply', 'in the spec', 'proved or tested', 'live')
App = collections.namedtuple('App', 'name specs')              # specs: {context: (path, {name: what it says})}, with what it leans on


def law_of(folder, name):
    have = laws.laws(folder)
    if name not in have:
        raise Ask(f'there is no law {name} in {folder}' + (f'; there is {", ".join(have)}' if have else f': it is a file {name}{laws.END}'))
    return laws.load(have[name])


def whole(got):
    """{(context, name): what it says, and under it the limits, meanings and functions that it leans on}, of what `statements` read. A rule
    whose limit becomes another number says something else, though not one letter of it changed"""
    leans, out = {}, {}
    for (context, kind, name), text in got.items():
        mine = leans.setdefault(context, {})
        if kind == 'limit':
            mine[rf'\b{re.escape(name)}\b'] = text
        if kind == 'word':
            lines = text.split('\n')[1:]
            pad = min((len(l) - len(l.lstrip()) for l in lines), default=0)
            for l in re.split(rf'\n {{{pad}}}(?! )', '\n' + '\n'.join(lines))[1:]:
                if m := re.match(r'\w+ is (.+?) means ', l):
                    mine[rf'\bis (?:not )?{re.escape(m[1])}\b'] = l
                elif m := re.match(r'(\w+)\(.*?\) gives ', l):
                    mine[rf'\b{m[1]}\('] = l
    for (context, kind, name), text in got.items():
        more, todo = [], [text]
        while todo and kind not in ('limit', 'word'):
            at = re.sub(r'"[^"]*"', '', todo.pop())
            new = [t for p, t in leans[context].items() if re.search(p, at) and t not in more]
            more += new
            todo += new
        out.setdefault((context, name), '\n'.join([text, *('with ' + ' '.join(m.split()) for m in sorted(more))]))
    return out


def apps_of(folder, only=None):
    """{app: its specs}. only: read no other app; the others are there without their specs"""
    out = {}
    for f in below(folder):
        app = drift.app_of(f, folder)
        if only and app != only:
            out.setdefault(app, App(app, {}))
            continue
        text = fllc.read_spec(f)
        context = re.search(r'(?m)^context +(\S+)', text)[1]
        try:
            said = {name: t for (_, name), t in whole(statements(text)).items()}
        except ValueError as e:
            raise Ask(f'{f}: {e}')
        out.setdefault(app, App(app, {})).specs[context] = f, said
    return out


def app_of(folder, name):
    got = apps_of(folder, name)
    if name not in got:
        raise Ask(f'there is no app {name} in {folder}; there is {", ".join(got)}')
    return got[name]


def links(app, law):
    """[(article, context, relation)] that this app says of a law"""
    return [(r['to'].partition(' ')[2], context, r) for context, (f, _) in app.specs.items() for r in beside.of(f)['relations']
            if r['kind'] in beside.TO_A_LAW and r['to'].partition(' ')[0] == law]


def state(article, said, r):
    """of one relation: 'waits', 'counts', or why it has to be looked at again. said: what the rule says now, or None"""
    ok = r.get('approved')
    if not ok:
        return 'waits'
    if not isinstance(ok, dict) or not {'by', 'on', 'article'} <= ok.keys():
        return 'its approval is not as `law.py approve` writes it'
    if ok['article'] != laws.mark(article['text']):
        return 'the article has another text since'
    if r['kind'] == 'carries out' and (said is None or ok.get('rule') != laws.mark(said)):
        return f'{r["from"]} ' + ('is gone' if said is None else 'says something else since')
    return 'counts'


class Proofs:
    """how far a rule is: the checker and the examples of its spec are asked once, and only when a level depends on it"""
    def __init__(self, folder, when):
        self.folder, self.when, self.read, self.then, self.now = folder, when, {}, {}, {}

    def shows(self, path, name):
        """is it proved, or does an approved example show it?"""
        if path not in self.read:
            self.read[path] = self.look(path)
        return name in self.read[path]

    def look(self, path):
        try:
            _, s = fllc.prove(path)
        except fllc.Unread:
            return set()
        if any(level == 'error' for level, _, _ in s.findings):
            return set()                                       # nothing is proved of a spec that is wrong
        unsure = ' '.join(m for _, _, m in s.findings if plainly.undecided(m))
        out = {x['id'] for x in s.invariants + s.promises if not re.search(rf'\b{re.escape(x["id"])}\b', unsure)}
        src = path[:-4] + '.examples.json'
        if os.path.exists(src):
            bad = {i for i, _ in approved.check(path)[1]}
            for e in approved.there(src):
                if e['status'] == 'approved' and e['id'] not in bad:
                    out |= {r['id'] for r in s.rules if r['cmd'] == e['situation']['cmd'] and
                            (r['reason'] in e['expect']['reasons'] if r['kind'] == 'reject' else not e['expect']['reasons'] and not r['body'].startswith('when '))}
        return out

    def live(self, app, path, context, name):
        """did the spec that was live at that moment say the same?"""
        if app not in self.then:
            try:
                x = live.live(self.folder, app, self.when)
            except Ask:
                x = None
            self.then[app] = whole(live.then(self.folder, x)) if x and not live.wrong(self.folder, x) else {}
        if path not in self.now:
            self.now[path] = whole(statements(increments.read(path)))
        was = self.then[app].get((context, name))
        return was is not None and laws.mark(was) == laws.mark(self.now[path][context, name])


def level(app, nr, article, of_it, proofs):
    """(the level of one article for one app, [what there is to say with it], how many proposals wait)"""
    told, now = [], []
    for context, r in of_it:
        said = app.specs[context][1].get(r['from'])
        now.append((context, r, said, state(article, said, r)))
    waits = sum(s == 'waits' for *_, s in now)
    again = [s for *_, s in now if s not in ('waits', 'counts')]
    count = [(c, r, said) for c, r, said, s in now if s == 'counts']
    still = [r.get('why') or 'something' for _, r, _, _ in now if r['kind'] == 'leaves open']
    if again:
        return 'look again', again, waits
    kinds = {r['kind'] for _, r, _ in count}
    if {'need not carry out', 'carries out'} <= kinds:
        return 'look again', ['approved are both that it does not apply and that a rule carries it out'], waits
    if 'need not carry out' in kinds:
        return 'does not apply', [r.get('why') or '' for _, r, _ in count if r['kind'] == 'need not carry out'], waits
    rules = [(c, r, said) for c, r, said in count if r['kind'] == 'carries out']
    if not rules:
        seen = any(r['kind'] == 'leaves open' for _, r, _ in count)
        return 'not in the spec' if seen else 'not looked at', [f'open: {s}' for s in still], waits
    weak = [r['from'] for c, r, _ in rules if not proofs.shows(app.specs[c][0], r['from'])]
    off = [r['from'] for c, r, _ in rules if not proofs.live(app.name, app.specs[c][0], c, r['from'])]
    at = 'in the spec' if weak else 'proved or tested' if off else 'live'
    told = [', '.join(r['from'] for _, r, _ in rules)]
    if weak and len(weak) < len(rules):
        told.append(f'nothing proves or tests {", ".join(weak)}')
    return at, told + [f'open: {s}' for s in still], waits


def report(folder, name, only=None, when=None):
    """[(app, {article: (level, [what goes with it], how many wait)})]"""
    law, have, out = law_of(folder, name), apps_of(folder, only), []
    if only and only not in have or any(a not in have for a in law['for'] or ()):
        raise Ask(f'there is no app {only if only and only not in have else next(a for a in law["for"] if a not in have)} in {folder}')
    proofs = Proofs(folder, when if when is not None else int(datetime.datetime.now(datetime.timezone.utc).timestamp()))
    for app in have.values():
        mine = links(app, name)
        if only and app.name != only or not only and (app.name not in law['for'] if law['for'] is not None else not mine):
            continue
        if odd := next((nr for nr, _, _ in mine if nr not in law['articles']), None):
            raise Ask(f'{app.name} speaks of {name} {odd}, and the law has no such article')
        out.append((app, {nr: level(app, nr, a, [(c, r) for n, c, r in mine if n == nr], proofs) for nr, a in law['articles'].items()}))
    return law, out


def summary(name, law, app, got):
    """the lines on one app"""
    n = collections.Counter((at, any(t.startswith('open: ') for t in told)) for at, told, _ in got.values())
    wait = sum(1 for _, _, w in got.values() if w)
    out = [f'{name}, {law["title"]}, version {law["version"]}, for {app.name}: {len(got)} articles']
    for at in reversed(LEVELS):
        if k := n[at, False] + n[at, True]:
            out.append(f'  {k:4} {at}' + (f' ({n[at, True]} of them partly)' if n[at, True] and at not in LEVELS[:4] else ''))
    if wait:
        out.append(f'  {wait} of them have a proposal that waits for a person')
    out.append('')
    for nr, (at, told, w) in got.items():
        part = ', partly' if at not in LEVELS[:4] and any(t.startswith('open: ') for t in told) else ''
        out.append(plainly.fold(f'{at}{part}' + (f' ({w} proposed, wait for a person)' if w else '') + ''.join(f'; {t}' for t in told if t), f'  {nr}  ', ' ' * (len(nr) + 4)))
    return out


def one(folder, name, app, nr, when):
    """all there is to say of one article"""
    law, got = report(folder, name, app, when)
    if nr not in law['articles']:
        raise Ask(f'{name} has no article {nr}')
    app, levels = got[0]
    a, (at, told, _) = law['articles'][nr], levels[nr]
    out = [f'{name} {nr}' + (f' {a["title"]}' if a.get('title') else ''), *('  ' + l for l in a['text'].split('\n')), '', f'For {app.name}: {at}' + ''.join(f'; {t}' for t in told if t)]
    for _, context, r in [x for x in links(app, name) if x[0] == nr]:
        said = app.specs[context][1].get(r['from'])
        s, ok = state(a, said, r), r.get('approved') or {}
        out += ['', f'{context}.{r["from"]} {r["kind"]}' if r['kind'] == 'carries out' else r['kind'], *(['  ' + l for l in (said or 'is gone').split('\n')] if r['kind'] == 'carries out' else [])]
        out += [f'  why: {r["why"]}'] * bool(r.get('why')) + [f'  proposed by {r["proposed"]}'] * bool(r.get('proposed'))
        out.append({'waits': '  waits for a person', 'counts': f'  approved by {ok.get("by")} on {ok.get("on")}'}.get(s, f'  look again: {s}'))
    return out


def ask(folder, name, app, only=()):
    """the question for an AI. only: the contexts that it gets to see; what it then does not find, may stand in another"""
    law, got = report(folder, name, app)
    app, levels = got[0]
    if odd := [c for c in only if c not in app.specs]:
        raise Ask(f'{app.name} has no spec {odd[0]}; it has {", ".join(app.specs)}')
    todo = [nr for nr, (at, _, waits) in levels.items() if at in LEVELS[:2] and not waits]
    if not todo:
        raise Ask(f'every article of {name} was looked at, or waits for a person')
    out = [f'# Which rules of {app.name} carry out {law["title"]}?', '',
           'Below are articles of a law and every rule of an app. Say of each article which rules carry it out, so that somebody who knows both can check it. Read all of it, from the first to the last line.', '',
           '- Name a rule only when it says what the article asks, or a part of it. A rule about the same subject that asks something else does not carry it out.',
           '- What the article asks and no rule says, goes on a line of its own (`open`). Look for that: an article that is only half carried out is what this is for.',
           '- Does the article not apply to this app, say so and why (`no`). Not being sure is no reason: then write `open`.', '',
           'Answer with nothing but lines such as these, one or more for each article:', '', '```', '3.1.2 <- RULE_1, RULE_2: why these say what it asks', '3.1.2 open: what it asks and no rule says',
           '3.1.3 no: why it does not apply', '```', '', '## The articles']
    for nr in todo:
        a = law['articles'][nr]
        out += ['', f'### {nr}' + (f' {a["title"]}' if a.get('title') else ''), '', a['text']]
    left = [c for c in app.specs if only and c not in only]
    out += ['', '## The rules'] + [f'Not shown are the specs {", ".join(left)}. Where you would write `open`, name the one that may say it.'] * bool(left)
    for context, (_, said) in app.specs.items():
        if context in left:
            continue
        out += ['', f'### {context}', ''] + [f'- {n}: {" ".join(t.split())}' for n, t in said.items()]
    return '\n'.join(out) + '\n'


def answered(text, law, app):
    """[(article, kind, context, rule or context, why)]; one line that cannot be read, and nothing of it is taken"""
    out, where = [], {}
    for context, (_, said) in app.specs.items():
        for n in said:
            where.setdefault(n, []).append(context)
    main = min(app.specs, key=lambda c: (app.specs[c][0].count(os.sep), c))
    for n, l in enumerate(text.split('\n'), 1):
        l = l.strip()
        if not l or l.startswith('```'):
            continue
        nr = next((a for a in sorted(law['articles'], key=len, reverse=True) if l.startswith(a + ' ')), None)
        m = nr and re.fullmatch(r'(?:<-\s*(?P<rules>[^:]+)|(?P<no>no)|(?P<open>open))\s*:\s*(?P<why>.+)', l[len(nr):].strip())
        if not m:
            raise Ask(f'line {n} of the answer is none that is asked for' + ('' if nr else ' (it does not begin with an article of the law)') + f': {l[:100]}')
        if not m['rules']:
            out.append((nr, 'need not carry out' if m['no'] else 'leaves open', main, main, m['why']))
            continue
        for r in re.split(r'\s*,\s*', m['rules'].strip()):
            own = [c for c in where.get(r, ())] or [c for c in app.specs if r.startswith(c + '.') and r[len(c) + 1:] in app.specs[c][1]]
            if len(own) != 1:
                raise Ask(f'line {n} of the answer: ' + (f'{app.name} has no rule {r}' if not own else f'{r} is in {" and in ".join(own)}: write Context.{r}'))
            out.append((nr, 'carries out', own[0], r.removeprefix(own[0] + '.'), m['why']))
    if not out:
        raise Ask('the answer is empty')
    return out


def change(app, edit):
    """writes the files beside the specs of this app again: edit(context, its relations) gives the new ones"""
    with alone(*(f for f, _ in app.specs.values())):
        files = {}
        for context, (f, _) in app.specs.items():
            path = beside.path_of(f)
            beside.of(f)                                       # a damaged file is mended first
            got = {}
            if os.path.exists(path):
                with open(path, encoding='utf-8') as h:
                    got = json.load(h)
            old = got.get('relations', [])
            new = edit(context, [dict(r) for r in old])
            if new != old:
                files[path] = json.dumps({**got, 'relations': new}, ensure_ascii=False, indent=1) + '\n'
        if files:
            put(files)
    return sorted(files)


def propose(folder, name, app, text, ai):
    law, app = law_of(folder, name), app_of(folder, app)
    got = answered(text, law, app)
    new = 0

    def edit(context, rs):
        nonlocal new
        have = {(r['from'], r['kind'], r['to']) for r in rs if r['kind'] != 'leaves open'} | {(r['from'], r['kind'], r['to'], r.get('why')) for r in rs}
        for nr, kind, c, rule, why in got:
            key = (rule, kind, f'{name} {nr}') + ((why,) if kind == 'leaves open' else ())
            if c == context and key not in have:
                have.add(key)
                new += 1
                rs.append({'from': rule, 'kind': kind, 'to': f'{name} {nr}', 'why': why, 'proposed': ai})
        return rs
    change(app, edit)
    return f'{new} proposals written down, and none of them counts before a person approves it: fll law show {folder} {name} {app.name}'


def decide(folder, name, app, which, by, yes):
    """approves or takes away. which: articles, or article=rule"""
    law, app = law_of(folder, name), app_of(folder, app)
    wanted = {tuple(w.partition('=')[::2]): 0 for w in which}
    for nr, rule in wanted:
        if nr not in law['articles']:
            raise Ask(f'{name} has no article {nr}')
    on = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')

    def edit(context, rs):
        out = []
        for r in rs:
            law_, _, nr = r['to'].partition(' ')
            hit = [w for w in wanted if law_ == name and r['kind'] in beside.TO_A_LAW and w[0] == nr and w[1] in ('', r['from'], f'{context}.{r["from"]}')]
            said = app.specs[context][1].get(r['from'])
            if not hit or yes and state(law['articles'][nr], said, r) == 'counts':
                for w in hit:
                    wanted[w] += 1
                out.append(r)
                continue
            if yes and r.get('proposed') == by:
                raise Ask(f'{by} proposed this, so somebody else has to approve it')
            if yes and r['kind'] == 'carries out' and said is None:
                raise Ask(f'{r["from"]} is not in {context} any more: reject it, and ask again')
            for w in hit:
                wanted[w] += 1
            if yes:
                out.append({**r, 'approved': {'by': by, 'on': on, 'article': laws.mark(law['articles'][nr]['text']), **({'rule': laws.mark(said)} if r['kind'] == 'carries out' else {})}})
        if missing := [w for w, n in wanted.items() if not n] if context == list(app.specs)[-1] else ():
            raise Ask(f'nothing was proposed for {"=".join(x for x in missing[0] if x)}, so nothing was written')
        return out
    change(app, edit)
    return f'{sum(wanted.values())} links ' + (f'approved by {by}' if yes else 'taken away')


def main():
    args, opts = sys.argv[1:], {}
    while k := next((a for a in args if a in ('-o', '--ai', '--by', '--at')), None):
        i = args.index(k)
        if i + 1 == len(args) or k in opts:
            ends.usage(__doc__)
        opts[k] = args[i + 1]
        del args[i:i + 2]
    mode, *rest = args or ['']
    fits = {'show': (2, 4, {'--at'}), 'ask': (3, 99, {'-o'}), 'propose': (4, 4, {'--ai'}), 'approve': (4, 999, {'--by'}), 'reject': (4, 999, {'--by'})}.get(mode)
    if not fits or not fits[0] <= len(rest) <= fits[1] or set(opts) - fits[2] or any(a.startswith('-') for a in rest) or fits[2] & {'--ai', '--by'} and not opts:
        ends.usage(__doc__)
    try:
        if not os.path.isdir(rest[0]):
            ends.cannot(f'{rest[0]}: there is no such folder')
        when = moment(opts['--at']) if '--at' in opts else None
        if mode == 'show' and len(rest) == 4:
            print('\n'.join(one(*rest, when)))
        elif mode == 'show':
            law, got = report(*rest, *[None] * (3 - len(rest)), when)
            if when is not None:
                print(f'The specs as they are now, against what was live at {shown(when)}.\n')
            print('\n\n'.join('\n'.join(summary(rest[1], law, app, levels)) for app, levels in got) or f'no app says anything of {rest[1]} yet')
        elif mode == 'ask':
            text = ask(*rest[:3], rest[3:])
            page(opts['-o'], text) if '-o' in opts else print(text, end='')
        elif mode == 'propose':
            with open(rest[3], encoding='utf-8') as f:
                print(propose(*rest[:3], f.read(), opts['--ai']))
        else:
            print(decide(*rest[:3], rest[3:], opts['--by'], mode == 'approve'))
    except (Ask, OSError, UnicodeDecodeError, fllc.SpecError, increments.IncError) as e:
        ends.stop(e)


if __name__ == '__main__':
    main()
