"""The way to mend a mistake: the word that was probably meant, or how a line is written that is no FLL."""
import difflib, re
from core.written import rule


TRUTH = {'true': 'yes', 'false': 'no'}


def meant(word, words, many=8):
    """` Did you mean "seats"?`, or what there is when nothing looks like it and it is a short list; else nothing"""
    words = sorted(set(words))
    low = {w.lower(): w for w in words}
    near = difflib.get_close_matches(word.lower(), low, n=1, cutoff=0.7)
    if near:
        return f'. Did you mean "{low[near[0]]}"?'
    return f' (it has: {", ".join(words)})' if 0 < len(words) <= many else ''


def like(word, words):
    """only `Did you mean …?`: for words that come from everywhere, where a list says nothing"""
    return f'. Write `{TRUTH[word.lower()]}`' if word.lower() in TRUTH else meant(word, words, many=0)


TYPES = {**dict.fromkeys(('integer', 'int', 'long', 'whole'), 'count'), **dict.fromkeys(('float', 'double', 'decimal', 'numeric'), 'number'),
         **dict.fromkeys(('string', 'str', 'varchar', 'char'), 'text'), **dict.fromkeys(('boolean', 'bool', 'flag'), 'yes/no'),
         **dict.fromkeys(('datetime', 'timestamp', 'time'), 'moment'), 'day': 'date', 'interval': 'period'}
SIGNS = (('&', '`and`'), ('|', '`or`'), ('!', '`not (…)`'))
STARTS = {**dict.fromkeys(('require', 'must', 'needs', 'need', 'ensure', 'check', 'assert'), 'requires'),
          **dict.fromkeys(('refuse', 'reject', 'rejects', 'deny', 'forbid', 'forbids'), 'refuses')}
ASKS = {**dict.fromkeys(('any', 'exists', 'a', 'an', 'there', 'one'), 'some'), **dict.fromkeys(('all', 'each', 'for'), 'every')}
COMPARED = (('less than or equal to', '≤'), ('greater than or equal to', '≥'), ('more than or equal to', '≥'), ('at most', '≤'), ('at least', '≥'), ('less than', '<'),
            ('more than', '>'), ('greater than', '>'), ('equal to', '='), ('not equal to', '≠'), ('before', '<'), ('after', '>'))
OTHER_NAMES = {**dict.fromkeys(('terms', 'words', 'entities', 'types', 'model', 'models', 'things', 'data'), 'glossary'),
               **dict.fromkeys(('actions', 'operations', 'functions', 'methods', 'events'), 'commands'),
               **dict.fromkeys(('constants', 'config', 'configuration', 'parameters', 'variables'), 'settings'), **dict.fromkeys(('imports', 'import'), 'uses')}
SECTIONS = ('uses', 'publishes', 'glossary', 'settings', 'commands', 'invariants', 'promises', 'axioms', 'obligations', 'queries', 'templates')


def advice(line, column, message):
    """how such a line is written, or nothing. message: what the grammar says of it, which is about this column (from 1)"""
    at, before = line[column - 1:], line[:column - 1]
    here, last = re.match(r'\w*', at).group(), (re.findall(r'\w+', before) or [''])[-1]
    expected = message.partition('expected ')[2]
    if message.startswith('a tab'):
        return '`fll tidy` does it for you'
    if at[:1] == '\ufeff':
        return 'an invisible mark (a BOM) stands before the first word. `fll tidy` takes it away from a spec; save a story as UTF-8 without BOM'
    if last.lower() in TYPES and '"|"' in expected:
        return f'"{last}" is no type of FLL: write `{TYPES[last.lower()]}`'
    if at[:1] == '=' and before.rstrip()[-1:] == '=':
        return 'two things are the same: write `=` or `is`'
    for sign, word in SIGNS:
        if at[:1] == sign and 'cannot stand here' in message:
            return f'write {word}'
    if '"requires"' in expected:                                             # the first word of a rule
        if here in STARTS:
            return f'write `{STARTS[here]}`'
        if here in ('if', 'when', 'unless', 'on'):
            return 'a rule begins with `requires`, `refuses` or `then`, for example `refuses seats > 8 as too_many`; what holds only sometimes is `then when …, …`'
        if here in ('create', 'emits', 'for') or re.match(r'\w+(\.\w+)* becomes\b', at):
            return 'what a command changes begins with `then`'
    if here in ('add', 'make', 'insert', 'new') and '"create"' in expected:
        return 'write `then create Box id with …`'
    if '"commands"' in expected and not before.strip():
        near = [OTHER_NAMES[here.lower()]] if here.lower() in OTHER_NAMES else difflib.get_close_matches(here.lower(), SECTIONS, n=1, cutoff=0.8)
        return f'write `{near[0]}`' if near else f'a line at the left edge is the name of a section ({", ".join(SECTIONS[:-1])}); anything else stands further in'
    if at[:1] == ':' and before in SECTIONS:
        return f'write `{before}`, without a colon'
    word = re.search(r'\b(?:every|some|no|two|open)\s+([a-z]\w*)\s+$', before)
    if word and 'with a capital' in expected:
        return f'a thing is written with a capital: write `{word.group(1).capitalize()}`'
    return asked(at, here, before, last, expected) or ending(line, at, here, before, last, expected)


def asked(at, here, before, last, expected):
    """the same, for a condition and for the fields of a thing"""
    if re.match(r'[A-Z]\w*( \w+)? \w+(, \w+)*:', at) and (last in ASKS or here == 'every') or here == 'every' and last == 'for':
        thing = re.sub(r'^every ', '', at)
        return f'write `{ASKS.get(last, "every")} {thing.split(":")[0]}: …`'
    for words, sign in COMPARED:
        if re.search(rf'\bis {words} [\w.]*\s*$', before):
            return f'two values are compared with a sign: write `{sign}` for `is {words}`'
    if expected.startswith('a type') and at[:1] == ':':
        kind = re.match(r':\s*([\w/]+)', at)
        return f'a field and its type stand behind each other without a colon: write `{last} {TYPES.get(kind.group(1).lower(), kind.group(1))}`' if kind else ''
    if expected.startswith('"|"') and '(' in before:                         # an input
        two = re.search(r'(\w+) +(\w+)\s*$', before)
        if two and two.group(1) == 'new':
            return f'a thing is written with a capital: write `new {two.group(2).capitalize()} {here or "id"}`'
        return f'an input is written like `slot`, `minutes count`, `known {last}` for a thing that is there, or `new Box id` for one that is made'
    if expected.startswith('"|"') and re.fullmatch(r'[a-z]\w*', last):
        return (f'"{last}" alone is no type: a type is `text`, `count`, `yes/no`, `date`, a word of the glossary with its capital, '
                f'or a choice of two words or more, like `{last} | {"closed" if last != "closed" else "open"}`')
    return ''


def ending(line, at, here, before, last, expected):
    """the same, for what a rule ends with: its reason and its id; and for a line of the glossary or an action"""
    if 'the id of the rule at the end' in expected and re.search(r'\S\s*\[\w+(?: \w+)?\]\s*(#.*)?$', at):      # it has one, so something else is wrong
        why = re.search(r'\b(?:else|as)\s+(.*?)\s*\[\w+(?: \w+)?\]\s*(?:#.*)?$', line)
        given = re.search(r'\b(\w+)\s+is\s+$', before)
        if why and '"' in why.group(1):
            return ending(line, '"' + why.group(1).split('"')[1], '', 'else ', 'else', '')
        if why:
            return f'a reason is one word: write `{"_".join(re.findall(r"[A-Za-z0-9]+", why.group(1).replace("_", " ")))}`'
        if given:
            return f'write `{given.group(1)} = {here}`'
        if re.match(r'\w+ =', at):
            return 'write a comma between two fields'
        if re.match(r'\d', at):
            return f'write `{last} = {re.match(r"[0-9:.-]+", at).group()}`'
        return ''
    if 'the id of the rule at the end' in expected:
        if re.search(r'\b(else|as)\s+\w+\s+$', before) and here and not re.fullmatch(r'[A-Z]+\d+\w*', here):
            return f'a reason is one word: write `{last}_{here}`'
        round_ = re.match(r'\((\w+(?: \w+)?)\)$', at.strip())
        if round_:
            return f'the id stands between square brackets: write `[{round_.group(1)}]`'
        if at[:1] == '[':
            return 'an id is a letter with a number between square brackets, such as `[R1]`'
        return 'the id stands between square brackets: write `[%s]`' % here if here else 'a rule has an id at its end, such as `[R1]`'
    if at[:1] in ('[', '') and '"else"' in expected:
        return 'say what somebody is told when it is not so, for example `else too_small`'
    if at[:1] in ('[', '') and '"as"' in expected:
        return 'say what somebody is told, for example `as already_taken`'
    if at[:1] == '"' and re.search(r'\b(else|as)\s+$', before):
        return 'a reason is one word: write `%s`' % ('_'.join(re.findall(r'\w+', at.split('"')[1])) or 'too_small')
    if '":"' in expected and re.match(r'\s*[A-Z][\w ]*$', before) and here in ('a', 'an', 'the', 'is', 'means'):
        return f'put a colon behind the word: `{before.strip()}: …`'
    made = re.search(r'\(.*\ba ([A-Z]\w*)\s+$', before)
    if made and here:
        return f'write `new {made.group(1)} {here}` for a thing that is made here, or `known {here}` for one that is there'
    return ''


RULE, NAME, PATH = r'(?P<x>[A-Z]+\w*\d\w*)', r'(?P<x>[a-z]\w*)', r'(?P<T>[A-Z]\w*)\.(?P<f>\w+)'
AWAY, OTHER, KIND = r'(?:remove|delete|drop|retire)', r'(?:set|change|update|modify|replace|edit)', r'(?:rule|command|action|term|word|invariant|axiom|promise|query)'
CHANGES = (                                                    # how somebody writes a change of a story, and how it is written; the first that fits
    (rf'rename\b', 'that is no change of FLL: a new name is a new thing, so `add` that one and `retire` the old one'),
    (rf'{AWAY} (?:{KIND} )?(?P<x>[A-Z]\w*)\s*$', 'write `retire {x}`'),
    (rf'{AWAY} (?:command|action) {NAME}', 'write `retire {x}`'),
    (rf'{AWAY} {NAME}\s*$', 'write `retire {x}` for a command, or `remove setting {x} <its value>` for a setting'),
    (rf'{AWAY} (?:field )?{PATH}\s*$', 'write `remove field from {T}: {f} …`, with its type behind it as the spec has it'),
    (rf'(?:set|update) {RULE}\.\w+ to (?!")', 'the new text stands between quotes: `set {x}.requires to "…", was "…"`'),
    (rf'{OTHER} (?:rule )?{RULE}(?![\w.])', 'name the part that changes: `set {x}.requires to "…", was "…"`. For a line with `refuses` or `then` that part is `when` or `then`'),
    (rf'{OTHER} (?:setting )?{NAME}(?: to| =|:)? (?P<v>\[[^\]]*\]|\d[^,]*)', 'write `set setting.{x} to {v}, was …`'),
    (rf'set [\w.]+ =', 'write `to` for `=`'),
    (rf'(?!set){OTHER} (?:field )?{PATH}', 'write `set {T}.{f} to …, was …`'),
    (rf'(?!set){OTHER}\b', 'a story says `add`, `set … to …, was …`, `remove` or `retire`'),
    (r'set \S+ to ("[^"]*"|\S+)\s*$', 'say what it was: `…, was <the old value>`'),
    (rf'add (?:field )?{PATH} (?P<t>.+)', 'write `add field to {T}: {f} {t}`'),
    (r'add field (?P<f>\w+) to (?P<T>\w+)', 'write `add field to {T}: {f} …`, with its type behind it'),
    (r'add value (?P<v>\w+) to (?P<T>\w+\.\w+)', 'write `add value to {T}: {v}`'),
    (r'add rule to (?P<n>[\w, ]+) (?P<k>requires|refuses|then)\b', 'a colon behind the action: `add rule to {n}: {k} …`'),
    (r'add setting (?P<x>\w+)(?: =|:| to) (?P<v>.+)', 'write `add setting {x} {v}`'),
    (r'add (?P<x>[a-z]\w*)(?: =|:| to)? (?P<v>\d.*)', 'write `add setting {x} {v}`'),
    (r'add command [^\n]*\) (?:by [\w, ]+ )?(requires|refuses|then)\b', 'each rule of a new command stands on a line of its own under it'))


def change(line):
    """how this line of a story is written, or nothing"""
    for form, way in CHANGES:
        if got := re.match(form, line.strip()):
            return way.format(**got.groupdict())
    return ''


def mend(wrong, text):
    """the mistakes [(line, column, message)] of a text that is no FLL, each with how to write it (or nothing) as a fourth.
    What a tab at the start of a line breaks is told once"""
    lines, tabs = text.split('\n'), {n for n, _, m in wrong if m.startswith('a tab at the start')}
    story = text.startswith('increment')
    return [(n, c, m, story and change(lines[n - 1]) or rule(lines[n - 1]) or advice(lines[n - 1], c, m)) for n, c, m in wrong if n not in tabs or m.startswith('a tab at the start')]


def told(wrong, text):
    """the same, with the advice behind each message"""
    return [(n, c, m + (f' ({say})' if say else '')) for n, c, m, say in mend(wrong, text)]
