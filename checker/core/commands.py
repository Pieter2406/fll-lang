"""What is sent with a command, who may give it, and when its rules refuse it, as formulas."""
import z3
import reader
from reader import SpecError
from core.values import V
from core.expr import Expr
from core.spec import RANKS
from core.world import World


class Commands:
    """the first layer of the checker (fllc.Checker): the inputs and the conditions of each command"""
    def __init__(self, spec, finite=None, light=False):
        self.s, self.w = spec, World(spec, finite)
        self.light = light
        self.rank = {r: i for i, r in enumerate(RANKS)}
        self.inputs = {}
        self.cmd_rules = {}
        self.cmd_data = {}
        self.crossed = self.undecided = 0         # with FLL_CROSS=1: proofs tried in small worlds; worlds the solver could not tell
        self.protected = set()        # reject rules some invariant proof relies on
        self.others = {T: d['from'] for T, d in spec.terms.items() if d.get('from')}      # the words of other contexts
        self.input_types = {}         # command -> {input: (its kind, its value)}
        self.assigned, self.changed = {}, {}      # command -> the (kind, field) it sets; those of a thing that is there already
        self.set_values = set()       # (T, field, value) set by some does-rule (or 'ANY' via an input)
        self.before, self.after = 'pre', 'post'      # the names of the states before and after the command that is read (core/undone.py reads one later on)

    # inputs: explicit type, created/target record, field of that record, or a glossary term
    def prepare(self, cmd):
        s, w = self.s, self.w
        rules = [r for r in s.rules if r['cmd'] == cmd]
        self.cmd_rules[cmd] = rules
        made = None
        for r in rules:
            if r['kind'] == 'does':
                new = [e[1] for e in (x[4] if x[0] == 'forevery' else x for x in reader.effects(r['then'])[1]) if e[0] == 'create']
                if new and new[0] in s.records:          # one the glossary does not know is an error of its own
                    made = new[0]
        uniq = [r['T'] for r in rules if r.get('tmpl') == 'Unique']
        named = uniq[0] if uniq and uniq[0] in s.records else made     # `new Box id`: id names a Box, whatever else is made
        made = made or named
        inputs = {}
        kinds = []
        for name, typ in s.commands[cmd]['args']:
            if typ:
                ft = s._ftype(typ.split(), f'{cmd}({name} {typ})')
            elif name == 'id' and named:
                ft = {'k': 'ref', 'T': named}
            elif named and name in s.records[named]['fields']:
                ft = dict(s.records[named]['fields'][name], src=(named, name))
            elif made and name in s.records[made]['fields']:
                ft = dict(s.records[made]['fields'][name], src=(made, name))
            elif any(name in s.records[r['T']]['fields'] for r in rules if r.get('tmpl') == 'Exists' and r['T'] in s.records):
                T = next(r['T'] for r in rules if r.get('tmpl') == 'Exists' and r['T'] in s.records and name in s.records[r['T']]['fields'])
                ft = dict(s.records[T]['fields'][name], src=(T, name))
            elif name.capitalize() in s.terms:
                ft = {'k': 'ref', 'T': name.capitalize()}
            else:
                raise SpecError(f'cannot tell the type of input "{name}": give it one, e.g. {cmd}({name} count)')
            shape = s.commands[cmd]['shapes'].get(name)
            if shape and ft['k'] != 'text':
                s.f('error', 'S1', f'{cmd}: {name} is no text: only a text that is sent can be {" and ".join(w for w in ("trimmed", "cut") if w in shape)}')
            elif shape and shape.get('cut') == 0:
                s.f('error', 'S1', f'{cmd}: {name} is cut at 0, so nothing of it is left: cut it at 1 or more')
            elif shape:
                ft = dict(ft, **shape)
            z = f'!{cmd}!{name}'
            kinds.append((name, ft))
            if ft['k'] == 'period':
                inputs[name] = V('period', (z3.Int(z + '!start'), z3.Int(z + '!end')))
            elif ft['k'] == 'enum':
                key = (cmd, name, tuple(ft['vals']))
                if 'src' not in ft and key not in w.input_enums:
                    w.input_enums[key] = z3.EnumSort(f'{cmd}_{name}_enum_{w.run}', ft['vals'])
                sort, cons = w.enums[ft['src']] if 'src' in ft else w.input_enums[key]
                inputs[name] = V('enum', z3.Const(z, sort), vals=dict(zip(ft['vals'], cons)), sort=sort)
            elif ft['k'] == 'ref':
                inputs[name] = V('rec', z3.Const(z, w.rsort(ft['T'])), T=ft['T'])
            elif ft['k'] == 'text':
                inputs[name] = V('text', z3.Const(z, w.sorts['Text']))
            else:
                inputs[name] = V(ft['k'], z3.Bool(z) if ft['k'] == 'bool' else z3.Int(z))
            if ft.get('opt'):
                inputs[name].present = z3.Bool(z + '!given')
        self.inputs[cmd] = inputs
        self.input_types[cmd] = {n: (ft, inputs[n]) for n, ft in kinds}

    def value(self, cmd, val, ft, env=None):
        """the value an effect gives a field; for a yes/no field it may be a condition between brackets: `x.late becomes (now > x.due)`"""
        e = self.E(cmd, env=env)
        if val[2] is None and ft['k'] != 'bool':
            raise SpecError(f'"{val[3]}" is a condition: only a yes/no field can be given one')
        return e, e.value(val)

    def E(self, cmd, tag=None, env=None):
        return Expr(self.w, dict(env or {}), tag or self.before, self.inputs[cmd])

    def rule_cond(self, r):
        """the condition under which a reject rule applies (pre-state), with side constraints"""
        cmd = r['cmd']
        if r.get('tmpl') == 'ExistsInput':                # the template's {input} must name a thing
            v = self.inputs[cmd].get(r['arg'])
            if v is None or v.k != 'rec':
                raise SpecError(f'{r["id"]}: {cmd} has no input {r["arg"]} that names a thing')
            r['T'] = v.T
        if r.get('tmpl') in ('Exists', 'Unique') and (r['T'] not in self.s.records or
                (r['tmpl'] == 'Exists' and r['T'].lower() not in self.inputs[cmd]) or
                (r['tmpl'] == 'Unique' and 'id' not in self.inputs[cmd])):
            raise SpecError(f'{r["id"]}: {r["cmd"]} has no input {"id" if r["tmpl"] == "Unique" else r["T"].lower()} '
                            f'for a known {r["T"]}')
        e = self.E(cmd); c = e.cond(reader.cond(r['cond']))
        side = list(e.side)
        if r.get('unless'):
            t = next((x for x in self.s.rules if x['id'] == r['unless'] and x['cmd'] == cmd), None)
            if t is not None:
                tc, ts = self.does_guard(t)
                c, side = z3.And(c, z3.Not(tc)), side + ts
        return c, side

    def does_guard(self, r):
        if r['kind'] == 'reject':
            return self.rule_cond(r)
        when = reader.effects(r['then'])[0]
        if not when:
            return z3.BoolVal(True), []
        e = self.E(r['cmd'])
        return e.cond(when), e.side

    def says_who(self, role):
        return role in self.s.records and self.s.records[role]['person'] or any(' '.join(ph) in (role.lower(), f'a {role.lower()}', f'an {role.lower()}')
                                             for _, ph, _, _ in self.s.preds)

    def roles_rule(self, cmd):
        roles = [r for r in self.s.commands[cmd]['roles'] if self.says_who(r)]      # any other is an error (W1)
        if not roles:
            return None
        opts = []
        for role in roles:
            read = lambda text: self.E(cmd).cond(reader.cond(text))
            try:
                opts.append(read(f'actor is {"an" if role[0] in "AEIOU" else "a"} {role}'))
            except SpecError:
                opts.append(read(f'actor is {role}'))
        return z3.Not(z3.Or(*opts))
