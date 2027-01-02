"""The way to mend a mistake: the word that was probably meant, or how a line is written that is no FLL."""
import difflib, re
from core.written import reads, rule


TRUTH = {'true': 'yes', 'false': 'no'}
ELSEWHERE = {'unique': 'what may not be there. In an action: `refuses some Room r: r.name = name as already_there`. As a statement: `no two Room a, b: a.name = b.name`', 'sum': '`sum of b.people over (Booking b: …)`, with your own thing and field'}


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
    if word.lower() in ELSEWHERE and word not in words:
        return f'. Write {ELSEWHERE[word.lower()]}'
    return f'. Write `{TRUTH[word.lower()]}`' if word.lower() in TRUTH else meant(word, words, many=0)


RANKS = ('technical', 'functional', 'business', 'integrity', 'mandatory')
TYPES = {**dict.fromkeys(('integer', 'int', 'long', 'whole'), 'count'), **dict.fromkeys(('float', 'double', 'decimal', 'numeric'), 'number'),
         **dict.fromkeys(('string', 'str', 'varchar', 'char'), 'text'), **dict.fromkeys(('boolean', 'bool', 'flag'), 'yes/no'),
         **dict.fromkeys(('datetime', 'timestamp', 'time'), 'moment'), 'day': 'date', 'interval': 'period',
         **dict.fromkeys(('amount', 'euro', 'euros', 'eur', 'dollar', 'dollars', 'currency'), 'money'), 'percentage': 'percent'}
SIGNS = (('&', '`and`'), ('|', '`or`'), ('!', '`not (…)`'))
STARTS = {**dict.fromkeys(('require', 'must', 'needs', 'need', 'ensure', 'check', 'assert'), 'requires'),
          **dict.fromkeys(('refuse', 'reject', 'rejects', 'deny', 'forbid', 'forbids'), 'refuses')}
ASKS = {**dict.fromkeys(('any', 'exists', 'a', 'an', 'there', 'one'), 'some'), **dict.fromkeys(('all', 'each', 'for'), 'every')}
COMPARED = (('less than or equal to', '≤'), ('greater than or equal to', '≥'), ('more than or equal to', '≥'), ('at most', '≤'), ('at least', '≥'), ('less than', '<'),
            ('more than', '>'), ('greater than', '>'), ('equal to', '='), ('not equal to', '≠'), ('before', '<'), ('after', '>'))
OTHER_NAMES = {**dict.fromkeys(('terms', 'words', 'entities', 'types', 'model', 'models', 'things', 'data'), 'glossary'),
               **dict.fromkeys(('actions', 'operations', 'functions', 'methods', 'events'), 'commands'),
               **dict.fromkeys(('constants', 'config', 'configuration', 'parameters', 'variables'), 'settings'), **dict.fromkeys(('imports', 'import'), 'uses')}
SECTIONS = ('uses', 'publishes', 'glossary', 'settings', 'refusals', 'commands', 'invariants', 'promises', 'axioms', 'obligations', 'queries', 'templates')


def advice(line, column, message):
    """how such a line is written, or nothing. message: what the grammar says of it, which is about this column (from 1)"""
    at, before = line[column - 1:], line[:column - 1]
    here, last = re.match(r'\w*', at).group(), (re.findall(r'\w+', before) or [''])[-1]
    expected = message.partition('expected ')[2]
    if message.startswith('a tab'):
        return '`fll tidy` does it for you'
    if re.match(r'<{7}|={7}|>{7}|\|{7}', line):
        return 'git stopped here in the middle of a merge. `fll merge` puts the stories of both branches in the spec'
    if at[:1] == '\ufeff':
        return 'an invisible mark (a BOM) stands before the first word. `fll tidy` takes it away from a spec; save a story as UTF-8 without BOM'
    if (strange := elsewhere(line, at, before, expected)):
        return strange
    if '"|"' in expected and re.match(r'means\b', at):
        return f'what a word means is written as `{before.split()[0]} is {last} means …`'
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
    return fact(at, before, last, expected) or condition(line, at, here, before, expected) or asked(at, here, before, last, expected) or ending(line, at, here, before, last, expected)


def of_a_person(f):
    return f'. What is kept of a person stands in a thing of its own in the glossary, for example `Account: what we know of a person.` with `person Person fixed` and `{f} …` under it'


def elsewhere(line, at, before, expected):
    """the same, for what is right in another language"""
    if re.match(r'//|--|/\*', at) and not before.strip():
        return 'a remark begins with `#`'
    more = re.match(r'([+-])= *([^;\[#]+)', at)
    if more and (path := re.search(r'([a-z]\w*(?:\.\w+)*) *$', before)):
        return f'write `{path[1]} becomes {path[1]} {more[1]} {more[2].strip()}`'
    words = re.match(r'"\w+"(?: *\| *"\w+")+', at)
    if words and expected.startswith('a type') and (field := re.search(r'(\w+) +$', before)):
        if re.search(r'"[^A-Za-z]', re.sub(r'" *\| *"', '|"', words[0].rstrip('"'))):
            return 'each choice is a word that starts with a letter, without quotes: `state open | closed`'
        return f'without quotes: write `{field[1]} {words[0].replace(chr(34), "")}`'
    if at[:1] == '=' and '")"' in expected and (asked_ := re.search(r'[(,] *([^(),]+?) *$', before)) and re.match(r' {2}\w', line):
        return f'what is asked has no value of its own: write `{asked_[1]}`. A number that is always the same is a setting'
    if re.match(r'by\b', at) and expected.startswith('"gives"'):
        return f'a query does not say who asks: write `{before.strip()} gives …`'
    if (add := re.search(r'\bsum *(?:of\b|\()? *$', before)) or '"over"' in expected and re.search(r'\bsum of [\w.]+ *$', before):
        rest = before[add.start():] + at if add else before[before.rindex('sum of'):] + at
        two = re.match(r'sum *(?:of\b|\() *(?:\w+\.)?(\w+)', rest)
        kind = re.search(r'\b(?:every|over|all) ([A-Z]\w*)', rest)
        if not kind or not two or two[1] in ('over', 'every', 'all'):
            return f'write {ELSEWHERE["sum"]}'
        return f'write `sum of {kind[1][0].lower()}.{two[1]} over ({kind[1]} {kind[1][0].lower()}: …)`'
    return statement(line, at, expected)


def statement(line, at, expected):
    """the same, for a line under `invariants`: its id behind it, as a rule has it, or a sentence that only a person can read"""
    got = re.fullmatch(r'\s+(?:([A-Z]+\d+\w*) +(?:(\w+) +)?)?(.*?)\s*(?:\[(\w+)(?: (\w+))?\])?\s*(?:#.*)?', line)
    if not got:
        return ''
    id, rank, text = got[1] or got[4], got[2] if got[2] in RANKS else got[5] if got[5] in RANKS else None, got[3]
    if got[2] and got[2] not in RANKS:                         # no rank, but the first word of what is said
        text = f'{got[2]} {text}'
    plain = re.fullmatch(r"[A-Za-z][\w', -]*\.?", text) and len(text.split()) > 4 and not re.match(r'(every|some|no|two|open|requires|refuses|then)\b', text)
    if plain and id and (got[1] and re.match(r'[a-z]', at) and '"and"' in expected or expected.startswith('a rank')):
        return f'a sentence that no solver can read stands under `axioms`: write `{id} {rank or "business"} {text}` there'
    if expected.startswith('a rank') and got[4] and not got[1]:
        text = re.sub(r'^(Every|Some|No)\b(?= (two )?[A-Z]\w* \w+[:,])', lambda m: m[0].lower(), text)
        return f'the id of a statement stands first: write `{id} {rank or "functional"} {text}`'
    return ''


def fact(at, before, last, expected):
    """the same, for a field that may be empty or holds one of a few words, and for a setting"""
    field = re.search(r'(\w+) (\w+) ?$', before)
    if field and '"|"' in expected and re.match(r'optional\b|\?|or (none|nothing|empty|null)\b|\| *null\b', at):
        name = re.search(r'(\w+) optional \w+ ?$', before)
        return f'what may be left empty says so before its type: write `{name[1] if name else field[1]} optional {field[2]}`'
    if re.search(r'\boptional *$', before) and not at.strip() and (name := re.search(r'(\w+) optional *$', before)):
        return f'its type comes behind `optional`: write `{name[1]} optional text`, or another type'
    if field and '"|"' in expected and re.match(r'/ *\w', at):
        words = [field[2], *re.findall(r'\w+', re.match(r'(/ *\w+ *)+', at)[0])]
        return f'one of a few words: write `{field[1]} {" | ".join(words)}`'
    if field and field[2] in ('list', 'set', 'array', 'map') and '"|"' in expected:
        return 'FLL has no lists in a field: make each of them a thing of its own in the glossary, with a field that says what it belongs to, such as `room Room fixed`'
    if expected.startswith('a type') and (round_ := re.match(r'\(([\w |]+)\)', at)):
        return f'without brackets: write `{last} {round_[1]}`'
    if expected.startswith('a value: 30') and (value := re.match(r'(?:[=:]|count\b|number\b) *([\d\[][^#]*)', at)):
        return f'a setting and its value stand behind each other: write `{last} {value[1].strip()}`'
    unit = re.match(r'\s+(\w+) (\d+) +$', before)
    if unit and re.match(r'[a-z]\w*\s*(#.*)?$', at) and '","' in expected:
        word = re.match(r'\w+', at)[0]
        return f'a value has no unit, so say that in the name: write `{unit[1] if word in unit[1] else unit[1] + "_" + word} {unit[2]}`'
    return ''


def condition(line, at, here, before, expected):
    """the same, for `if … then …` inside a condition, and for a guarantee without its rank"""
    if expected.startswith('a rank') and re.match(r'\s+[A-Z]+\d+\w* $', before):
        if here in RANKS:
            return f'without a colon: write `{before.strip()} {here} {" ".join(re.findall(chr(92) + "w+", at)[1:2])} …`'
        return f'say how firm it is, before the rest: write `{before.strip()} functional {here} …`, or another rank ({", ".join(RANKS)})'
    if '"requires"' not in expected and (here in ('if', 'implies') or re.match(r'=?[=-]?>|[⇒→]|\)', at) and THEN.search(line)) and not re.match(r'\s*(then )?(when|if)\b', line):
        return f'`if A then B` is said with `not` and `or`: write `{turned(line) or "not (A) or (B)"}`'
    return ''


THEN = re.compile(r' *(?:\bimplies\b|[=-]>|[⇒→]) *')


def turned(line):
    """`if A then B` or `A implies B` as FLL writes it, but only when it is the whole condition and cannot be read in two ways; else nothing"""
    text = re.sub(r'\s*\[\w+(?: \w+)?\]\s*$', '', re.sub(r'\s+#.*$', '', line))
    got = re.match(r'\s*(?:[A-Z]+\w*\d\w* \w+ +)?(?:(?:every|some|no) [^:]*: |requires )(.*)$', text)
    if not got:
        return ''
    said = re.sub(r'\s+else \w+$', '', got[1]) if 'requires ' in text[:got.start(1)] else got[1]
    two = re.fullmatch(r'if (.+?)(?: then |, *then |, *)(.+)', said) if said.startswith('if ') else re.fullmatch(f'(.+?){THEN.pattern}(.+)', said)
    if not two:
        return ''
    parts = []
    for x in (two[1].strip(), two[2].strip()):
        x = x[1:-1] if re.fullmatch(r'\([^()]*\)', x) else x
        if re.search(r'\b(if|then|else|implies|unless)\b|[:,]', x) or THEN.search(x) or x.count('(') != x.count(')'):
            return ''
        parts.append(x)
    first, then = parts
    way = f'not ({first}) or ' + (f'({then})' if re.search(r' (and|or) ', then) else then)
    return way if reads(f'`{way}`', '') else ''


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
    if expected.startswith('"|"') and '(' in before and re.search(r'\)\s+gives\b', at):
        return 'a query has only names and types between its brackets, such as `id`, `day date` or `box Box`: `known` and `new` are for commands'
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
