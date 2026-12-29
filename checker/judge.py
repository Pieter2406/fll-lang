#!/usr/bin/env python3
"""The LLM judge for FLL axioms (Q9, Q10): "spec satisfies axiom?".

  python3 judge.py prompt spec.fll OUTDIR   -> writes OUTDIR/<context>.prompt.txt for the judge model
  python3 judge.py record spec.fll VERDICTS.json JUDGE_MODEL AUTHOR_MODEL
                                            -> validates the judge's answers and writes spec.verdicts.json

The checker side is strict, so one judge is enough to rely on (Q10):
  - the judge model must differ from the author model, else every verdict is refused;
  - every citation must name a real statement id of the spec; a verdict without a valid citation is cannot_tell;
  - only satisfied counts as evidence "judged"; violated and cannot_tell go to a person.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fllc import Spec, read_spec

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
A verdict without citations is discarded. Be strict: "satisfied" needs a reason in the spec, not hope.

Answer ONLY with JSON: {"verdicts": [{"axiom": "<id>", "answer": "satisfied|violated|cannot_tell",
"citations": ["<id>", ...], "reason": "<at most 2 sentences>", "case": "<a concrete case when violated>"}]}

AXIOMS TO JUDGE: {axioms}

THE SPEC:
{spec}
"""

def ids_of(spec):
    ids = {r['id'] for r in spec.rules + spec.undone} | {x['id'] for x in spec.invariants + spec.promises + spec.axioms}
    ids |= set(spec.settings) | set(spec.list_settings) | set(spec.commands) | set(spec.terms)
    ids |= {re.match(r'(\w+)', q).group(1) for q in spec.queries}
    ids |= {a['id'] for a in spec.inherited if a.get('kind') != 'build'}
    return ids

def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    mode, path = sys.argv[1], sys.argv[2]
    text = read_spec(path)
    spec = Spec(text, path)
    if mode == 'prompt':
        out = sys.argv[3]
        os.makedirs(out, exist_ok=True)
        dst = os.path.join(out, f'{spec.context}.prompt.txt')
        inh = ''.join(f'\n  {a["id"]} {a["rank"]} {a["text"]}' for a in spec.inherited if a.get('kind') != 'build')
        body = text + (f'\n\n# Obligations this context inherits (judge them like its own axioms):{inh}\n' if inh else '')
        open(dst, 'w').write(PROMPT.replace('{form}', FORM).replace('{axioms}', ', '.join(a['id'] for a in spec.axioms)).replace('{spec}', body))
        print(dst)
        return
    answers = json.load(open(sys.argv[3]))['verdicts']
    judge, author = sys.argv[4], sys.argv[5]
    ids, ledger = ids_of(spec), []
    for a in spec.axioms:
        v = next((x for x in answers if x.get('axiom') == a['id']), None)
        rec = {'axiom': a['id'], 'rank': a['rank'], 'judge_model': judge, 'author_model': author}
        if judge == author:
            rec.update(answer='refused', why='judge model = author model (Q10)')
        elif v is None:
            rec.update(answer='cannot_tell', why='the judge gave no verdict')
        else:
            cites = [c for c in v.get('citations', []) if c in ids]
            bad = [c for c in v.get('citations', []) if c not in ids]
            ans = v.get('answer')
            if ans not in ('satisfied', 'violated', 'cannot_tell'):
                ans = 'cannot_tell'
            if not cites:
                ans, why = 'cannot_tell', 'no valid citation'
            else:
                why = v.get('reason', '')
            rec.update(answer=ans, citations=cites, unknown_citations=bad, why=why, case=v.get('case', ''))
        ledger.append(rec)
    dst = re.sub(r'\.fll$', '.verdicts.json', path)
    json.dump(ledger, open(dst, 'w'), indent=1, ensure_ascii=False)
    from increments import pin_verdicts              # stored judgments: valid while what they judged is unchanged
    ledger = pin_verdicts(path)
    for r in ledger:
        print(f'{r["axiom"]:4s} {r["answer"]:12s} {", ".join(r.get("citations", []))}  {r.get("why", "")[:120]}')

if __name__ == '__main__':
    main()
