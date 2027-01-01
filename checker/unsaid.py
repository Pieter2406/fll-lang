#!/usr/bin/env python3
"""What has the story no place for? gaps.py plays what a story says, so it cannot show what the story does not speak of. This asks it,
before anything is built, of the person who knows what is wanted (or what the product does):

  python3 checker/unsaid.py spec.fll [earlier.fli …] story.fli     the spec, and an increment on it (after earlier ones)
  python3 checker/unsaid.py --from old.fll new.fll                 the spec before and after
  … story.fli --others DIR     a story over several spec files: DIR holds the other files as their part of the story leaves them
  --json gives the same as data, for every command by itself

For every command that the story adds, or whose own lines it changes (its inputs and their kinds, also a kind that comes from a field;
who may do it; what its rules say, not their ids, ranks or spacing):
- is anything sent with it that the story does not take, and does it change or keep anything that the story has no place for?
- its rules read a few things: fields of the things that are stored, words whose value the story leaves open, settings, the time,
  who does it. These are named. Does the product look at anything else? A thing can be of a kind, or in a state, that the story has
  no word for, and then no case shows it and no other question asks for it.
- it changes a thing that another command made (it sets a field of one that is there): what the maker refused on then can have
  changed since. Named are the maker's refusals that read something of another kind of stored thing that can change, or the
  time, and that this command does not have under that name on any of it: does the product refuse here too?
- for every input whose kind leaves out something that can still be sent (a day that is no date, a count below 0 or not whole, a word
  that is none of the choice): what happens then? No rule can say it, because the input cannot hold such a value. The story then takes
  the input as a text and says what it does with it, or leaves it to whoever builds.
- for every text that it takes as it is typed: does the product change it before any rule reads it? A text with spaces around it,
  or of spaces only, is another text to a rule. The story says it on the input (`title text trimmed cut at 80`), and then the tests
  of the story send such texts.
- is each thing that the story lets it take really sent with it? An input that the product does not have is a rule of the story
  alone: what the product decides in another place (before it sends, in a run of its own) belongs to another command.
- it makes and changes things, and these are named: can that be taken back right after, with which action, and what is then not as it
  was? Not asked when the story says so in a line `undone by …` (the checker proves it). When each such line has a `when`, and the command
  can be done when none of them holds, it is asked for the rest.
A command whose own lines the story leaves as they are gets the question about what its rules read, and only that one, when they
read something else than before: the story gave a word of the glossary another meaning. And it gets the question about what the
maker refused on, for the refusals that the story adds to the maker (or lets read more).
For every word of the glossary that the story adds, or gives another meaning (a rule leans on it, and no command is asked about it):
- `overdue(l Loan) gives yes/no` leaves open when it is yes. What does the product look at for it, and is it enough by itself where
  the story asks it? `fee(l Loan) gives money` leaves open how: what does the product work it out from?
- `free(b Book) means …`: is it the same in the product, or does that look at more?
Not asked: a new word that only says who is on a list (`p in people`), and a word that is taken from another file (ask it there).
For every state that the story gives to a kind of thing that is there (a new choice or yes/no field, one that can be empty, a value more in a choice): which rules go through
the things of that kind and do not look at it? A booking that is called off still keeps the room taken when nobody says otherwise. Named are
the refusals and effects of every command, also of those the story leaves alone, the invariants (not a limit on each thing by itself) and the queries.
A value more in a choice gets a second question: which rules do look at that choice, and on which side does the new value fall?
For the story as a whole: is there an action that none of its commands stands for? And is a command that it takes away gone from
the product?
And the sentences (axioms) that the story adds or rewrites: no case plays a sentence and no test holds a build to it, so what the product
refuses, changes or keeps in an order is better said in a rule.
Are there more than fifteen questions, then five come first: one of a sort in turn, and the sorts by how often an answer told something that the
story did not have (overlooked/first.py). Who has little time answers those. The others are all there too.
This reads the lines of the story and proves nothing. A command that only behaves differently through a word of the glossary or a
setting, and reads the same things, is not asked about (the word is): gaps.py shows that one. A spec that has errors, before or after the story, is refused: a command that
cannot be read would be left out without a word. That is by the quick checks of fllc.py; no proof is run."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, increments, story as st
from fllc import SpecError, z3
from core import ends, proved
from core.plain import left_out, will_not
from core.proofs import solver
from core.texts import low, says, sentence, split_when
from overlooked.first import FEW, FIRST, in_turn
from overlooked.looks import spelled_out
from reader import SIGNS
from spoken import Spoken, plain, short, tell

TAKES = ('The story lets it take {}. Is each of these sent with it in the product? For one that is not: where does the product get it '
         'from, or does it not have it at all?')
TAKES_ONE = ('The story lets it take {}. Is that sent with it in the product? If not: where does the product get it from, or does it not '
             'have it at all?')
SENT = 'Is anything sent with it that the story does not take (a number, a text, a choice)? What does that change?'
KEPT = 'Does it change or keep anything that the story has no place for?'
BACK = ('It {}. Can that be taken back right after? If so: with which action, what is sent with it, for how long can it be done, and what '
        'is then not as it was before?')
ELSE = 'The story says how that is taken back when {}. And else: '
LOOKS = ('In the story its rules read {}. Does the product look at anything else to decide what happens: more of one of these (another '
         'field, a kind of it or a state it can be in that the story has no word for), or another thing?')
LOOKS_AT_NOTHING = ('In the story its rules read nothing but what is sent. Does the product look at anything else to decide what happens: a '
                    'thing that is stored, a state it is in, the time, who does it?')
AGAIN = ('{} That can have changed since, and this command does not refuse on it under those names. For each: when it would be '
         'refused now, does the product refuse here too? If not, what happens?')
AGAIN_ONE = ('{} That can have changed since, and this command does not refuse on it under that name. When it would be refused now, '
             'does the product refuse here too? If not, what happens?')
YES = ('{} gives yes/no. The story leaves open when it is yes. What does the product look at for it?',
       ' The story asks it in {}: is it enough there by itself, or must something else hold too?')
VALUE = ('{} gives {}. The story leaves open how. What does the product work it out from, and what comes out when that is not there?',
         ' The story asks it in {}: does the product use the same there?')
MEANT = '{} means {}. Is it the same in the product? What more does it look at, or when does something else come out?'
STATES = '{}. {} at every {}, whatever its {}: {}. Is it so in the product{}, or is there one that does not count?'
SORTED = '{}. {} at the {}: {}. Does a {} that is {} count there or not? Say it for each: what is not named in a rule falls on one side without a word.'
ACTION = 'Is there an action in this change that none of these commands stands for?'
NO_COMMAND = 'Is there an action in this change? The story has no command for one.'
START = 'Start with these five. On earlier stories such questions most often told something that was missing.'
DECIDED = ('Decided before: the product does not do this, on purpose. Does the story change that? Then it takes the sentence away: `retire` and its id.')
ON_PURPOSE = ('  It does not do that, on purpose? Then the story says so, and nobody takes it for forgotten:\n'
              '  add axiom <id> <rank> Not: <what the product does not do>.')
OUT = {                                                        # kind: (what it is, what it cannot hold and can still be sent)
    'count': ('a count', 'a number below 0, or one that is not whole'),
    'percent': ('a percentage', 'a number below 0, or one that is not whole'),
    'number': ('a whole number', 'a number that is not whole'),
    'money': ('an amount', 'what is no amount (a word, a third decimal)'),
    'date': ('a date', 'what is no date (a word, 31 February)'),
    'moment': ('a moment', 'what is no moment (a word, a day without a time)'),
    'period': ('a period', 'what is no period (a start without an end)'),
}                                                              # a text, yes/no and a thing (CONTRACT.md: unknown_…) leave nothing out
TYPED = ('{} a text that the story takes as it is typed. Does the product change such a text before it judges or stores it: drop the '
         'spaces around it, cut it at a length, anything else? And what happens with one of spaces only?')


def types(ck, cmd):
    """the kind of every input of a command, also where it comes from a field of the thing the command makes or names"""
    return [(n, ft['k'], ft.get('word'), tuple(ft.get('vals', ())), ft.get('T'), bool(ft.get('opt')), bool(ft.get('trimmed')), ft.get('cut'))
            for n, (ft, _) in ck.input_types[cmd].items()]


def tokens(text):
    """what it says, however it is spaced and whichever of two signs it has: `l.fee>=3` and `l.fee  ≥ 3`; a text as it is"""
    return [SIGNS.get(t, t) for t in re.findall(r'"[^"]*"|[<>!]=|\w+|[^\w\s]', text)]


def own(spec, ck, cmd):
    """the lines of a command: what it takes and of which kind, who may do it, and what its rules say, in any order"""
    said = lambda r: tuple(tuple(tokens(str(r.get(k)))) for k in ('kind', 'tmpl', 'arg', 'reason', 'cond', 'unless', 'body'))
    return types(ck, cmd), sorted(spec.commands[cmd]['roles']), sorted(said(r) for r in spec.rules if r['cmd'] == cmd)


def checked(text, path, when):
    """the spec and its checker, after the quick checks (no proofs)"""
    spec, ck = fllc.check_text(text, keep=True, light=True, path=path)
    wrong = [f'[{code}] {said}' for level, code, said in spec.findings if level == 'error']
    if wrong:
        raise SpecError(f'the spec has {len(wrong)} error{"s" if len(wrong) > 1 else ""} {when} the story, put {"those" if len(wrong) > 1 else "that"} '
                        f'right first: {wrong[0]}' + (f'\nTo see it in plain words: fll check {path}' if when == 'before' and path else ''))
    return spec, ck


def does(spec, ck, cmd):
    """what a command makes and changes: `makes a Loan and changes Book (status, due)`; '' when that is nothing"""
    made = [T for T in spec.records if (T, '__exists') in ck.assigned[cmd]]
    sets = {T: [f for f in d['fields'] if (T, f) in ck.changed[cmd]] for T, d in spec.records.items()}
    sets = says([f'{T} ({", ".join(of)})' for T, of in sets.items() if of]) if any(sets.values()) else ''
    return ' and '.join(filter(None, [f'makes {says([a(T) for T in made])}' if made else '', f'changes {sets}' if sets else '']))


def when_of(line):
    """the condition of a line `undone when …, by …`, as it is written"""
    return split_when(line['text'].removeprefix('undone '))[0]


def otherwise(ck, cmd, lines):
    """can this command be done in a situation that none of its lines `undone by …` speaks of? (yes when the solver cannot tell)"""
    if any(not u['when'] for u in lines):
        return False
    k, e = ck.command(cmd, ck.cmd_data[cmd]['inv_pre']), ck.E(cmd)
    whens = [z3.Not(e.cond(u['when'])) for u in lines]
    return not lines or solver(k.start + k.accepted + whens + e.side, 5000).check() != z3.unsat


def kinds(ck, cmd):
    """[(names, what they are, what that leaves out)]: the inputs of a command that cannot hold all that can be sent, alike ones together"""
    out = {}
    for name, k, word, vals, *_ in types(ck, cmd):
        if k == 'enum':
            key = (f'one of {says(list(vals), "or")}', 'a word that is none of these')
        elif word in OUT:
            key = OUT[word]
        else:
            continue
        out.setdefault(key, []).append(name)
    return [(names, *key) for key, names in out.items()]


def whole(field):
    """the field that a part of it belongs to: whether a value is there, the start and the end of a period"""
    return re.sub(r'([?]|[.]start|[.]end)$', '', field)


def read(spec, ck, cmd):
    """what the rules of a command read: {kind of stored thing: its fields (none: only which of them are there)}, the words whose
    value the spec leaves open, the settings, whether the time, whether who does it.
    Read is what a refusal asks, what says who may do it, the `when` of a rule, which things a `for every` goes through, the values
    it sets and what it sends an event with. Not read: that a thing the command makes was not there before (under a new id or under
    the id that is sent), and what is inside what after it hangs a thing elsewhere"""
    d, pre = ck.cmd_data[cmd], ck.w.state('pre')
    there = {fn.name(): T for T, fn in pre['exists'].items()}
    fresh = [z3.Not(pre['exists'][T](new)) for T, _, new, _ in d['made']]         # the new thing was not there before
    made = lambda r: r.get('tmpl') == 'Unique' and (r['T'], '__exists') in ck.assigned[cmd]
    formulas = [c for r, c, _ in d['rejects'] if not made(r)]
    formulas += [c for rid, c in d['eff'] if rid != 'frame' and not any(c.eq(f) for f in fresh)]
    for _, when, _, sent, _ in d['events']:                         # a value is one formula, or two (a period), and can be empty
        formulas += [when] + [z for _, v in sent for z in (*(v.z if isinstance(v.z, tuple) else [v.z]), v.present) if z3.is_expr(z)]
    names = set().union(*[n for n in map(ck.reads, formulas) if not any(x.startswith(('inside_', 'inv!')) for x in n)])
    field = {fn.name(): (T, whole(f)) for (T, f), fn in pre['f'].items()}
    field.update({fn.name(): (T, spec.trees[T]) for T, fn in pre['inside'].items()})
    things = {T: {field[n][1] for n in names if n in field and field[n][0] == T} for T in spec.records}
    named = {fn.name(): n for n, fn in ck.w.opaque.items() if n in spec.funcs}
    return {'things': {T: of for T, of in things.items() if of or any(there.get(n) == T for n in names)},
            'words': {named[n] for n in names if n in named},
            'settings': {n for n in (*spec.settings, *spec.list_settings) if {f'set!{n}', f'in!{n}'} & names},
            'time': 'now' in names, 'who': 'actor' in names}


def looks(spec, got):
    """that in words, in the order of the spec: the kinds and their fields, the words, the settings (first those that are a number,
    then the lists by alphabet), the time, who does it. [] when the rules read nothing but what is sent"""
    out = [f'{T} ({", ".join(f for f in rec["fields"] if f in got["things"][T]) or "none of its fields"})'
           for T, rec in spec.records.items() if T in got['things']]
    words = [n for n in spec.funcs if n in got['words']]
    out += [f'words the story leaves open ({", ".join(words)})'] if words else []
    sets = [n for n in (*spec.settings, *sorted(spec.list_settings)) if n in got['settings']]
    out += [f'settings ({", ".join(sets)})'] if sets else []
    return out + ['the time'] * got['time'] + ['who does it'] * got['who']


def changing(spec, ck, formula, moved=()):
    """what a formula of a command reads that can be otherwise later: (kind of stored thing, field), and ('the time', '').
    Of a kind: a field that is not fixed, where it hangs in its tree, and which of them there are (field ''). Of a kind in `moved`
    a fixed field too: the thing that is read can be another one by then. That a thing is there counts only when the rule can
    refuse while it is there: nothing is taken away, so what is there stays, and one more can come"""
    pre = ck.w.state('pre')
    fixed = lambda T, f: T not in moved and spec.records[T]['fields'][f].get('fixed')
    moves = {fn.name(): (T, whole(f)) for (T, f), fn in pre['f'].items() if not fixed(T, whole(f))}
    moves.update({fn.name(): (T, spec.trees[T]) for T, fn in pre['inside'].items() if not fixed(T, spec.trees[T])})
    there = {fn.name(): (T, '') for T, fn in pre['exists'].items()}
    stays = lambda a: z3.is_false(z3.simplify(z3.substitute(formula, (a, z3.BoolVal(True)))))
    out = set()
    for a in ck.parts(formula):
        name = a.decl().name() if a is not None and a.decl().kind() != z3.Z3_OP_DT_CONSTRUCTOR else None
        if name in moves or name in there and not stays(a):
            out.add(moves.get(name) or there[name])
        elif name == 'now':
            out.add(('the time', ''))
    return out


def since(spec, ck, cmd, fields=False):
    """what can have changed since the things this command changes were made: {(kind, maker): {reason: what its rules read}},
    read as kinds and 'the time', or with `fields` as `changing` gives it.
    It changes a kind when it sets a field of a thing of that kind that was there already (one that is sent, one that such a thing
    points at, every one of a `for every`; not one that it makes itself); the maker is a command that makes that kind. A refusal
    of the maker counts when its rule reads something of another kind that can be otherwise later, or the time (see `changing`;
    a kind that the command lets the thing point at anew counts with its fixed fields), and this command has no refusal of that
    name that reads any of those kinds. Not asked again: what the maker reads of the kind itself (how many there are, a field of
    another one), its line that says who may do it, and that a thing it takes is there"""
    kinds = lambda what: {T for T, _ in what}
    mine, out = {}, {}
    for r, c, _ in ck.cmd_data[cmd]['rejects']:
        mine.setdefault(r['reason'], set()).update(kinds(changing(spec, ck, c)))
    for K in sorted({T for T, _ in ck.changed[cmd]}):
        of = spec.records[K]['fields']
        moved = {of[f].get('T') for T, f in ck.changed[cmd] if T == K}        # the kinds that the fields it sets point at
        for maker in spec.commands:
            if (K, '__exists') not in ck.assigned.get(maker, ()):
                continue
            for r, c, _ in ck.cmd_data[maker]['rejects']:
                what = {x for x in changing(spec, ck, c, moved) if x[0] != K}
                if what and not r.get('tmpl') and r['id'] != f'by@{maker}' and not kinds(what) & mine.get(r['reason'], set()):
                    out.setdefault((K, maker), {}).setdefault(r['reason'], set()).update(what if fields else kinds(what))
    return out


def a(name):
    """the name with `a` or `an` before it, by how it starts to sound: an Order, an Hour, an Upload, an HR; a Unit, a Use, a URL"""
    word = name.lower()
    if name[:2].isupper():                                            # letters that are spelled out
        an = name[0] in 'AEFHILMNORSX'
    else:
        you = re.match('u[^aeiou][aeiou]|eu|one|once', word) and not re.match('un[aeou]', word)
        an = word[0] in 'aeiou' and not you or re.match('hour|heir|hono|hones', word)
    return ('an ' if an else 'a ') + name


def again(spec, ck, got):
    """that as a question: the kinds in the order of the glossary, their makers in the order of the commands, the reasons in the
    order of the maker's rules. Kinds that the same commands make, with the same refusals to ask about, are named together"""
    together = {}
    for K in [T for T in spec.records if any(k == T for k, _ in got)]:
        together.setdefault(tuple((maker, *sorted(got[K, maker])) for maker in spec.commands if (K, maker) in got), []).append(K)
    out = []
    for makers, kinds in together.items():
        said = []
        for maker, *_ in makers:
            reasons = dict.fromkeys(r['reason'] for r, _, _ in ck.cmd_data[maker]['rejects'] if r['reason'] in got[kinds[0], maker])
            what = set().union(*(w for K in kinds for w in got[K, maker].values()))
            said.append(f'{maker}, which makes {"one" if len(kinds) == 1 else "them"}, refuses as {says(list(reasons))} on what it reads of '
                        f'{says([T for T in (*spec.records, "the time") if T in what])}')
        out.append(f'It changes {says([a(K) for K in kinds])}. {"; ".join(said)}.')
    one = len({reason for reasons in got.values() for reason in reasons}) == 1
    return (AGAIN_ONE if one else AGAIN).format(' '.join(out))


def taken(spec, ck, cmd):
    """the inputs of a command that are sent with it: all but the name of the thing it makes (`new Stay id`)"""
    new = any(r['cmd'] == cmd and r.get('tmpl') == 'Unique' for r in spec.rules)
    return [n for n, *_ in types(ck, cmd) if not (new and n == 'id')]


def typed(ck, cmd):
    """the inputs of a command that are a text as it is typed: nothing is said of what is done to it (`trimmed`, `cut at 80`)"""
    return [n for n, k, *_, trimmed, cut in types(ck, cmd) if k == 'text' and not trimmed and cut is None]


def meanings(spec):
    """the words of the glossary that say something: [(key, as it is written, 'gives' | 'means', what, kinds of its brackets)], in the
    order of the spec. A phrase (`l is a worry`) is named with the term it stands under. Not one that is taken from another file"""
    out = []
    for m in spec.says:
        if 'from' in spec.terms[m['term']]:
            continue
        if 'function' in m:
            args = ', '.join(' '.join(p) for p in m['params'])
            out.append((m['function'] + '(', f'{m["function"]}({args})', m['how'], plain(m['body']), args))
        else:
            out.append((' '.join(m['word'].lower().split()), f'{m["term"]}: {m["param"]} is {plain(m["word"])}', 'means', plain(m['body']), m['param']))
    return out


def asked_in(spec, name):
    """where a function is asked: the words whose meaning asks it, then the commands with a rule that does"""
    asks = lambda text: re.search(rf'(?<!\w)(?<!\w\.)(?<!emits ){name} *\(', re.sub(r'"[^"]*"|\s+', lambda m: '""' if m[0][0] == '"' else ' ', text or ''))   # not an event
    return [key[:-1] if key.endswith('(') else f'"{sign.split(": ")[1]}"' for key, sign, how, what, _ in meanings(spec) if how == 'means' and asks(what)] + [
        cmd for cmd in spec.commands if any(r['cmd'] == cmd and asks(r.get('text')) for r in spec.rules)]


ON_LIST = re.compile(r'\w+ in \w+')                            # `p in people`: a setting says who that is


def words(old, new):
    """[(word, sort of question, question)] for every word of the glossary that the story adds or gives another meaning"""
    said = lambda how, what, args: (how, tokens(what), args)
    before, out = {key: said(how, what, args) for key, _, how, what, args in meanings(old)}, []
    for key, sign, how, what, args in meanings(new):
        if before.get(key) == said(how, what, args) or key not in before and ON_LIST.fullmatch(what):
            continue
        if how == 'means':
            out.append((sign, 'meant', MEANT.format(sign, what)))
            continue
        (open_, there), where = YES if what == 'yes/no' else VALUE, asked_in(new, key[:-1])
        out.append((sign, 'yes' if what == 'yes/no' else 'value', open_.format(sign, what) + (there.format(says(where)) if where else '')))
    return out


def new_states(old, new):
    """[(kind, field, what is new, the values more in a choice that was there)]: the states that the story gives to a kind of thing that was there"""
    out = []
    for T in [T for T in new.records if T in old.records]:
        was = old.records[T]['fields']
        for f, ft in new.records[T]['fields'].items():
            had = was.get(f, {})
            more = [v for v in ft.get('vals') or () if v not in (had.get('vals') or ())]
            if ft['k'] == 'enum' and had.get('k') == 'enum' and more:
                out.append((T, f, f'{T}.{f} can now be {says(more, "or")} too', more))
            elif ft['k'] in ('enum', 'bool') and had.get('k') != ft['k']:
                out.append((T, f, f'{T}.{f} is new ({says(ft["vals"] if ft["k"] == "enum" else ["yes", "no"], "or")})', []))
            elif ft.get('opt') and not had.get('opt'):
                out.append((T, f, f'{T}.{f} is new and can be empty' if not had else f'{T}.{f} can now be empty', []))
    return out


def reads_field(spec, text, T, f):
    """does this text look at (or set) field f of a T that it goes through? A field of that name of another kind does not count"""
    vals = [v for v in spec.records[T]['fields'][f].get('vals') or ()]
    kinds = {n.lower(): n for n in spec.records}
    kinds.update({g: ft['T'] for d in spec.records.values() for g, ft in d['fields'].items() if ft['k'] == 'ref'})
    means = {body: {v: K} for v, _, body, K in spec.preds} | {d['body']: dict(d['params']) for d in spec.funcs.values() if d['how'] == 'means'}
    for n, part in enumerate(re.sub(r'"[^"]*"', '""', spelled_out(spec, text)).split(' ; ')):
        own = dict(kinds if not n else means.get(part, {}))
        for K, a, b in re.findall(r'\b([A-Z]\w*) ([a-z]\w*)(?:, ([a-z]\w*))?(?=\s*(?:with\b|:|where\b))', part):
            own.update({x: K for x in (a, b) if x})
        if any(own.get(x, T) == T for x in re.findall(rf'(?<![\w.])(\w+)\.{f}\b', part) + re.findall(rf'\b(\w+) has same (?:\w+ and )*{f}\b', part)):
            return True
        if vals and re.search(rf'\b(?:{"|".join(map(re.escape, vals))}) {T}s?\b', part):
            return True
    return False


def through(spec, ck, T, f, looks):
    """what goes through the things of this kind: refusals and effects of commands, invariants, queries. looks: those that look at this field, or those that do not"""
    pre = ck.w.state('pre')
    there, field = pre['exists'][T].name(), pre['f'][T, f].name()
    fields = {field} | ({pre['f'][T, f + '?'].name()} if (T, f + '?') in pre['f'] else set())
    each = lambda a: a is not None and a.decl().name() == there and (z3.is_var(a.arg(0)) or re.fullmatch(r'of_\d+_x\d+', a.arg(0).decl().name()))
    fits = lambda c: bool(fields & ck.reads(c)) == looks and any(map(each, ck.parts(c)))
    binds, out = lambda text: re.search(rf'\b{T} \w+(?:, \w+)?(?: with\b|:)', text), []
    for cmd in spec.commands:
        why = [f'as {reason}' for reason in dict.fromkeys(r['reason'] for r, c, _ in ck.cmd_data[cmd]['rejects'] if not r.get('tmpl') and fits(c))]
        does = [r['id'] for r in spec.rules if r['cmd'] == cmd and r['kind'] == 'does'                   # read as text: its formula is about two states at once
                and binds(spelled_out(spec, r['body'])) and reads_field(spec, r['body'], T, f) == looks]
        said = ([f'refuses {says(why)}'] if why else []) + ([f'what {says(does)} {"does" if len(does) == 1 else "do"}'] if does else [])
        out += [f'{cmd} ({"; ".join(said)})'] if said else []
    alone = rf'every (?:\w+ )?{T} \w+:'                        # a limit on each thing by itself stands in the way of no other one
    out += [f'{i["id"]} ({short(i["text"])})' for i in spec.invariants if fits(ck.invariant_expr(i, 'pre')[0])
            and binds(spelled_out(spec, re.sub(alone, '', i['text'], count=1)))]
    named = lambda q: reads_field(spec, q, T, f) or not binds(q) and re.search(rf'\b{f}\b', q)            # (a list in plain words has no names in it)
    return out + [f'the list {re.match(r"[a-z_0-9]+", q)[0]}' for q in spec.queries if re.search(rf'\b{T}s?\b', q) and bool(named(q)) == looks]


def states(old, new, ck):
    """[(field, sort of question, question)] for every new state that some rule goes past, or that rules sort by a value they were not written for"""
    out = []
    for T, f, what, more in new_states(old, new):
        if by := through(new, ck, T, f, False):
            out.append((f'{T}.{f}', 'states', STATES.format(what, 'These look' if len(by) > 1 else 'This looks', T, f, '; '.join(by), ', each of them' if len(by) > 1 else '')))
        if more and (by := through(new, ck, T, f, True)):
            out.append((f'{T}.{f}', 'sorted', SORTED.format(what, 'These look' if len(by) > 1 else 'This looks', f, '; '.join(by), T, says(more, 'or'))))
    return out


def touched(b, ck, got):
    """the words of the glossary that what the story changes is about"""
    out = {f.split('.')[0] for f in got['fields'] + [s['field'] for s in got['states']]}
    lines = ' '.join(w['word'] for w in got['words'])
    for name in (c['command'].split('(')[0] for c in got['commands']):
        out |= {ft['T'] for ft, _ in ck.input_types[name].values() if ft['k'] == 'ref'}
        lines += ' ' + ' '.join(r['text'] for r in b.rules if r['cmd'] == name)
    return out | set(re.findall(r'\b[A-Z]\w*', lines)) & set(b.terms)


def decided(a, b, ck, got):
    """[{'id', 'text'}]: what was decided before not to do, on purpose, about a word that the story touches; one that names no word is always there"""
    stays, on = {(x['id'], will_not(x['text'])) for x in b.axioms}, touched(b, ck, got)
    return [{'id': id, 'text': said} for id, said, about in left_out(a) if (id, said) in stays and (not (names := {*about, *re.findall(r'\b[A-Z]\w*', said)} & set(a.terms)) or names & on)]


def unsaid(old, new, path=None):
    """{'commands': [{'command', 'questions': [{'sort', 'about': [input], 'text'}]}], 'words': [{'word', 'sort', 'text'}],
    'states': [{'field', 'sort', 'text'}], 'fields': [what a thing that was there has more], 'story': [question],
    'sentences': [{'id', 'was': 'new' | 'changed', 'text'}], 'gone': [command]}, and what was decided before not to do, when there is
    something: 'on_purpose': [{'id', 'text'}]"""
    (a, ca), (b, cb) = checked(old, path, 'before'), checked(new, path, 'after')
    commands = []
    for cmd, d in b.commands.items():
        got, made = read(b, cb, cmd), since(b, cb, cmd)
        same = cmd in a.commands and own(a, ca, cmd) == own(b, cb, cmd)     # then only other lines can make it read something else
        ask = [] if same else [{'sort': 'sent', 'about': [], 'text': SENT}, {'sort': 'kept', 'about': [], 'text': KEPT}]
        if not same or read(a, ca, cmd) != got:                             # a word of the glossary with another meaning
            ask.append({'sort': 'looks', 'about': [], 'text': LOOKS.format(says(looks(b, got))) if looks(b, got) else LOOKS_AT_NOTHING})
        if same:                                                            # only what a maker of what it changes refuses on now, and did not
            was, now = since(a, ca, cmd, fields=True), since(b, cb, cmd, fields=True)
            made = {k: more for k, v in made.items() if (more := {r: w for r, w in v.items() if now[k][r] - was.get(k, {}).get(r, set())})}
        if made:
            ask.append({'sort': 'again', 'about': [], 'text': again(b, cb, made)})
        for names, what, left in [] if same else kinds(cb, cmd):
            ask.append({'sort': 'out', 'about': names, 'text': f'{says(names)} {"is" if len(names) == 1 else "are each"} {what}. What happens with {left}?'})
        for names in [] if same else [typed(cb, cmd)]:
            if names:
                ask.append({'sort': 'typed', 'about': names, 'text': TYPED.format(f'{says(names)} {"is" if len(names) == 1 else "are each"}')})
        for names in [] if same else [taken(b, cb, cmd)]:
            if names:
                ask.append({'sort': 'takes', 'about': names, 'text': (TAKES if len(names) > 1 else TAKES_ONE).format(says(names))})
        said = [u for u in b.undone if u['cmd'] == cmd]
        if not same and does(b, cb, cmd) and otherwise(cb, cmd, said):
            whens = ', or when '.join(when_of(u) for u in said)
            ask.append({'sort': 'back', 'about': [], 'text': BACK.format(does(b, cb, cmd)).replace('. Can ', '. ' + ELSE.format(whens) + 'can ' if said else '. Can ', 1)})
        if ask:
            commands.append({'command': f'{cmd}({", ".join(n for n, _ in d["args"])})', 'questions': ask})
    before = {x['id']: x['text'] for x in a.axioms}
    sentences = [{'id': x['id'], 'was': 'changed' if x['id'] in before else 'new', 'text': x['text']}
                 for x in b.axioms if before.get(x['id']) != x['text'] and not will_not(x['text'])]
    gone = [cmd for cmd in a.commands if cmd not in b.commands]
    story = [f'The story takes {says(gone)} away. Is that gone from the product too?'] if gone else []
    story += [ACTION] if commands else [NO_COMMAND] if sentences or gone else []
    out = {'commands': commands, 'words': [{'word': w, 'sort': s, 'text': q} for w, s, q in words(a, b)],
            'states': [{'field': f, 'sort': s, 'text': q} for f, s, q in states(a, b, cb)], 'fields': [f'{T}.{f}' for T in b.records for f in b.records[T]['fields'] if T in a.records and f not in a.records[T]['fields']],
            'story': story, 'sentences': sentences, 'gone': gone}
    kept = decided(a, b, cb, out)
    return {**out, 'on_purpose': kept} if kept else out


def main():
    proved.use()
    args = [a for a in sys.argv[1:] if a != '--json']
    try:
        old, new, path, _ = st.versions(args)
        got = unsaid(old, new, path)
    except (OSError, UnicodeDecodeError, increments.IncError, SpecError) as e:
        ends.stop(e)
    except (IndexError, ValueError):
        ends.usage(__doc__)
    if '--json' in sys.argv:
        print(json.dumps(got, indent=1, ensure_ascii=False))
        return
    say = Spoken(*(fllc.check_text(t, keep=True, light=True, path=path)[0] for t in (old, new)))
    if not got['story'] and not got['words'] and not got['states']:
        print('The story adds no action, takes none away, changes no line of one, gives no word a meaning (but who is on a list) and writes no sentence: nothing to ask here.')
        if got['fields']:
            print(f'It does give a thing something new: {say(says(got["fields"]))}. No rule of the story looks at it.')
        return
    show(got, say, args)


def parts(got):
    """[(heading, [(question, actions)])]: one that is asked of more actions stands once, with these behind it. When there are many, the five
    that bring most come first (overlooked/first.py), each with its action behind it, and the others follow in the order of the story"""
    asked, sort = {}, {}                                    # {question: the actions it is asked of}, {question: of which sort it is}
    for c in got['commands']:
        for q in c['questions']:
            asked.setdefault(q['text'], []).append(low(c['command'].split('(')[0]))
            sort[q['text']] = q['sort']
    sort.update({q['text']: q['sort'] for q in got['words'] + got['states']})
    sort.update({q: 'action' if q in (ACTION, NO_COMMAND) else 'gone' for q in got['story']})
    out = [('Asked of more than one action. Say it for each of them.', [(q, of) for q, of in asked.items() if len(of) > 1])]
    out += [(sentence(low(c['command'].split('(')[0])), [(q['text'], []) for q in c['questions'] if len(asked[q['text']]) == 1]) for c in got['commands']]
    out += [('The words of the glossary', [(w['text'], []) for w in got['words']]),
            ('What a thing can be from now on', [(q['text'], []) for q in got['states']]), ('The story', [(q, []) for q in got['story']])]
    if len(sort) <= FEW:
        return out
    first = in_turn(list(sort), sort.get)[:FIRST]
    return [(START, [(q, asked.get(q, [])) for q in first])] + [(head, [(q, of) for q, of in those if q not in first]) for head, those in out]


def show(got, say, args):
    """the questions, numbered"""
    n, those = 0, parts(got)
    print('What has the story no place for? Say of each what the product does.')
    for i, (head, questions) in enumerate(those):
        if i == 1 and those[0][0] == START:
            print(f'\nAnd then the other {sum(len(q) for _, q in those[1:])}.')
        print(f'\n{head}' if questions else '', end='\n' if questions else '')
        for q, of in questions:
            n += 1
            tell(say(q), f'{n:3}. ')
            if of:
                tell(says(of), ' ' * 5)
    if got.get('on_purpose'):
        print(f'\n{DECIDED}')
    for x in got.get('on_purpose', []):
        tell(' '.join(x['text'].split()), f'   {x["id"]}: ')
    if got['sentences']:
        print(f'\nSaid in a sentence only ({len(got["sentences"])}). No case plays a sentence and no test holds a build to it: what the product '
              'refuses, changes\nor keeps in an order is better said in a rule.')
    for x in got['sentences']:
        print(f'   {x["id"]} ({x["was"]}): {short(x["text"])}')
    if '--from' not in args:
        print(f'\nAn answer goes into the story: as a rule, a field or a word, and as a line under `# Answers`. Then see its cases again:\n  fll gaps {" ".join(args)}\n{ON_PURPOSE}')


if __name__ == '__main__':
    main()
