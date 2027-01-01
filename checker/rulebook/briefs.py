"""What a builder reads: the specs that a story in words is about (`pick`, `build`), or the spec of a story in FLL (`brief`)."""
import os, re, subprocess
import fllc, increments
from . import beside
from .reading import Ask, Reader, below, raw, specs

CONTRACT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'loop', 'CONTRACT.md')
POINTER = '- What the language means: `language-v0.4.md`, sections 2 to 4.'          # the builder gets no other file, so it is said here:
READING = """## How to read the specs

- `requires A if B else r`: refused with `r` when B holds and A does not. `refuses A as r`: refused with `r` when A holds.
- `undone by c(x, n = x.n)`: right after this command, c puts everything back as it was (but for what stands behind `leaving`), when it
  gets this: `x.n` is the value from before this command. It needs no code of its own: both commands already do it when they keep their rules.
- A line such as `one, two` above some rules: these rules are of both commands.
- `[ABC1]` is the id of a rule and `# …` a remark. `p is a Member means …` says who a Member is."""


def paths_of(app):
    """{name: path} of the specs of one app, or of a folder with many; specs/shop is specs/shop.fll and all below specs/shop"""
    app = os.path.normpath(app)
    if os.path.isfile(app):
        paths, base = [app], os.path.dirname(app)
    else:
        side = os.path.isfile(app + '.fll')
        paths, base = below(app) + [app + '.fll'] * side, os.path.dirname(app) if side else app
    if not paths:
        raise Ask(f'there is no spec in {app}')
    return {os.path.relpath(f, base or '.').replace(os.sep, '/'): f for f in sorted(paths)}


def app_specs(app, only=None):
    """{name: (Spec, text with the words it takes written out)} of these specs. only: no more than these names"""
    out = {}
    for name, f in paths_of(app).items():
        if only is not None and name not in only:
            continue
        text = fllc.read_spec(f)
        try:
            out[name] = fllc.whole(text, f), text
        except fllc.SpecError as e:
            raise Ask(f'{f} has an error: {e}')
    return out


def told(path):
    with open(path, encoding='utf-8') as h:
        text = strip(h.read())
    if not text.strip():
        raise Ask(f'{path} is empty')
    return text


TOO_LONG = 200_000                                             # characters, about 50,000 tokens: then `pick` shows a part of the index


def shown(name, s, text):
    """what `pick` shows of one spec file: its things and its commands, no rules"""
    out = [f'### {name}: {s.context}', '', 'Things:']
    for T, d in s.terms.items():
        said = ' '.join(d['def'].split())
        out.append(f'- {T}: ' + (said if len(said) <= 240 else said[:240] + ' …') + (f' Fields: {", ".join(d["fields"])}.' if d['fields'] else ''))
    out += ['', 'Commands:']
    for it in (increments.Doc(text).section('commands') or [0, 0, []])[2]:
        head = increments.strip_comment(it['lines'][0]).strip()
        if '(' in head:
            out.append('- ' + head)
    return '\n'.join(out)


def pick(app, story, db=None):
    """the brief for who names the spec files that a story changes: the story, and of each file its things and commands, no rules.
    db: the index of many specs; of those only the files that fit the story best are shown, when all of them are too long to read"""
    said, more = told(story), ''
    if db is None:
        files = [shown(name, s, text) for name, (s, text) in app_specs(app).items()]
    else:
        from .shortlist import short
        files, more = short(db, said, TOO_LONG)
    out = ['# Which spec files does this story change?', '',
           'You decide what a developer has to read for a story. Below are the story and an index of the app: per spec file its things and its '
           'commands, without the rules. Read both from the first to the last line.', '',
           'The files that the story changes are those with a command that the story adds or changes, or with a thing that gets a new field. '
           'The developer will read these files whole and no other, so name every file that is needed and none that is not. '
           'Answer with the names of the files, one per line, and nothing else.' + more, '', '## The story', '', said, '', '## The index']
    for f in files:
        out += ['', f]
    return '\n'.join(out) + '\n'


def chosen(app, have, names):
    """the files that were named; a name that is no file is never passed over, because the builder would miss it"""
    said = []
    for n in names:
        said += [x.strip().lstrip('-* ').strip('` ') for x in told(n).split('\n') if x.strip()] if n.endswith('.txt') else [n]
    if not said and len(have) == 1:
        said = list(have)
    if not said:
        raise Ask(f'name the spec files that the story changes, or let an AI name them with `rules.py pick {app} STORY`')
    for n in said:
        if n not in have:
            raise Ask(f'{app} has no spec file {n}; it has: ' + ', '.join([*have][:20]) + (f' and {len(have) - 20} more' if len(have) > 20 else ''))
    return [n for n in have if n in said]


def build_brief(app, story, names=(), contract=CONTRACT):
    """the brief for the one developer: the story, the contract, and the picked spec files whole, as they are before the story"""
    paths = paths_of(app)
    files = chosen(app, paths, names)
    have = app_specs(app, files)
    for n in files:
        bad = [m for lv, _, m in have[n][0].findings if lv == 'error']
        if bad:
            raise Ask(f'{n} has an error: {bad[0]}')
    out = ['# Build this story', '',
           'You are the developer. Read all of this, from the first to the last line. The specs are those that the story is about, whole, as they are '
           'now, before the story.', '',
           'Write the code of every command that the story adds or changes, each in full (a changed command replaces its old file, so all its other '
           'rules must be in it too), and of no other command. A command also changes when it makes a thing that got a new field. '
           'Where the story and the specs are silent, ask instead of guessing.', '',
           'Before the code of each command put a line `//// file: the_spec_file.fll command: its_name`: the spec file that the command belongs to. '
           'Every spec file has its own state, and two files may have a command of the same name. Read your code over once against the rules.', '',
           '## The story', '', told(story), '']
    duty = list(dict.fromkeys(l for n in files for l in beside.duties_told(beside.sorted_out(paths[n], have[n][0].inherited + have[n][0].obligations))))
    if duty:
        out += ['## What binds every app', '', *duty, '']
    out += ['## The contract', '', told(contract).replace(POINTER, '').rstrip(), '', READING, '']
    for n in files:
        out += [f'## The spec {n}', '', '```fll', strip(have[n][1]), '```', '']
    out += related(app, {have[n][0].context for n in files})
    return '\n'.join(out)


def related(root, contexts, ids=None):
    """the lines on rules of other specs that belong to rules of these. ids: only those of these rules"""
    from .relations import around
    got = around(root, contexts, ids)
    return ['## Related rules in other specs', '', 'You change nothing there. Does the story make one of these untrue, then say so.', '', *got, ''] if got else []


def commit(root):
    got = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.'], cwd=root, capture_output=True, text=True)
    dirty = subprocess.run(['git', 'status', '--porcelain', '--', '.'], cwd=root, capture_output=True, text=True)
    return got.stdout.strip() + (' with changes that are not committed' if dirty.stdout.strip() else '') if got.returncode == 0 and got.stdout.strip() else None


def touched(spec, incs):
    """the commands that a story changes, or that speak of a word, meaning or limit it changes"""
    ids, r, out = increments.touched_ids(incs), Reader(spec), set()
    changed = {fllc.one_word(i) for i in ids} | ids
    for c, d in spec.commands.items():
        rules, undone = ([x for x in some if x['cmd'] == c] for some in (spec.rules, spec.undone))
        if c in ids or any(x['id'] in ids for x in rules + undone):
            out.add(c)
            continue
        text = ' '.join([a + ' ' + str(t or '') for a, t in d['args']] + d['roles'] + [str(x.get(k) or '') for x in rules for k in ('cond', 'body', 'T', 'arg')]
                        + [u['text'] for u in undone])
        names, seen = r.through(text), set()
        while names - seen:                                          # what a meaning or a function speaks of counts too
            now = names - seen
            seen |= now
            for k, n in now:
                if k == 'meaning':
                    names = names.union(*[r.through(b, [('word', T)]) for ph, b, T in r.meanings if ph == n])
                elif k == 'function':
                    names |= r.through(spec.funcs[n]['body'])
        if any(n in changed for _, n in names):
            out.add(c)
    out |= {u['cmd'] for u in spec.undone if u['by'] in out}             # its undo is another one now
    return [c for c in spec.commands if c in out], ids


def strip(text):
    return re.sub(r'\n{3,}', '\n\n', text).strip('\n')


def face(s, text):
    """what another context sees of this one: its words, its commands with their rules, its events; not how it works inside"""
    doc = increments.Doc(text)
    public = [n for n, d in s.terms.items() if d.get('from') is None] if not doc.section('publishes') else \
        [fllc.one_word(n) for n in s.publishes]
    out = ['glossary']
    for it in (doc.section('glossary') or [0, 0, []])[2]:
        if it['key'] and fllc.one_word(it['key']) in public:
            out.append(raw(it))
    out += ['', 'commands']
    for c, d in s.commands.items():
        args = ', '.join(' '.join(x for x in (a, t, fllc.shape_words(d['shapes'].get(a, {}))) if x) for a, t in d['args'])
        out.append(f'{c}({args})' + (f' by {", ".join(d["roles"])}' if d['roles'] else ''))
        why = list(dict.fromkeys(r['reason'] for r in s.rules if r['cmd'] == c and r['kind'] == 'reject'))
        if why:
            out.append('  can be refused as ' + ', '.join(why))
    ev = list(dict.fromkeys(e for r in s.rules for e in re.findall(r'\bemits ([\w.]+\([^;]*\))', r.get('text') or '')))
    if ev:
        out += ['', 'events', *ev]
    return '\n'.join(out)


def brief(root, context, stories=(), others=()):
    """(the brief as Markdown, [contexts whose text names this app and are not in it])"""
    read = {s.context: (app, f, s, text) for app, f, s, text in specs(root)}
    for c in (context, *others):
        if c not in read:
            near = [n for n in read if n.lower().split('.')[-1] == c.lower().split('.')[-1] or c.lower() in n.lower()]
            raise Ask(f'there is no context {c}' + (f'; did you mean {", ".join(near[:5])}?' if near else ''))
    app, f, s, text = read[context]
    incs = [increments.load(p, text) for p in stories]
    before = s
    if incs:
        try:
            text = increments.apply_all(text, increments.order(incs))
        except increments.IncError as e:
            raise Ask(f'the story does not fit the spec: {e}')
        s = fllc.Spec(text, f)
    bad = [m for lv, _, m in s.findings if lv == 'error']
    if bad:
        raise Ask(f'{f}{" after the story" if incs else ""} has an error: {bad[0]}')
    cmds, ids = list(s.commands), None
    if incs:                                                         # what goes away is only in the spec as it was
        now, ids = touched(s, incs)
        was = touched(before, incs)[0]
        cmds, gone = [c for c in s.commands if c in now or c in was], [c for c in before.commands if c not in s.commands]
        always = [x['id'] for x in s.invariants + s.promises if x['id'] in ids]
    whole = strip(fllc.link(text, f))
    rev = commit(root)
    out = [f'# Brief for {context}', '',
           'Made by `checker/rules.py brief`' + (f' from commit {rev}' if rev else '') + f'; spec {increments.spec_hash(text)}' +
           (', after the story' if incs else '') + '. All of this binds. Where the code and the spec differ, the spec is right; '
           'where the spec is silent, ask instead of guessing.', '']
    if incs:
        out += ['## The story', '']
        for i, p in zip(incs, stories):
            with open(p, encoding='utf-8') as h:
                out += ['```fll', strip(h.read()), '```', '']
        out += ['Commands it touches: ' + (', '.join(f'`{c}`' for c in cmds) or 'none') + '. '
                + (f'Commands that go away: {", ".join(f"`{c}`" for c in gone)}. ' if gone else '')
                + (f'It changes what always holds ({", ".join(always)}): every command keeps that. ' if always else '')
                + 'What the others do is not asked to change; `checker/story.py` proves it.', '']
    groups = beside.sorted_out(f, s.inherited + s.obligations)
    duty = [o for o, _ in groups['builder']]
    lines = dict(zip([o['id'] for o in duty], beside.duties_told(groups)))
    if any(groups[k] for k in beside.HANDLES):
        out += ['## What binds every app', '']
        for kind, title in (('behaviour', 'In what the app does'), ('build', 'In how it is built and run')):
            rows = [o for o in duty if (o.get('kind') or 'behaviour') == kind]
            if rows:
                out += [f'{title}:', *(lines[o['id']] for o in rows), '']
        if rest := beside.duties_told(groups)[len(duty):]:
            out += [*rest, '']
    out += ['## The spec', '', '```fll', whole, '```', '']
    for c in others:
        a, g, o, t = read[c]
        out += [f'## What {c} shows to others', '', f'It belongs to {a}: call its commands, never copy or change its data.', '', '```fll', face(o, t), '```', '']
    out += related(root, {context}, ids)
    rules = lambda c: [r['id'] for r in s.rules + s.undone if r['cmd'] == c and '@' not in r['id']]
    own = [a for a in s.axioms if not a.get('inherited')]
    out += ['## Ids to satisfy', '', 'Say of each one where the code does it, or that it is open.', '',
            *(f'- `{c}`: ' + (', '.join(rules(c)) or 'only `new` and `known`') for c in cmds)]
    for title, xs in (('always true, whatever the command', s.invariants), ('in time', s.promises), ('text only, no test shows them by itself', own),
                      ('obligations', duty)):
        if xs:
            out.append(f'- {title}: ' + ', '.join(x['id'] for x in xs))
    if ids:
        out += ['', 'Changed by the story: ' + ', '.join(sorted(ids)) + '.']
    names = {app, app.split('-')[-1]}
    hint = [c for c, (a, _, o, t) in read.items() if a != app and c not in others and c not in s.uses and (
        any(re.search(rf'\b{re.escape(n)}\b', t, re.I) for n in names) and re.search(rf'\b{re.escape(a)}\b', text, re.I))]
    return '\n'.join(out) + '\n', hint
