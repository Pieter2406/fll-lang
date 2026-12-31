#!/usr/bin/env python3
"""fllc: the checker of FLL: structure, glossary words, and proofs with Z3. The work is done in core/ (see core/checker.py).

Usage: python3 fllc.py spec.fll            -> report on stdout, exit 1 when errors or failed proofs

First the syntax: a file that is not written as grammar/fll.grammar says gets its mistakes, each with its line, and nothing is proved.

Proofs (evidence class "proved", for ALL values of the settings):
  P0 every invariant holds at the start, when nothing exists yet
  P1 every command can be accepted, and its `then` rules never contradict each other
  P2 every reject rule can apply (no dead rules)
  P3 every invariant is kept by every accepted command (induction)
  P4 rank: an invariant only relies on rules of its own rank or higher (unsat core)
Structural: sections, ids, ranks, commands, templates, unless, words, fields set on creation, status values used.
Counts and sums are not added up: a proof knows what a command does to them (World.total, Checker.link).
Outside the core (reported, not failed): axioms are listed for the LLM judge (`satisfies`); promises are for Quint (not in this version).
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z3
import grammar, reader
from core.hints import told
from reader import SpecError
from core.checker import Checker
from core.plain import not_proved
from core.spec import Spec
# what other tools take from here, besides check_text, Checker and Spec; what they change (OTHERS, TEMPLATES) stands in core.contexts and core.spec
from core.contexts import find_context, link, read_spec     # noqa: F401
from core.spec import OLD_FORM, is_old, whole                                      # noqa: F401
from core.expr import Expr                                                         # noqa: F401
from core.texts import SECTIONS, can_be_read, one_word, sent, shape_words, split_top, split_when, tokenize, top_find   # noqa: F401

uncomment = grammar.uncomment
file = reader.file


def check_text(text, keep=False, finite=None, light=False, path=None, without=()):
    """without: ids of invariants to leave out (same.py: what is proved without the help of these?)"""
    spec = Spec(text, path)
    spec.invariants = [i for i in spec.invariants if i['id'] not in without]
    ch = Checker(spec, finite, light)
    ch.run()
    return (spec, ch) if keep else spec


def judged(findings, verdicts):
    """the findings with what the LLM judge said about each axiom in place of "to be judged" """
    said, out = {v['axiom']: v for v in verdicts}, []
    for level, code, msg in findings:
        m = re.match(r'([\w.]+) \(axiom', msg) if code == 'J1' else None
        v = said.get(m.group(1)) if m else None
        if v is None:
            out.append((level, code, msg))
        elif v['answer'] == 'satisfied':
            out.append(('ok', 'J1', f'{m.group(1)} judged satisfied by {v["judge_model"]} (cites {", ".join(v.get("citations", []))})'))
        elif v['answer'] == 'violated':
            out.append(('error', 'J1', f'{m.group(1)} judged VIOLATED by {v["judge_model"]}: {v.get("case") or v.get("why")}'))
        else:
            out.append(('warn', 'J1', f'{m.group(1)}: the judge cannot tell ({v.get("why", "")[:160]}); a person decides'))
    return out


def said_only(spec, text):
    """what the line with the numbers does not cover: sentences, and answers that no person gave"""
    import answers                                             # it reads specs with this file, so not at the top
    try:
        return not_proved(spec, answers.states(text))
    except SpecError:                                          # answers.py says what is wrong with the block
        return not_proved(spec, [])


def report(path, spec, text=''):
    icon = {'error': '✗', 'warn': '!', 'ok': '✓', 'info': '·'}                # in this order
    print(f'fllc: {path} (context {spec.context})')
    for level, code, msg in sorted(spec.findings, key=lambda x: list(icon).index(x[0])):
        print(f'  {icon[level]} [{code}] {msg}')
    n = {k: sum(1 for f in spec.findings if f[0] == k) for k in icon}
    if line := said_only(spec, text):
        print(f'  {line}')
    print(f'  = {n["ok"]} proved, {n["error"]} errors, {n["warn"]} warnings, {n["info"]} notes')
    return 1 if n['error'] else 0


class Unread(Exception):
    """a file that nothing can be proved of: what is wrong, and with what number the command ends. `wrong`: the lines that are no FLL"""
    def __init__(self, why, ends=1, text='', wrong=()):
        super().__init__(why)
        self.ends, self.text, self.wrong = ends, text, wrong


def prove(path):
    """(the text, the spec with what was found), or Unread"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Unread(f'{path} cannot be read: {getattr(e, "strerror", None) or "it is no text"}')
    if re.search(r'^\s*increment\b', re.sub(r'(?m)^\s*#.*$', '', text)):
        raise Unread(f'{path} is a story, not a spec. A story goes behind its spec: fll gaps app.fll {os.path.basename(path)}, and so for fll unsaid and fll story')
    wrong = grammar.check(text)                                # is it FLL at all? (grammar/fll.grammar)
    if wrong:
        raise Unread('not well-formed', 1, text, wrong)
    try:
        spec = check_text(text, path=path)
    except SpecError as e:
        raise Unread(str(e))
    except (z3.Z3Exception, KeyError, IndexError, AttributeError, TypeError, ValueError) as e:
        raise Unread(f'the checker could not read this spec ({type(e).__name__}: {e}); this is a fault in fllc, please report it', 2)
    verdicts = re.sub(r'\.fll$', '.verdicts.json', path)       # what the LLM judge said, kept next to the spec
    if os.path.exists(verdicts):
        with open(verdicts, encoding='utf-8') as f:
            spec.findings = judged(spec.findings, json.load(f))
    return text, spec


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    try:
        text, spec = prove(path)
    except Unread as e:
        if not e.wrong:
            print(f'ERROR {e}')
            return e.ends
        print(f'fllc: {path}')
        wrong = told(e.wrong, e.text)
        for n, c, m in wrong:
            print(f'  ✗ [SY] line {n}, column {c}: {m}\n         {e.text.split(chr(10))[n - 1].strip()}')
        print(f'  = {len(wrong)} syntax error{"s" * (len(wrong) != 1)}; nothing was proved (the syntax: grammar/fll.grammar)')
        return 1
    return report(path, spec, text)


if __name__ == '__main__':
    sys.exit(main())
