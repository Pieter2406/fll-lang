#!/usr/bin/env python3
"""Who judges the rules in plain words (axioms), which nothing can prove (Q9, Q10)? An AI that did not write the spec, or a person. `fll judge`.

  python3 judge.py app.fll [-o question.txt] [--all]                       the question for the AI, about what nobody judged yet or what changed since
  python3 judge.py app.fll answer.json --judge MODEL --author MODEL        checks its answer and keeps it in app.verdicts.json. MODEL: which AI judged, and which wrote the spec
  python3 judge.py app.fll --decide X1 yes|no "why" --by NAME              what a person decides, also about what the AI could not tell

--all: also what has a judgment that still holds. `-` for answer.json reads what another command gives: fll judge app.fll | my-ai | fll judge app.fll - --judge … --author …
It is strict, so that one judge is enough (F31):
  - the answer is about the spec as it is now, and the judge is not the AI that wrote it. Else nothing is kept;
  - each ground names a rule, word, setting or query of the spec, and no other rule in plain words. Without one the judge cannot tell;
  - a judgment counts until what it is about changes, or a rule, word or action comes or goes. Then it is asked again, also what a person decided. For a mandatory or integrity rule that person stands in fll-owners.txt.
It ends with 0 when all that was judged is satisfied, 1 when a person has to look, 2 when nothing was kept.
"""
import contextlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ends
from core.whole import alone, page, put
from diffs.doc import spec_hash
from diffs.judgments import doc_of, fact_current, pinned
from diffs.owners import FILE, STRONG, owners_of
from fllc import Spec, SpecError, grammar, read_spec

FORM = """under each command its rules, each ending with its id and rank between brackets (no rank is
functional): `requires <what must hold> [if <when it counts>] else <reason>` rejects the command with that reason when
it does not hold, `refuses <what may not be> as <reason>` rejects it when that is the case, `then <effects>` says what is
true after an accepted command; `new Stay id` and `known dock` in a command's inputs reject a known id and an unknown
thing"""
PROMPT = """You are the judge of an FLL specification. FLL is controlled English: {form}, invariants, promises, axioms and queries over a glossary.
Anything the spec does not state is free for the builder.
An empty optional value equals nothing (`a = b` is false, `a ≠ b` true) and every other test on it is false,
except `is none`, `is given` and `is empty`.

For EACH axiom below decide whether THE WHOLE SPEC satisfies it:
- "satisfied": every behaviour the spec allows respects the axiom;
- "violated": the spec allows (or requires) a behaviour that breaks it; give a concrete case;
- "cannot_tell": the spec leaves it open (the builder could go either way) or you are unsure.
Cite the ids of the statements (rules, invariants, queries are cited by name, settings by name) you rely on.
A verdict without citations, or that cites only axioms, is discarded. Be strict: "satisfied" needs a reason in the spec, not hope.

Answer ONLY with JSON: {"spec": "{mark}", "verdicts": [{"axiom": "<id>", "answer": "satisfied|violated|cannot_tell",
"citations": ["<id>", ...], "reason": "<at most 2 sentences>", "case": "<a concrete case when violated>"}]}

AXIOMS TO JUDGE: {axioms}

THE SPEC:
{spec}
"""
ANSWERS, VALUES, FLAGS = ('satisfied', 'violated', 'cannot_tell'), ('-o', '--judge', '--author', '--by'), ('--all', '--decide')


class No(Exception):
    """nothing is kept, and why"""


class Judged:
    """a spec with the judgments beside it"""
    def __init__(self, path):
        self.path, self.beside = path, re.sub(r'\.fll$', '.verdicts.json', path)
        if self.beside == path:
            raise No(f'{path} is no .fll file')
        with open(path, encoding='utf-8') as f:
            if grammar.check(f.read()):
                raise No(f'{path} is not written as FLL everywhere, so nobody can judge it yet: fll check {path}')
        self.text = read_spec(path)
        self.spec = Spec(self.text, path)
        self.doc = doc_of(self.text, self.spec)
        self.axioms, self.old, self.was = {a['id']: a for a in self.spec.axioms}, [], None
        if os.path.exists(self.beside):
            with open(self.beside, encoding='utf-8') as f:
                self.was = f.read()
            try:
                self.old = json.loads(self.was)
                self.now = {v['axiom']: v for v in self.old if fact_current(v, self.doc)}
            except (ValueError, TypeError, KeyError, AttributeError):
                raise No(f'{self.beside} is damaged. Take it back from git, or remove it and judge all again')
        else:
            self.now = {}

    def open(self, every=False):
        """the axioms that an AI is asked about. What it found not satisfied it is asked again after any change, for that may have mended it"""
        now = mark(self)
        again = lambda v: not v.get('person') and (every or v['answer'] != 'satisfied' and v.get('spec') != now)
        return [a for a in self.axioms if a not in self.now or again(self.now[a])]

    def ids(self):
        s = self.spec
        out = {r['id'] for r in s.rules + s.undone} | {x['id'] for x in s.invariants + s.promises + s.axioms}
        return out | {*s.settings, *s.list_settings, *s.commands, *s.terms} | {re.match(r'(\w+)', q).group(1) for q in s.queries}

    def keep(self, new):
        """puts these judgments beside the spec, each pinned to the text that it is about; the others stay as they are"""
        for v in new:
            about = self.axioms[v['axiom']].get('about') or []
            pinned(v, self.doc, [v['axiom'], *about, *(v['citations'] if set(v['citations']) - {v['axiom']} else sorted(self.ids()))])
            v['spec'] = mark(self)
        fresh = {v['axiom']: v for v in new}
        out = [fresh.pop(v['axiom'], v) for v in self.old if v['axiom'] in self.axioms] + list(fresh.values())
        put({self.beside: json.dumps(out, indent=1, ensure_ascii=False)}, unless=(self.beside, self.was) if self.was is not None else None)


def mark(j):
    """which text a question is about, with what other specs hand down to it"""
    return spec_hash(j.text + ''.join(f'\n{i} {text}' for i, text in sorted(j.doc.inherited.items())))


def question(j, every):
    inherited = ''.join(f'\n  {a["id"]} {a["rank"]} {a["text"]}' for a in j.spec.inherited if a.get('kind') != 'build')
    body = j.text + (f'\n\n# Obligations this context inherits (judge them like its own axioms):{inherited}\n' if inherited else '')
    said = {'form': FORM, 'mark': mark(j), 'axioms': ', '.join(j.open(every)), 'spec': body}
    return re.sub(r'\{(form|mark|axioms|spec)\}', lambda m: said[m[1]], PROMPT)


def read_answer(path):
    """what the AI gave back, or None when nothing came; words around the JSON do not matter"""
    if path == '-':
        text = sys.stdin.read()
    else:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    if path == '-' and not text.strip():
        return None
    for m in re.finditer(r'\{', text):
        try:
            got = json.JSONDecoder().raw_decode(text[m.start():])[0]
        except (ValueError, RecursionError):
            continue
        if 'verdicts' in got:
            if isinstance(got['verdicts'], list) and all(isinstance(v, dict) for v in got['verdicts']):
                return got
            break
    raise No(f'{"what came in" if path == "-" else path} is not the JSON that the question asks for')


def weigh(v, ids, axioms):
    """(answer, its grounds, the grounds that are not there, why)"""
    given = v.get('citations') if isinstance(v.get('citations'), list) else []
    cites = list(dict.fromkeys(c for c in given if isinstance(c, str) and c in ids))
    unknown, why = [c for c in given if c not in cites], str(v.get('reason') or '')
    if v.get('answer') not in ANSWERS:
        return 'cannot_tell', cites, unknown, 'the judge gave no answer that it may give'
    if not set(cites) - axioms:
        return 'cannot_tell', cites, unknown, f'the judge says {v["answer"].replace("_", " ")}, without a rule of the spec as its ground' + f'. {why}' * bool(why)
    return v['answer'], cites, unknown, why


def record(j, got, judge, author, every):
    """([judgments to keep], [what else to say])"""
    if judge.strip().lower() == author.strip().lower():
        raise No(f'{judge} wrote the spec, so it may not judge it. Ask another AI, or a person')
    if not got:
        raise No('no answer came in')
    if got.get('spec') != mark(j):
        raise No(f'this answer is about another text of {j.path} than the one that is there now. Ask again: fll judge {j.path}')
    ids, wanted, new, said = j.ids(), j.open(every), {}, []
    for v in got['verdicts']:
        name = v.get('axiom')
        if not isinstance(name, str) or name not in j.axioms:
            said.append(f'{name}: the spec has no such rule in plain words, so that answer is passed over')
        elif name in new:
            raise No(f'the answer judges {name} twice')
        elif name not in wanted:
            said.append(f'{name}: ' + (f'{j.now[name]["judge_model"]} decided it, and that stays' if j.now[name].get('person') else 'has a judgment that still holds, so that stays. --all replaces it'))
        else:
            answer, cites, unknown, why = weigh(v, ids, set(j.axioms))
            new[name] = {'axiom': name, 'rank': j.axioms[name]['rank'], 'judge_model': judge, 'author_model': author, 'answer': answer, 'citations': cites,
                         'unknown_citations': unknown, 'why': why, 'case': str(v.get('case') or '')}
    return list(new.values()), said + [f'{a}: the answer does not speak of it, so it is still open' for a in wanted if a not in new]


def decide(j, name, answer, why, by):
    """what a person says of one axiom. It rests on what the AI named as its grounds, and without an AI on the whole spec"""
    if name not in j.axioms:
        raise No(f'{j.path} has no rule in plain words that is called {name}. It has {", ".join(j.axioms) or "none"}')
    if answer not in ('yes', 'no') or not why.strip() or not by.strip():
        raise No('say yes (the spec keeps to it) or no, then why, and --by with the name of who decided it')
    rank, owners = j.axioms[name]['rank'], owners_of(j.path)
    if rank in STRONG and by not in owners:
        raise No(f'{name} is {rank}, so an owner decides it: {", ".join(owners) or f"nobody yet, for there is no {FILE}"}')
    before = next((v for v in j.old if v['axiom'] == name), {})
    ids = j.ids()
    return {'axiom': name, 'rank': rank, 'judge_model': by, 'person': True, 'answer': 'satisfied' if answer == 'yes' else 'violated',
            'citations': [c for c in before.get('citations') or [] if c in ids], 'why': why}


def typed(argv):
    """(the options, the rest)"""
    opt, rest, argv = {}, [], list(argv)
    while argv:
        a = argv.pop(0)
        if a in VALUES:
            if not argv:
                raise No(f'behind {a} a word is missing')
            opt[a] = argv.pop(0)
        elif a in FLAGS:
            opt[a] = True
        elif a.startswith('-') and a != '-':
            raise No(f'judge does not know {a}')
        else:
            rest.append(a)
    return opt, rest


def tell(new, said, j, kept=True):
    """what was judged, each on a line, and what a person does next"""
    icon = {'satisfied': '✓', 'violated': '✗', 'cannot_tell': '!'}
    for v in new:
        what = {'satisfied': 'the spec keeps to it', 'violated': 'the spec does not keep to it', 'cannot_tell': 'the judge cannot tell, so a person decides'}[v['answer']]
        print(f'{icon[v["answer"]]} {v["axiom"]}: {what}. {v.get("case") if v["answer"] == "violated" and v.get("case") else v["why"]}'.rstrip())
    for x in said:
        print(f'· {x}')
    if not kept:
        return
    if new:
        print(f'\nKept in {j.beside}. Then: fll check {j.path}')
    if any(v['answer'] == 'cannot_tell' for v in new):
        print(f'A person decides with: fll judge {j.path} --decide <name> yes|no "why" --by <who decided it>')


def nothing_to_ask(j):
    """all is judged: is it right as well? Not on the output, where an AI would read it as a question"""
    wrong = [v for a, v in j.now.items() if a in j.axioms and v['answer'] != 'satisfied']
    with contextlib.redirect_stdout(sys.stderr):
        if not wrong:
            print(f'✓ {j.path}: ' + ('the spec keeps to every rule in plain words, by judgments that still hold' if j.axioms else 'it has no rules in plain words, so there is nothing to judge'))
            return 0
        print(f'{j.path}: nothing new to ask an AI, and this is still open')
        tell(wrong, [], j, kept=False)
        print(f'Change the spec, or write down what a person decides: fll judge {j.path} --decide <name> yes|no "why" --by <who decided it>')
    return 1


def main(argv):
    try:
        opt, rest = typed(argv)
        shape = (len(rest), *sorted(set(opt) - {'--all'}))
        if shape in ((1,), (1, '-o')):
            j = Judged(rest[0])
            if not j.open('--all' in opt):
                return nothing_to_ask(j)
            text = question(j, '--all' in opt)
            if '-o' not in opt:
                print(text)
                return 0
            page(opt['-o'], text)
            print(f'{opt["-o"]}: the question, about {", ".join(j.open("--all" in opt))}. Give it to an AI that did not write the spec, and its answer to:'
                  f'\n  fll judge {rest[0]} answer.json --judge <that AI> --author <the AI that wrote the spec>')
            return 0
        if shape == (2, '--author', '--judge'):
            got = read_answer(rest[1])
            with alone(rest[0]):
                j = Judged(rest[0])
                if not got and not j.open('--all' in opt):
                    return nothing_to_ask(j)
                new, said = record(j, got, opt['--judge'], opt['--author'], '--all' in opt)
                if new:
                    j.keep(new)
        elif shape == (4, '--by', '--decide'):
            with alone(rest[0]):
                j = Judged(rest[0])
                new, said = [decide(j, *rest[1:], opt['--by'])], []
                j.keep(new)
        else:
            ends.usage(__doc__)
    except (No, SpecError) as e:
        ends.cannot(f'{e}. Nothing was kept')
    tell(new, said, j)
    return 1 if any(v['answer'] != 'satisfied' for v in new) or any('still open' in x for x in said) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
