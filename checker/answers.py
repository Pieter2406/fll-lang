#!/usr/bin/env python3
"""Every question of an interview (a "grill") is kept in the spec: who was asked what, what they said, and which statement says it now.

  python3 checker/answers.py spec.fll                          a spec with an Answers block
  python3 checker/answers.py spec.fll [earlier.fli …] story.fli  a story: the block stands in the last file, ids of the story count
  --json gives it as data

The block is a comment, so the checker and every other tool read past it:

  # Answers
  #   Q1 Can a book be lent twice at once?  | no, first bring it back  | R1, I1
  #   Q2 What does it look like?            | calm, big covers         | A1
  #   Q3 Reminders?                         | open                     |
  #   Q4 How long is a title?               | assumed: 80 characters   | longest

One line per question (it may wrap onto deeper lines): the question | the answer | the names of what says it: ids, settings, terms,
Term.field, commands, queries. `open`: nobody answered yet. `assumed: …`: the one who writes chose it, a person may still change it.

Ends with 1 when a question has no answer or no place in the spec, or names something that is not there. It also names what the spec
says while no question led to it: that was the writer's own idea, so a person must hear of it. That is no error.
Not seen: whether a statement says what the answer meant (gaps.py shows that in cases), and questions that were never written down."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc, increments, story as st
from core import ends
from fllc import SpecError

HEAD = re.compile(r'\s*#\s*Answers\s*$')
LINE = re.compile(r'(\s*)Q(\d+)\s+(.*)$')


def block(text):
    """[(number, the rest of the line)] of the Answers blocks of a file, wrapped lines joined"""
    out, inside, deep = [], False, 0
    for raw in text.split('\n'):
        if HEAD.match(raw):
            inside, deep = True, None
            continue
        if not inside:
            continue
        if not raw.lstrip().startswith('#') or not raw.strip(' #'):
            inside = False
            continue
        said = raw.lstrip()[1:]
        if m := LINE.match(said):
            out.append([int(m[2]), m[3]])
            deep = len(m[1])
        elif deep is not None and len(said) - len(said.lstrip()) > deep:
            out[-1][1] += ' ' + said.strip()
        else:
            raise SpecError(f'in the Answers block: "{said.strip()}" is no question (Q1 the question | the answer | where)')
    return out


def state(answer):
    low = answer.lower()
    return 'open' if low in ('', 'open') else 'assumed' if low.startswith('assumed') else 'answered'


def states(text):
    """how each question of a spec stands: open, assumed or answered"""
    return [state((line.split(' | ') + [''])[1].strip('| ')) for _, line in block(text)]


def statements(spec):
    """{name: what it says} of all that an answer can point to; `asks`: the ones a person should have been asked about"""
    names, asks = {}, {}
    for r in spec.rules:
        if 'tmpl' not in r:
            names[r['id']] = f'{r["kind"]} {r.get("cmd")} {r.get("reason")} {r["text"]} {r.get("rank")}'
            if r['kind'] == 'reject':                      # what a command does is said by its name
                asks[r['id']] = f'{r["cmd"]} is refused: {r["reason"]}'
    for kind in ('invariants', 'promises', 'axioms', 'undone'):
        for x in getattr(spec, kind):
            names[x['id']] = asks[x['id']] = x['text']
    for n, d in spec.settings.items():
        names[n] = str(d)
        asks[n] = 'a setting'
    for n in spec.list_settings:                           # who is in it is not compared: `old` and `new` both just have it
        names[n], asks[n] = 'a list', 'a setting'
    for n, d in spec.commands.items():
        names[n] = asks[n] = 'a command'
    for q in spec.queries:
        n = re.split(r'\W', q, maxsplit=1)[0]
        names[n] = asks[n] = 'a query'
    for t, d in spec.terms.items():
        names[t] = d['def']
        names.update({f'{t}.{f}': str(v) for f, v in d['fields'].items()})
    return names, asks


def answers(old, new, text, path=None):
    """{'questions': [{'q', 'question', 'answer', 'state', 'where'}], 'wrong': [line], 'unasked': [{'name', 'says'}]};
    `old`: the spec before the story, or None"""
    names, asks = statements(fllc.whole(new, path))
    before = statements(fllc.whole(old, path))[0] if old else {}
    gone = set(before) - set(names)
    out, wrong, seen, used = [], [], set(), set()
    for n, line in block(text):
        parts = [p.strip() for p in line.split(' | ')] if ' | ' in line else [line]
        parts = [p.strip('| ') for p in parts]
        if n in seen:
            wrong.append(f'Q{n} is there twice')
        seen.add(n)
        if len(parts) > 3:
            wrong.append(f'Q{n} has {len(parts)} parts, not three (the question | the answer | where)')
            continue
        ask, answer, where = parts + [''] * (3 - len(parts))
        how = state(answer)
        places = [w for w in re.split(r'[,\s]+', where) if w]
        for w in places:
            if w not in names and w not in gone:
                wrong.append(f'Q{n} points to {w}, and the spec has no such thing')
        if how != 'open':
            used.update(places)
            if not places:
                wrong.append(f'Q{n} has an answer that no statement says: give it one (a rule, a setting, a word, or else an axiom)')
        out.append({'q': n, 'question': ask, 'answer': answer, 'state': how, 'where': places})
    if not out:
        wrong.append('there is no Answers block with a question in it')
    if seen and (missing := sorted(set(range(1, max(seen) + 1)) - seen)):
        wrong.append(f'missing: {", ".join(f"Q{n}" for n in missing)} (a question that was asked stays, also when it no longer matters)')
    unasked = [{'name': n, 'says': says} for n, says in asks.items() if n not in used and before.get(n) != names[n]]
    return {'questions': out, 'wrong': wrong, 'unasked': unasked}


def main():
    args = [a for a in sys.argv[1:] if a != '--json']
    if not args or args[0].startswith('-'):
        ends.usage(__doc__)
    try:
        with open(args[-1], encoding='utf-8') as f:
            text = f.read()
        if len(args) == 1:
            old, new, path = None, fllc.read_spec(args[0]), args[0]
        else:
            old, new, path, _ = st.versions(args)
        got = answers(old, new, text, path)
    except (OSError, UnicodeDecodeError, increments.IncError, SpecError) as e:
        ends.stop(e)
    waits = [q for q in got['questions'] if q['state'] == 'open']
    chosen = [q for q in got['questions'] if q['state'] == 'assumed']
    if '--json' in sys.argv:
        print(json.dumps(got, indent=1, ensure_ascii=False))
    else:
        for w in got['wrong']:
            print(f'✗ {w}')
        for q in waits:
            print(f'? Q{q["q"]} is open: {q["question"]}')
        for q in chosen:
            print(f'· Q{q["q"]} was not answered by a person: {q["question"]} {q["answer"]}')
        if got['unasked']:
            print('No question led to these. Tell the person, or ask:')
            for u in got['unasked']:
                print(f'  {u["name"]}: {u["says"]}')
        print(f'= {len(got["questions"])} questions: {len(got["questions"]) - len(waits) - len(chosen)} answered, {len(chosen)} assumed, '
              f'{len(waits)} open; {len(got["wrong"])} wrong')
    sys.exit(1 if got['wrong'] or waits else 0)


if __name__ == '__main__':
    main()
