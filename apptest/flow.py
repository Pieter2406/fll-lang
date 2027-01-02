#!/usr/bin/env python3
"""Each spec is right by itself. Are they right together, when one acts on what another one sends?

  python3 apptest/flow.py pay.flow.json [--between N] [--minutes N] [--json]
  python3 apptest/flow.py --start Payments.request accounts.fll payments.fll [-o pay.flow.json]     the start of such a file, to finish

A flow is a small file beside the specs. It says what is there, what sets it off, who acts on which event, and what must be so once nothing is under way any more:

  {"specs": ["accounts.fll", "payments.fll"],
   "given": {"Accounts": {"Account": {"A": {"holder": "eve", "balance": 4000, "overdraft": 0, "status": "open"}, "B": {"holder": "dan", "balance": 0, "overdraft": 0, "status": "open"}},
                          "Entry": {"first": {"account": "A", "amount": 4000}}}},
   "start": {"do": "Payments.request", "by": "eve", "with": {"id": "p1", "source": "A", "target": "B", "amount": 4000}},
   "reacts": [{"on": "Payments.payment.approved", "do": "Accounts.transfer",
               "with": {"id": "new move", "source": "event.source", "target": "event.target", "amount": "event.amount"},
               "if refused": {"duplicate_entry": "done", "else": {"do": "Payments.fail", "with": {"payment": "start.id", "why": "reason"}}}}],
   "at the end": [{"same": {"Accounts": "Account.balance"}}, {"Payments": "no Payment p: p.status is approved"}]}

- `start` may be a list: several at once, for example two payments from one account.
- `on` is an event that a spec sends, or an action of it, for one that calls the other directly and goes on with the answer. It carries what that action was sent.
- In `with`: `event.x` is what the event carries, `start.x` what the start was sent, `reason` why it was refused, and `new move` a name that belongs to this start.
  Anything else is the value itself.
- `if refused` is one answer for every reason, or one for each and `else` for the rest: another action, "again" (it is tried later) or "done" (nothing more is needed).
- `at the end` holds sentences as under `invariants`, each in one spec; and `same`: this together is as much as before, over as many specs as you name.
  What somebody else changes in it themselves, such as money that they put in, is right.
- `by` says who acts. `settings`, `lists` and `functions` are written as {"Accounts.clerks": ["clerk"]}; without them the spec's own values hold. `now` is a date with a time.
- `others`: what other people may do meanwhile, each {"do": "Accounts.close"} or with `by` and `with`. Without it every action is tried that is not one of the flow itself.

It tries every order of the messages, and lets something come in between: what somebody else does, or a message that comes a second time. First nothing in between, then
one thing, then two (`--between`). What it finds is played by the rules of the specs. That it finds nothing is no proof: a few things, a few steps, time stands still, no message
is lost for good, and each spec sees the newest of what it reads in another one.
It ends with 0 (nothing found), 1 (something goes wrong) or 2 (the flow cannot be read or played).
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'checker')]
import cause, joined
from bug import shown_value
from core import ends, patience
from core.hints import meant
from core.texts import low, says
from rulebook import beside

END = '.flow.json'
LIMITS = 'This is tried, not proved: with the few things of this file, while time stands still, no message is lost for good and each spec sees the newest of the other.'
AT_THE_END = 'say here, as under invariants, what must be so when nothing is under way any more'


class Flow(joined.Flow):
    """a flow, told in plain words"""
    def asked(self, what, skip=()):
        s, cmd, inputs = what
        types = s.types(cmd)
        return ', '.join(f'{low(n)} {shown_value(v, types[n])}' for n, v in inputs.items() if v is not None)

    def step(self, n, x):
        s, cmd, _ = x['what']
        sent = self.asked(x['what'])
        does = f'“{low(cmd)}” in {s.name}' + f' ({sent})' * bool(sent)
        head = f'Meanwhile {x["by"]} does {does}.' if x.get('between') else f'{x["by"]} does {does}.' if 'by' in x else f'On {x["on"]}: {does}.'
        out = [f'  {n}. {head}']
        if x['refused']:
            out.append(f'     {s.name} refuses it: {says([low(w) for w in x["refused"]])}. ' + {
                'done': 'Nothing more is needed then.', 'again': 'It is tried again later.', 'follows': 'What the flow says for that comes next.'}.get(x.get('then'), 'The flow does not say what happens then.'))
        return out + ['     The same message is under way a second time.'] * bool(x.get('twice'))

    @staticmethod
    def words(text):
        m = re.fullmatch(r'sum of x\.(\w+) over \((\w+) x: x\.\1 = x\.\1\)', text)
        return f'{m[2]}.{m[1]}' if m else text

    def not_so(self, w):
        kind, parts, now, was = w
        if kind == 'holds':
            return f'  - In {parts[0][0].name} this does not hold: {parts[0][1]}'
        return f'  - {" and ".join(f"{self.words(t)} of {s.name}" for s, t in parts)} together: {now}, and it must be {was}'

    def advice(self, steps):
        """what helps, by what stands in the steps"""
        lost = next((x for x in reversed(steps) if x['refused'] and 'on' in x and not x.get('then')), None)
        one = 'or let one action in one spec do both steps: what one action does is done whole or not at all'
        if lost:
            s, cmd, _ = lost['what']
            return f'Then: say with `if refused` what happens when {s.name}.{cmd} is refused as {says(lost["refused"])}, {one}.'
        if any(x.get('twice') for x in steps):
            return 'Then: let the action refuse what it did before, for example by a name that exists already, and call that refusal "done".'
        if meanwhile := next((x for x in steps if x.get('between')), None):
            s, cmd, _ = meanwhile['what']
            return f'Then: let {s.name}.{cmd} be refused while this is under way, {one}. Or is this outcome fine? Then let `at the end` allow it, or leave that action out of `others`.'
        return 'Then: it goes wrong without anybody in between, so a step is missing in `reacts`, or `at the end` asks for something else than these specs do.'

    def tell(self, r):
        between = lambda n: {0: 'with nothing in between', 1: 'with one thing in between'}.get(n, f'with up to {n} things in between')
        if r.wrong:
            return '\n'.join([f'✗ {self.name}: each spec keeps its own rules, and together it goes wrong.', '',
                              *(l for n, x in enumerate(r.steps, 1) for l in self.step(n, x)), '',
                              'Nothing is under way any more, and this is not right:', *map(self.not_so, r.wrong), '', self.advice(r.steps)])
        out = [f'✓ {self.name}: no order was found in which it goes wrong.'] if r.whole else [f'? {self.name}: nothing wrong was found, but not everything was tried.']
        done = r.deep if r.whole else r.deep - 1
        out += [f'  Tried: {r.looked} situations, ' + (f'{between(done)}' if done >= 0 else 'and not even every order with nothing in between') + (
            '' if done < 1 else ': what somebody else does, or a message that comes twice') + f'. {r.ends} times all was done, and right.']
        out += ['', 'To look at:'] * bool(r.silent or r.never or r.skipped)
        out += [f'  - The flow does not say what happens when this is refused ({says([low(w) for w in why])}), {where}. It did happen, and all was right at the end.' for where, why in r.silent.items()]
        out += [f'  - This never came to pass, so nothing is known of it: {where}.' for where in r.never] + [f'  - {x}.' for x in r.skipped]
        return '\n'.join([*out, '', LIMITS])

    def data(self, r):
        step = lambda x: {'do': f'{x["what"][0].name}.{x["what"][1]}', 'with': x['what'][2], **{k: x[k] for k in ('by', 'on', 'refused', 'between', 'twice') if x.get(k)}}
        wrong = [{'what': kind, 'in': {s.name: self.words(t) for s, t in parts}, **({'is': now, 'must be': was} if kind == 'same' else {})} for kind, parts, now, was in r.wrong]
        return {'flow': self.name, 'is': 'wrong' if r.wrong else 'nothing found' if r.whole else 'not all tried', 'steps': [step(x) for x in r.steps], 'wrong': wrong,
                'looked': r.looked, 'between': r.deep if r.whole else r.deep - 1, 'nobody answers': r.silent, 'never': r.never, 'not tried': r.skipped}


def look(path):
    """for `fll ci`: [what there is to say] of a flow"""
    said = lambda kind, text: [{'kind': kind, 'code': 'FLOW', 'line': None, 'says': text}]
    try:
        f = Flow(path)
        r = f.play()
    except (joined.Unread, json.JSONDecodeError, OSError, UnicodeDecodeError) as e:
        return said('to mend', str(e))
    if r.wrong:
        return said('to mend', f'together it goes wrong after {len(r.steps)} steps: {"; ".join(f.not_so(w).strip(" -") for w in r.wrong)}. All steps: fll flow {path}')
    return [] if r.whole else said('not known', 'nothing wrong was found, but not everything was tried')


# ---------------------------------------------------------------- the start of a file

def first(start, paths, to):
    """a flow to finish: what the specs and the relations beside them tell of it"""
    specs = {s.name: s for s in map(joined.Spec, paths)}
    ctx = next((c for c in sorted(specs, key=len, reverse=True) if start.startswith(c + '.')), None)
    if not ctx or start[len(ctx) + 1:] not in specs[ctx].s.commands:
        every = [f'{c}.{cmd}' for c, s in specs.items() for cmd in s.s.commands]
        raise joined.Unread(f'--start takes the action that sets it off, as Context.action; there is no {start}{meant(start, every, many=40)}')
    s, cmd = specs[ctx], start[len(ctx) + 1:]
    case = cause.start(s.ch, cmd)
    given = {c: {} for c in specs}
    for T, its in case['given'].items():
        owner = s.s.terms[T].get('from') or ctx
        if owner in given and its:
            given[owner][T] = its
    given = {c: kinds for c, kinds in given.items() if kinds}
    reacts = [r for other in specs.values() for r in reactions(other, specs, s, cmd)]
    folder = os.path.dirname(os.path.abspath(to or paths[0]))
    lists = {f'{ctx}.{n}': v for n, v in case.get('lists', {}).items()}
    return {'specs': [os.path.relpath(p, folder).replace(os.sep, '/') for p in paths], **({'lists': lists} if lists else {}), 'given': given,
            'start': {'do': start, 'by': case['actor'], 'with': case['when']['inputs']}, 'reacts': reacts, 'at the end': [{ctx: AT_THE_END}]}


def bare(v):
    """{"ref": name} as just the name"""
    if isinstance(v, dict):
        return v['ref'] if set(v) == {'ref'} else {k: bare(x) for k, x in v.items()}
    return [bare(x) for x in v] if isinstance(v, list) else v


def reactions(s, specs, begins, cmd):
    """what the relations beside a spec say that it does on an event, with the inputs that go by the same name"""
    path, out, sent = beside.path_of(s.path), [], begins.types(cmd)
    for r in beside.load(path)['relations'] if os.path.exists(path) else []:
        ctx, _, by = r['to'].rpartition('.')
        if r['kind'] != 'reacts to' or r['from'] not in s.s.commands or ctx not in specs:
            continue
        for event, carries in sorted({e: a for x in specs[ctx].s.rules if x['cmd'] == by for e, a in specs[ctx].sends(x)}.items()):
            kind, made = s.types(r['from']), (sent.get('id') or {}).get('T')
            value = lambda n: 'start.id' if n != 'id' and n not in carries and made and kind[n].get('T') == made else 'new ' + low(r['from']).replace(' ', '-') if n == 'id' else f'event.{n}' if n in carries else f'start.{n}' if n in sent else '?'
            one = {'on': f'{ctx}.{event}', 'do': f'{s.name}.{r["from"]}', 'with': {n: value(n) for n in s.types(r['from'])}}
            if one not in out:
                out.append(one)
    return out


def main(args):
    take = lambda o: (args.pop(args.index(o) + 1), args.remove(o))[0] if o in args[:-1] else None
    try:
        args = patience.taken(list(args))
    except ValueError as e:
        ends.cannot(e)
    start, to, deep, data = take('--start'), take('-o'), take('--between'), '--json' in args
    args = [a for a in args if a != '--json']
    if not args or any(a.startswith('-') for a in args) or not start and (len(args) > 1 or to) or deep is not None and not deep.isdigit():
        ends.usage(__doc__)
    try:
        if start:
            text = json.dumps(bare(first(start, args, to)), indent=1, ensure_ascii=False)
            if to:
                with open(to, 'x', encoding='utf-8') as f:     # one that is there stays as it is
                    f.write(text + '\n')
            print(text if not to else f'{to} is there. Finish it: who acts on which event (`reacts`) and what must be so `at the end`. Then: fll flow {to}')
            return 0
        f = Flow(args[0])
        r = f.play(2 if deep is None else int(deep))
        print(json.dumps(f.data(r), indent=1, ensure_ascii=False) if data else f.tell(r))
        return 1 if r.wrong else 0
    except json.JSONDecodeError as e:
        print(f'✗ {args[0]} is no JSON: {e}', file=sys.stderr)
    except (joined.Unread, beside.Ask) as e:
        print(f'✗ {e}', file=sys.stderr)
    except (OSError, UnicodeDecodeError) as e:
        ends.stop(e)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
