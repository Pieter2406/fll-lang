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
from core import effort, ends, proved
from core.hints import told
from reader import SpecError
from core.checker import Checker
from core.lacking import Lacking
from core.plain import not_proved
from core.spec import Spec
# what other tools take from here, besides check_text, Checker and Spec; what they change (OTHERS, TEMPLATES) stands in core.contexts and core.spec
from core.contexts import find_context, link, read_spec     # noqa: F401
from core.spec import OLD_FORM, is_old, keep_order, whole                                      # noqa: F401
from core.expr import Expr                                                         # noqa: F401
from core.texts import SECTIONS, can_be_read, one_word, sent, shape_words, split_top, split_when, tokenize, top_find   # noqa: F401

uncomment = grammar.uncomment
file = reader.file


def check_text(text, keep=False, finite=None, light=False, path=None, without=(), lacking=False, known=False):
    """without: ids of invariants to leave out (same.py: what is proved without the help of these?). lacking: also look for a statement that is missing.
    known: what an earlier command proved of this spec will do (core/proved.py); then only the findings are there"""
    spec = Spec(text, path)
    kept, first = None if light or finite or keep else proved.place(spec, without), len(spec.findings)
    if known and kept and (found := proved.get(kept)):
        spec.findings += found
        return spec
    spec.invariants = [i for i in spec.invariants if i['id'] not in without]
    ch = Checker(spec, finite, light)
    if lacking:
        ch.kept_for = {}, []
    before = effort.LATE[0]
    ch.run()
    spec.lacking = Lacking(ch).look() if lacking and ch.kept_for[1] else {}      # where a guarantee needs one more: core/lacking.py
    if late := effort.LATE[0] - before:
        spec.f('warn', 'C0', f'the solver could not decide {late} question{"s" * (late > 1)}, for this computer was too slow: the same spec may get a better answer with less beside it')
    if kept:
        proved.put(kept, spec.findings[first:])
    return (spec, ch) if keep else spec


def judged(findings, verdicts, holds=lambda v: True, same=lambda v: True):
    """the findings with what the LLM judge said about each axiom in place of "to be judged". holds: is what was judged still the same text?
    same: are there still the same statements?"""
    said, out = {v['axiom']: v for v in verdicts}, []
    for level, code, msg in findings:
        m = re.match(r'([\w.]+) \(axiom', msg) if code == 'J1' else None
        v = said.get(m.group(1)) if m else None
        if v is None:
            out.append((level, code, msg))
        elif not same(v):
            out.append(('warn', 'J1', f'{m.group(1)}: rules, words or actions came or went since {v["judge_model"]} judged it, and it was not judged with those: judge it again'))
        elif not holds(v):
            out.append(('warn', 'J1', f'{m.group(1)}: what it is about changed since {v["judge_model"]} judged it, so that says nothing now: judge it again'))
        elif v['answer'] == 'satisfied':
            cites = ', '.join(v.get('citations') or [])
            out.append(('ok', 'J1', f'{m.group(1)} judged satisfied by {v["judge_model"]}' + f' (cites {cites})' * bool(cites)))
        elif v['answer'] == 'violated':
            out.append(('error', 'J1', f'{m.group(1)} ' + ('does not hold, says ' if v.get('person') else 'judged VIOLATED by ') + f'{v["judge_model"]}: {v.get("case") or v.get("why")}'))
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
        raise Unread(ends.said(e) if isinstance(e, OSError) else f'{path}: it is no text (or not saved as UTF-8)', 2)
    if re.search(r'^\s*increment\b', re.sub(r'(?m)^\s*#.*$', '', text)):
        raise Unread(f'{path} is a story, not a spec. A story goes behind its spec: fll gaps app.fll {os.path.basename(path)}, and so for fll unsaid and fll story', 2)
    wrong = grammar.check(text)                                # is it FLL at all? (grammar/fll.grammar)
    if wrong:
        raise Unread('not well-formed', 1, text, wrong)
    try:
        spec = check_text(text, path=path, lacking=True)
    except SpecError as e:
        raise Unread(str(e))
    verdicts = re.sub(r'\.fll$', '.verdicts.json', path)       # what the LLM judge said, kept next to the spec
    if os.path.exists(verdicts):
        from diffs.judgments import doc_of, fact_current, same_statements          # it reads specs with this file, so not at the top
        try:
            with open(verdicts, encoding='utf-8') as f:
                said = json.load(f)
            if not isinstance(said, list):
                raise TypeError('no list')
            doc = doc_of(link(text, path), spec)
            spec.findings = judged(spec.findings, said, lambda v: fact_current(v, doc), lambda v: same_statements(v, doc))
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            spec.f('error', 'J1', f'{os.path.basename(verdicts)} is damaged, so nobody knows what was judged ({type(e).__name__})')
    return text, spec


def main():
    proved.use()
    if len(sys.argv) != 2:
        ends.usage(__doc__)
    path = sys.argv[1]
    try:
        text, spec = prove(path)
    except Unread as e:
        if not e.wrong:
            print(f'✗ {e}', file=sys.stderr)
            return e.ends
        print(f'fllc: {path}')
        wrong = told(e.wrong, e.text)
        for n, c, m in wrong:
            print(f'  ✗ [SY] line {n}, column {c}: {m}\n         {e.text.split(chr(10))[n - 1].strip()}')
        print(f'  = {len(wrong)} syntax error{"s" * (len(wrong) != 1)}; nothing was proved (the syntax: fll guide grammar)')
        return 1
    return report(path, spec, text)


if __name__ == '__main__':
    sys.exit(main())
