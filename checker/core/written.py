"""How a rule is written that says what is meant in the words of another language: `delete loan`, `loan.count += 1`, `count(Loan l: …)`.

The grammar tells what could have stood at the place where the reading stopped, and that is not where the mistake is. Here the whole rule is
looked at. Where all of it can be told, the advice is the whole rule, ready to paste: test_hints.py reads each of those with the grammar.
"""
import re
import grammar

PATH, THING, VALUE = r'[a-z]\w*(?:\.\w+)+', r'(?P<T>[A-Z]\w*)', r'\S.*'
MANY = re.compile(rf'(?:for )?(?:every|each|all|any) (?:(?!every|with|for)(?P<w>[a-z]\w*) )?{THING} (?P<x>[a-z]\w*)(?: (?:with|where|when|if) (?P<c>[^:]+?))?(?:(?P<sep>[:,])\s*(?P<e>.+ becomes .+|create .+)| (?P<b>becomes .+))')
EFFECTS = (                                                    # the first that fits; `then` stands before each already
    (r'if (?P<c>.+?)(?:,|:| then) (?P<e>.+)', '`then when {c}, {e}`'),
    (r'when (?P<c>[^,]+?)(?::| then) (?P<e>.+)', '`then when {c}, {e}`'),
    (r'when [^,]+$', 'with a comma between the two: `then when …, …`'),
    (rf'(?:set|change|update|let) (?P<p>{PATH}) (?:to|=|:=|be) (?P<v>{VALUE})', '`then {p} becomes {v}`'),
    (rf'(?P<p>{PATH}) (?:increases|goes up|is increased) by (?P<v>{VALUE})', '`then {p} becomes {p} + {v}`'),
    (rf'(?P<p>{PATH}) (?:decreases|goes down|is decreased) by (?P<v>{VALUE})', '`then {p} becomes {p} - {v}`'),
    (rf'(?:increase|increment|raise) (?P<p>{PATH}) by (?P<v>{VALUE})', '`then {p} becomes {p} + {v}`'),
    (rf'(?:decrease|decrement|lower) (?P<p>{PATH}) by (?P<v>{VALUE})', '`then {p} becomes {p} - {v}`'),
    (rf'(?P<p>{PATH}) ?(?P<s>[+-])= ?(?P<v>{VALUE})', '`then {p} becomes {p} {s} {v}`'),
    (rf'(?P<p>{PATH}) becomes \+ ?(?P<v>\d.*)', '`then {p} becomes {p} + {v}`'),
    (rf'(?P<p>{PATH}) ?(?:\+\+)$', '`then {p} becomes {p} + 1`'),
    (rf'(?P<p>{PATH}) (?:is set to|is changed to|changes to|will be|:=|=|is|to) (?P<v>{VALUE})', '`then {p} becomes {v}`'),
    (r'(?:delete|remove|destroy|erase|drop) (?:the )?(?P<x>[a-z]\w*)$', None),
    (r'(?P<x>[a-z]\w*) is (?:deleted|removed|destroyed|erased)$', None),
    (r'(?:update|change|set) (?P<x>[a-z]\w*) (?:with|set) (?P<f>\w+) = (?P<v>[^,]+)$', '`then {x}.{f} becomes {v}`'),
    (r'(?P<e>[^,]*? becomes [^;]+?) (?:if|when) (?P<c>.+)', '`then when {c}, {e}`'),
    (r'(?P<e>[^,]*? becomes [^;]+?) unless (?P<c>.+)', '`then when not ({c}), {e}`'),
    (rf'(?P<e>(?!when ).* becomes [^;,]+?)(?:,| and| then) (?:then )?(?P<f>{PATH} becomes .+)', '`then {e}; {f}`'),
    (r'(?:emit|send|sends|publish|raise|fire|notify|trigger) (?P<e>[\w.]+\(.*\))', '`then emits {e}`'),
    (rf'(?:create|make|add) (?:a |an |the |new |a new )?{THING} (?!with\b)(?P<x>[a-z]\w*) with (?P<r>.+)', '`then create {T} {x} with {r}`'),
    (rf'(?:create|make|add) (?:a |an |the |new |a new )?{THING} (?!with\b)(?P<x>[a-z]\w*) ?\((?P<r>.+)\)', '`then create {T} {x} with {r}`'),
    (rf'(?:create|make|add) (?:a |an |the |new |a new )?{THING} with (?P<r>.+)', '`then create {T} id with {r}`, and `new {T} id` among the inputs of the command'),
    (rf'(?:create|make|add) (?:a |an |the |new |a new )?{THING}(?: (?P<x>[a-z]\w*))?$', 'with what it holds: `then create {T} id with …`, a comma between the fields'),
    (r'(?P<x>[a-z]\w*) becomes (?P<v>.+)', 'which field of which thing changes, such as `then loan.status becomes {v}`'))
GONE = ('nothing is taken out: a thing stays, and a field says that it is gone. Write `status there | gone` in the glossary and `then {x}.status becomes gone` here')

CONDITIONS = (                                                 # somewhere in a condition
    (r'\bcount ?\((?=(?:[a-z]\w* )?[A-Z])', 'write `count of (…)`'),
    (r'\b(?:count of|number of|count) (?:all |the )?(?:[a-z]\w* )?[A-Z]', 'write `count of (Loan l: …)`: the kind of thing, a name for one, a colon and which ones count'),
    (r'\bsum ?\(|\bsum of [A-Z]', 'write `sum of l.amount over (Loan l: …)`'),
    (r'\bthere (?:is|are|exists?) no\b', 'write `no Loan l: …`'),
    (r'\bthere (?:is|are|exists?)\b', 'write `some Loan l: …`'),
    (r'\b(?P<q>no|some|every|any) (?P<w>[a-z]\w* )?(?P<T>[A-Z]\w*) (?P<x>[a-z]) (?:with|where|when|that|such that|if) (?P<c>.+?)(?= else | as |$)', 'write `{q} {w}{T} {x}: {c}`'),
    (r'\b(?P<q>no|some|every|any) (?P<w>[a-z]\w* )?(?P<T>[A-Z]\w*) (?:with|where|when|that|of|for|on|in|has|is)\b', 'give the thing a name, and put a colon behind it: `{q} {w}{T} x: …`'),
    (r'(?P<p>[a-z][\w.]*) (?:is )?between (?P<a>[\w.]+) and (?P<b>[\w.]+)', 'write `{p} ≥ {a} and {p} ≤ {b}`'),
    (r'(?P<p>[a-z][\w.]*) in (?P<a>\d+)\.\.(?P<b>\d+)', 'write `{p} ≥ {a} and {p} ≤ {b}`'),
    (r'(?P<p>[a-z][\w.]*) (?:is )?(?P<n>not )?in [\[({](?P<l>\w+(?:, ?\w+)*)[\])}]', None),
    (r'\bif (?P<a>.+?) then (?P<b>.+?)(?= else | as |$)', 'write `not ({a}) or {b}`'),
    (r'(?P<a>\S.*?) (?:implies|=>|->|⇒) (?P<b>.+?)(?= else | as |$)', 'write `not ({a}) or {b}`'),
    (r'(?P<p>now|\w[\w.]*\.(?:start|end)) (?P<s>[+-]) (?P<n>\w+) days?\b', 'write `{p} {s} {n} * 1440`: with a moment a number is so many minutes'),
    (r'(?P<p>\w[\w.]*) (?P<s>[+-]) (?P<n>\w+) days?\b', 'write `{p} {s} {n}` when that is a date: a number is so many days then. With a moment it is so many minutes: `{p} {s} {n} * 1440`'),
    (r'(?P<p>\w[\w.]*) (?P<s>[+-]) (?P<n>\w+) minutes?\b', 'write `{p} {s} {n}`: with a moment a number is so many minutes'),
    (r'(?P<p>\w[\w.]*) (?P<s>[+-]) (?P<n>\w+) hours?\b', 'write `{p} {s} {n} * 60`: with a moment a number is so many minutes'),
    (r'\bnot empty (?P<p>[a-z][\w.]*)', 'write `{p} is not empty`'),
    (r'(?<!is )(?<!not )\bempty (?P<p>(?!as\b|else\b|and\b|or\b)[a-z][\w.]*)', 'write `{p} is empty`'))


def many(said):
    """what happens to several things at once"""
    got = MANY.fullmatch(said)
    if not got:
        return 'write `then for every Loan l with …: l.status becomes …`' if re.match(r'(?:for )?(?:every|each|all|any)\b', said) else ''
    w, T, x, c, e, b = got.group('w', 'T', 'x', 'c', 'e', 'b')
    e = e or f'{x}.status {b}'                                 # `every open Loan l becomes closed`
    which = ' and '.join(part for part in (w and f'{x}.status is {w}', f'({c})' if w and c and ' or ' in c else c) if part)
    return f'write `then for every {T} {x}{f" with {which}" if which else ""}: {e}`'


def effect(said):
    if way := many(said):
        return way
    for form, way in EFFECTS:
        if got := re.fullmatch(form, said):
            parts = got.groupdict()
            if way and re.search(r'[+-] ?(?:\{s\} )?\{v\}|\{s\} \{v\}', way) and re.search(r' [-+] ', parts['v']):
                parts['v'] = f'({parts["v"]})'                 # `x -= a + b` takes both away
            told = GONE.format(**parts) if way is None else 'write ' * (way[0] == '`') + way.format(**parts)
            return '' if f'`then {said}`' in told else told    # it is written so already: something else is wrong


def condition(said):
    for form, way in CONDITIONS:
        if got := re.search(form, said):
            if re.search(r'\bnot[ (]*$', said[:got.start()]):
                return ''                                      # the opposite of it: that would be another rule
            parts = {k: v or '' for k, v in got.groupdict().items()}
            advice = alone(told(way, parts), got[0], said)
            return '' if advice.startswith('write `(') and re.search(r'[-+*×÷<>=≤≥≠]\s*$', said[:got.start()]) else advice
    return ''


def alone(way, was, said):
    """a condition of two parts goes between brackets when something else stands beside it"""
    whole = re.sub(r'\s+(?:else|as) \w+$', '', said)
    return way if was.strip() == whole.strip() else re.sub(r'^write `([^`]* (?:and|or) [^`]*)`', r'write `(\1)`', way)


def told(way, parts):
    """the advice of one form"""
    if way is None:
        names = re.split(r', ?', parts['l'])
        return f'write `{" and ".join(f"{parts["p"]} is not {v}" for v in names) if parts["n"] else parts["p"] + " is " + " or ".join(names)}`'
    return way.format(**{**parts, 'q': 'some' if parts.get('q') == 'any' else parts.get('q', '')})


def rule(line):
    """how the rule on this line is written, or nothing when it is in no form that is known here"""
    text = re.sub(r'\s*\[\w+(?: \w+)?\]\s*$', '', re.sub(r'\s+#.*$', '', line)).strip()
    text = re.sub(r'^add rule to [\w, ]+: ', '', text)
    word, _, said = text.partition(' ')
    way = word == 'then' and effect(said) or word in ('then', 'requires', 'refuses') and condition(said) or ''
    return way if way and reads(way, text) else ''


def reads(way, text):
    """is what is given FLL itself, and something else than what stood there? When it is not, the mistake was another one"""
    for got in re.findall(r'`([^`…]+)`', way):
        line = got if got.startswith('then ') else f'requires {got} else no'
        if got.startswith(('new ', 'status there')) or word_only(got):
            continue
        if got in text or grammar.check(f'context X\n\ncommands\n  do()\n    {line} [Q1]\n'):
            return False
    return True


def word_only(got):
    return not re.search(r'[=≠<≤>≥]| (?:is|becomes|emits|with|or|and) |\(', got)
