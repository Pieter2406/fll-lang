"""What the rules of a command look at, count, keep and fill in, and which words of the glossary are worked out: read from the texts."""
import re
import fllc

MADE = re.compile(r'\s*(?:for every [A-Z]\w* \w+(?: with .*?)?:\s*)?([A-Z]\w*) \w+ exists with (.*)$')      # a thing that comes: its kind, its fields


def gives(spec, cmd):
    """{(kind, field)} that this command fills in in the new things it makes"""
    return {(m.group(1), re.match(r'\w+', part.strip()).group()) for r in spec.rules if r['kind'] == 'does' and r['cmd'] == cmd
            for clause in fllc.split_top((fllc.split_when(r['body']) or (0, r['body']))[1], ';')
            for m in [MADE.match(clause)] if m
            for part in fllc.split_top(m.group(2)) if part.strip()}


def spelled_out(spec, text):
    """a text with behind it the meanings of the glossary words that it uses, and of the words those use"""
    done, more = set(), True
    while more:
        more = False
        for f, d in spec.funcs.items():
            if f not in done and d['how'] == 'means' and re.search(rf'\b{f}\(', text):
                text, more = f'{text} ; {d["body"]}', done.add(f) or True
        for _, words, body, _ in spec.preds:
            key = ' '.join(words)                              # (`s is Crowded` and `s is crowded` are the same word)
            if key not in done and re.search(rf'\bis (?:not )?{re.escape(key)}\b', text, re.I):
                text, more = f'{text} ; {body}', done.add(key) or True
    return text


def looks_does(spec, cmd):
    """what the rules of a command look at before anything happens (what it refuses on, every `when`, every `for every … with`),
    and what they then do"""
    looks, does = [], []
    for r in spec.rules:
        if r['cmd'] == cmd and r['kind'] == 'reject':
            looks.append(r['cond'])
        elif r['cmd'] == cmd and r['kind'] == 'does':
            when = fllc.split_when(r['body'])
            looks += [when[0]] if when else []
            does.append(when[1] if when else r['body'])
            looks += [c for c in fllc.split_top(does[-1], ';') if re.match(r'\s*for every [A-Z]\w* \w+ with ', c)]     # (the clause whole: where its condition ends is not read)
    return ' ; '.join(looks), ' ; '.join(does)


def stored(spec):
    """the glossary words whose value some command stores just as it is: that shows in the field"""
    out = set()
    for cmd in spec.commands:
        for clause in fllc.split_top(looks_does(spec, cmd)[1], ';'):
            made = MADE.match(clause)
            for part in fllc.split_top(made.group(2)) if made else [re.sub(r'^\s*for every [^:]*:\s*', '', clause)]:
                if m := re.match(r'[\w.]+\s*=\s*(\w+)\([^()]*\)$', part.strip()):
                    out.add(m.group(1))
    return out


def worked_out(spec):
    """{word: (parameter, kind, kinds that it reads, fields that it reads, date or moment or nothing)} for what the spec works out
    for one thing and stores nowhere"""
    out, kept = {}, stored(spec)
    for f, d in spec.funcs.items():
        if d['how'] != 'means' or len(d['params']) != 1 or d['params'][0][1] not in spec.records or f in kept:
            continue                                           # (what a command stores shows in the field)
        v, T = d['params'][0]
        text = spelled_out(spec, d['body'])
        reads = set(re.findall(r'\.(\w+)', text))
        time = {ft.get('word') for rec in spec.records.values() for x, ft in rec['fields'].items() if x in reads} \
            | {word for word, name in (('date', 'today'), ('moment', 'now')) if re.search(rf'\b{name}\b', text)}
        out[f] = v, T, {U for U in spec.records if re.search(rf'\b{U}\b', text)}, reads, time & {'date', 'moment'}
    return out


def pointing(spec, kinds, U):
    """those of these kinds of which a thing points to a U"""
    return {T for T in kinds if any(ft['k'] == 'ref' and ft['T'] == U for ft in spec.records[T]['fields'].values())}


def unlimited(spec, cmd, makes, writes):
    """(the kinds of which this command makes a thing while nothing that it looks at counts them, the numbers that it keeps on
    things that are there and the marks and names of things that no other command sets to something else: whether a rule stops on
    one of those is not read here but played, see Gaps.stops)"""
    looks, does = looks_does(spec, cmd)
    out = {T for T in makes if not re.search(rf'\b(?:count|sum) of\b[^:]*\b{T} \w+\s*:', spelled_out(spec, looks))}
    does, keeps = spelled_out(spec, does), []
    sets = ' ; '.join(r['text'] for r in spec.rules if r['cmd'] == cmd and r['kind'] == 'does')
    gets = lambda f, mine: {' '.join(x.split()) for r in spec.rules if r['kind'] == 'does' and (r['cmd'] == cmd) == mine
                            for x in re.findall(rf'\.{f}\s+becomes\s+([^;\[#\n]+)', r['text'])}
    for U, f in sorted(writes):
        kind = spec.records[U]['fields'].get(f, {}).get('k') if U in spec.records else None
        if kind in ('int', 'bool', 'enum', 'ref') and re.search(rf'\.{f}\s+becomes\b', sets):
            if re.search(rf'\b(?:min|max)\([^;]*\.{f}\b', does):      # held under a most or above a least: that counts what points to the thing
                out -= pointing(spec, out, U) or out               # (nothing points to it: then anything may be what it counts)
            elif kind == 'int' or not gets(f, False) - gets(f, True):
                keeps.append((U, f))                               # (a mark that another command sets to something else is a state of the thing: it counts nothing)
    return out, keeps
