#!/usr/bin/env python3
"""One page for who approves a story: what it changes in plain English (changes.py), its cases (gaps.py) and its questions (unsaid.py).

  python3 checker/storypage.py spec.fll [earlier.fli …] story.fli [-o story.html]
  … --others DIR, --minutes 10     as for gaps.py. A large story can take an hour

The page is one file that opens in any browser. It loads nothing and sends nothing. Of each case the person says right, or not right and
what should happen; under each question, also those that the writer left
open or answered without asking, is room for an answer. One button gives all of it back as a text for the writer of the story.
It keeps what was said in that browser until the story changes. It approves nothing: the writer changes the story, and makes the page again."""
import hashlib, os, re, sys
from html import escape
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import changes, fllc, gaps, increments, story as st, unsaid
from core import ends, patience, proved
from core.whole import page as save
from core.texts import low, says, sentence
from fllc import SpecError
from overlooked.wording import PLAIN
from spoken import Spoken
from stories.files import broken, versions


def marked(text):
    """the plain reading (Markdown with headings, lists of two levels and bold) as HTML"""
    out, depth = [], 0
    bold = lambda s: '<br>'.join(re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', escape(' '.join(part.split()))) for part in re.split(r'\n *(?=(?:Given|Now): )', s))
    for part in re.split(r'\n(?=\s*- |#)|\n\s*\n', text):
        if not part.strip():
            continue
        item = re.match(r'( *)- ', part)
        now = 1 + len(item[1]) // 2 if item else 0
        out += ['<ul>'] * (now - depth) + ['</ul>'] * (depth - now)
        depth = now
        head = re.match(r'(#+) ', part)
        if item:
            out.append(f'<li>{bold(part[item.end():])}</li>')
        elif head:
            n = len(head[1]) + (len(head[1]) > 1)               # under the one title of the page: its parts are a step deeper
            out.append(f'<h{n}>{bold(part[head.end():])}</h{n}>')
        else:
            out.append(f'<p>{bold(part)}</p>')
    return '\n'.join(out + ['</ul>'] * depth)


class Asks:
    """the fields of the page, numbered over the whole of it"""
    def __init__(self):
        self.n = 0

    def area(self, label):
        return f'<label for="t{self.n}">{label}</label><textarea id="t{self.n}"></textarea>'

    def case(self, title, what, shown):
        self.n += 1
        n = self.n
        return (f'<fieldset class="case" data-what="{escape(what)}"><legend>{escape(title)}</legend>{shown}<div class="say">'
                f'<label class="yes" for="r{n}"><input type="radio" id="r{n}" name="c{n}" value="right"> Right</label>'
                f'<label class="no" for="w{n}"><input type="radio" id="w{n}" name="c{n}" value="not"> Not right</label></div>'
                f'<div class="why">{self.area("What should happen?")}</div></fieldset>')

    def question(self, n, text, of):
        whom = f'<p class="soft">{escape(says(of))}</p>' if of else ''
        return self.field(f'Question {n}', text + (f' ({says(of)})' if of else ''), f'<p>{escape(text)}</p>{whom}', 'Your answer')

    def field(self, title, what, shown, label):
        self.n += 1
        return f'<fieldset data-what="{escape(what)}"><legend>{escape(title)}</legend>{shown}{self.area(label)}</fieldset>'


def steps(case):
    """a case of gaps.py, laid out"""
    rows = []
    for line in case.split('\n'):
        head = re.match(r'(before|asked|then|until now): +', line)
        rows.append([head[1], line[head.end():]] if head else ['', line.strip()])
    return '<dl>' + ''.join(f'<dt>{h}</dt><dd>{escape(t)}</dd>' for h, t in rows) + '</dl>'


def cases(g, found, asks):
    if not g.each and not found:
        yield f'<p>{gaps.TIME_WAS_UP if patience.over() else gaps.NOTHING}</p>'
        return
    yield '<p>Say of each: right, or not right. The things and people in them are made up.</p>'
    for c in g.each:
        name = sentence(low(c['command']))
        yield f'<h3>{escape(name)} <span class="soft">({gaps.state(g, c)})</span></h3>'
        for n, case in enumerate([*c['does'], *c['refused'].values()], 1):
            yield asks.case(f'Case {n}', f'{name}, case {n}: {" / ".join(" ".join(l.split()) for l in case.split(chr(10)))}', steps(case))
        yield from (f'<p>{escape(line)}</p>' for line in gaps.beside(c))
        if c['also']:
            yield '<h4>It also lets through, in at least one case</h4>'
        for a in c['also']:
            yield asks.case(sentence(a['what']), f'{name} lets through: {a["what"]}', steps(a['example']) if a.get('show') else '')
    if found:
        yield '<h3>Easily overlooked</h3>'
    for n, q in enumerate(found, 1):
        yield asks.case(f'Case {n}', f'Easily overlooked, case {n}: {q["text"]}', f'<p>{escape(sentence(q["text"]))}</p>' + (steps(q['example']) if q.get('example') else ''))
    if patience.over():
        yield f'<p><b>{gaps.TIME_WAS_UP}</b></p>'
    if g.unseen:
        yield f'<p class="soft">{escape(gaps.untried(g))}</p>'


def answers(args, asks):
    """what the writer of the story answered without asking, and what nobody answered"""
    if '--from' in args:
        return
    with open([a for a in args if a.endswith('.fli')][-1], encoding='utf-8') as f:
        got = changes.unasked(f.read())
    if any(answer for _, answer in got):
        yield '<h3>Assumed, nobody was asked</h3>'
    for ask, answer in got:
        if answer:
            yield asks.case(ask, f'Assumed: {ask} {answer}', f'<p>{escape(answer)}</p>')
    if not all(answer for _, answer in got):
        yield '<h3>Nobody answered this yet</h3>'
    for ask, answer in got:
        if not answer:
            yield asks.field('Open question', f'Nobody answered this yet: {ask}', f'<p>{escape(ask)}</p>', 'Your answer')


def decisions(old, new, say, g, asks):
    todo = [say(t) for t in g.story.asks + st.forgotten(old, new)]
    if todo:
        yield '<h3>To decide before it is built</h3>'
    for text in todo:
        yield asks.field('Decision', f'To decide before it is built: {text}', f'<p>{escape(text)}</p>', 'Your answer')


def questions(got, say, asks):
    n, heads = 0, unsaid.parts(got)
    folded = heads[0][0] == unsaid.START
    for i, (head, those) in enumerate(heads):
        if folded and i == 1:
            yield f'<details><summary>The other {sum(len(q) for _, q in heads[1:])} questions</summary>'
        if those:
            yield f'<h3>{escape(head)}</h3>'
        for q, of in those:
            n += 1
            yield asks.question(n, say(q), of)
    if folded:
        yield '</details>'
    if got.get('on_purpose'):
        yield '<h3>Decided before: it does not do this, on purpose</h3><p>Does the story change one of these? Then say so.</p>'
    for x in got.get('on_purpose', []):
        yield asks.case(f'{x["id"]}', f'Not, on purpose, {x["id"]}: {x["text"]}', f'<p>{escape(" ".join(x["text"].split()))}</p>')
    if got['sentences']:
        yield '<h3>Said in a sentence only</h3><p>No test holds the app to these. Is one of them a rule that must never be broken? Then say so.</p>'
    for x in got['sentences']:
        yield asks.case(f'{x["id"]} ({x["was"]})', f'Sentence {x["id"]}: {x["text"]}', f'<p>{escape(" ".join(x["text"].split()))}</p>')


def page(args):
    old, new, path, name = versions(args)
    text = changes.read(args)
    say = Spoken(*(fllc.check_text(t, keep=True, light=True, path=path)[0] for t in (old, new)))
    got = unsaid.unsaid(old, new, path)
    g = gaps.Gaps(old, new, path)
    g.say = PLAIN
    asks, found = Asks(), g.cases()
    first, rest = marked(text).split('</h1>', 1)
    body = [first + '</h1>', '<p>Read what changes, say of each case whether it is right, and answer the questions that you can.</p>', '<h2>What changes</h2>', rest,
            asks.field('Your remark', 'What changes', '', 'Is something in this text not right, or is something missing?'), '<h2>Is this what you want?</h2>', *cases(g, found, asks)]
    asked = [*answers(args, asks), *decisions(old, new, say, g, asks), *questions(got, say, asks)]
    body += ['<h2>What the story does not say</h2>', *(asked or ['<p>There is nothing to ask.</p>'])]
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'storypage.html'), encoding='utf-8') as f:
        shell = f.read()
    id = name.partition(' (')[0]
    title = f'{id}: {re.search("^# (.*)", text)[1]}'
    key = hashlib.sha256((old + new).encode()).hexdigest()[:12]
    put = {'TITLE': escape(title), 'BODY_DATA': f'data-name="{escape(title)}" data-key="{escape(id)} {key}"', 'BODY': '\n'.join(body)}
    return re.sub('%(TITLE|BODY_DATA|BODY)%', lambda m: put[m[1]], shell), id


def main(args):
    proved.use()
    try:
        patience.taken(args)
        out = args.pop(args.index('-o') + 1) if '-o' in args else None
        args = [a for a in args if a != '-o']
        text, id = page(args)
        out = out or f'{re.sub(r"[^A-Za-z0-9_-]", "-", id)}.html'
        save(out, text)
    except (OSError, UnicodeDecodeError, increments.IncError, SpecError) as e:
        ends.stop(e, None if isinstance(e, (OSError, UnicodeDecodeError)) else broken(e, args))
    except (IndexError, ValueError):
        ends.usage(__doc__)
    print(f'{out} is there. Give it to who approves the story: it opens in any browser, and its last button gives back what that person said.')


if __name__ == '__main__':
    main(sys.argv[1:])
