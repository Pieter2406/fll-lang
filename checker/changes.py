"""What a story changes, in plain English: for the person who approves the story and does not read FLL. This is `fll read app.fll ONE.fli`.

Usage: python3 english.py app.fll [EARLIER.fli …] ONE.fli
       python3 english.py --from old.fll new.fll                 two versions of a spec

It writes out both versions of the spec (english.py) and tells every line that is not the same: what is new, what it was and is now, what is
gone. So a change is never missed because of the way the story is written. What the writer assumed (`# Answers`) stands at the end.
"""
import re
import answers, fllc
from fllc import SpecError
from english import RANKS, Page, fold, low, sentence
from stories.files import not_right, versions


def again(line, first):
    """a line of english.py behind other first words. Its ids stay together: `(B2, fixed)`"""
    text = re.sub(r'^\s*- ', '', line)
    text = re.sub(r'\s*(\([\w]+(?:, \w+)*\))$', lambda m: '\u00a0\u00a0' + m.group(1).replace(' ', '\u00a0'), ' '.join(text.split()))
    return fold(text, first).replace('\u00a0', ' ')


def told(old, new, pad=''):
    """the lines of [(key, line)] that are new, otherwise or gone, in the order of the new one"""
    was, now, out = dict(old), dict(new), []
    for k, line in new:
        if k not in was:
            out.append(again(line, pad + '- New: '))
        elif was[k] != line:
            out += [again(was[k], pad + '- Was: '), again(line, pad + '  Now: ')]
    return out + [again(line, pad + '- Gone: ') for k, line in old if k not in now]


class Changes:
    def __init__(self, old, new, path):
        self.a, self.b = Page(old, path), Page(new, path)

    def lines(self):
        a, b = self.a, self.b
        was, now = a.spec.commands, b.spec.commands
        yield from b.chapter('New: what can be done', [l for c in now if c not in was for l in b.command(c)])
        yield from b.chapter('Changed: what can be done', [l for c in now if c in was for l in self.command(c)])
        yield from b.chapter('Gone: what can no longer be done', [f'- {sentence(low(c))}' for c in was if c not in now])
        yield from b.chapter('Words', list(self.words()))
        yield from b.chapter('What can be set', told(a.settings(), b.settings()))
        yield from b.chapter('Which no comes first', told(*([('order', line) for line in page.order()] for page in (a, b))))
        for (title, old), (_, new) in zip(a.statements(), b.statements()):
            yield from b.chapter(title, told(old, new))
        yield from b.chapter('What can be looked up', told(a.queries(), b.queries()))
        yield from b.chapter('Between this spec and others', told(list(a.others()), list(b.others())))

    def command(self, name):
        """what is otherwise in a command that was there"""
        (head, rules), (head2, rules2) = self.a.told(name), self.b.told(name)
        part = lambda told: [(k, re.sub(r'^- ', f'- {title[:-1].lower()}: ' if title != 'Then:' else '- then: ', line)) for title, say in told for k, line in say]
        got = told(head + part(rules), head2 + part(rules2))
        return [f'### {sentence(low(name))}', '', *got, ''] if got else []

    def words(self):
        """a new word with all its fields; of a word that was there only what is otherwise"""
        old, new = self.a.words(), self.b.words()
        had, has = {k[0] for k, _ in old}, {k[0] for k, _ in new}
        for w in dict.fromkeys(k[0] for k, _ in new + old):
            mine = lambda x: [(k, line) for k, line in x if k[0] == w]
            if w not in had:
                first, *fields = mine(new)
                yield again(first[1], '- New: ')
                yield from (line for _, line in fields)
            elif w not in has:
                yield again(mine(old)[0][1], '- Gone: ')
            else:
                yield from told(mine(old)[:1], mine(new)[:1])
                fields = told(mine(old)[1:], mine(new)[1:], '  ')
                if fields:
                    yield from [f'- **{w}**', *fields]


def unasked(text):
    """[(question, what the writer assumed, or '' when nobody answered it yet)] of the block `# Answers`"""
    out = []
    for _, line in answers.block(text):
        ask, answer, *_ = [p.strip(' |') for p in line.split(' | ')] + ['']
        how = answers.state(answer)
        if how in ('assumed', 'open'):
            out.append((ask, sentence(re.sub(r'^assumed:? *', '', answer)) if how == 'assumed' else ''))
    return out


def assumed(text):
    """[line] for each question that the writer answered without asking, or left open"""
    return [fold(f'{ask} {answer or "Nobody answered this yet."}', '- ') for ask, answer in unasked(text)]


def read(argv):
    """the whole text, or SpecError or IncError"""
    old, new, path, name = versions(argv)
    changes = Changes(fllc.whole(old, path), fllc.whole(new, path), path)
    id, _, title = name.partition(' (')
    title = title[:-1]
    out = [f'# {title if title and title != "no title" else id}', '']
    if '--from' in argv:
        out += [f'What is not the same in {id} as in the version before.', '']
        said = []
    else:
        with open([a for a in argv if a.endswith('.fli')][-1], encoding='utf-8') as f:
            text = f.read()
        try:
            said = assumed(text)
        except SpecError as e:
            said = [fold(f'This part of the story cannot be read: {e}', '- ')]
        out += [f'Story {id}, on {changes.b.spec.context}.' + needs(text), '']
    out += [x for line in not_right(old, new, path, argv) for x in (fold(line, ''), '')]
    got = list(changes.lines())
    out += got or ['It changes nothing of what the spec says.', '']
    out += changes.b.chapter('Assumed, nobody was asked', said)
    out += changes.b.legend({w for w in RANKS if re.search(rf'\(\w+,[^()]*\b{w}\b[^()]*\)$', '\n'.join(got), re.M)})
    out.append('A line of the spec that is not named here stays as it was.' if got else '')
    return '\n'.join(out).rstrip() + '\n'


def needs(text):
    """` It comes after ROOM-11. It stands behind the switch “big-rooms”.`"""
    on = re.findall(r'(?m)^\s+depends on ([\w., -]+?)\s*(?:#.*)?$', text)
    switch = re.search(r'(?m)^\s+toggle ([\w.-]+)', text)
    return (f' It comes after {", ".join(on)}.' if on else '') + (f' It can be switched on and off, by “{switch.group(1)}”.' if switch else '')
