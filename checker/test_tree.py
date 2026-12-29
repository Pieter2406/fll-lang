#!/usr/bin/env python3
"""Tests for tree fields (`parent optional Part tree`) and "x is inside y". Run: python3 test_tree.py"""
import itertools, multiprocessing, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z3
import fllc

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = open(os.path.join(HERE, '..', 'examples', 'screen-parts.fll')).read()

# every kind of change of a tree field, without one reject rule about circles
MOVES = """context M
glossary
  Node: a node.
    parent optional Node tree, on yes/no
commands
  add(id, parent)
  move(node, to optional Node)
  lift(node)
  move_two(a Node, b Node, to Node)
  move_if(node, to Node, far yes/no)
  add_two(id, parent)
  free(node)
  free_marked(node)
  dissolve(node)
  gather(node, to Node)
  swap(a Node, b Node)
  spread(node)
  fill(node)
  split(id, node)
  add
    refuses id is known as taken  [A1 mandatory]
  add
    then create Node id with parent, on = no  [A2]
  move
    then node.parent becomes to  [M1]
  lift
    then node.parent becomes none  [L1]
  move_two
    then a.parent becomes to; b.parent becomes a  [T1]
  move_if
    then when far, node.parent becomes to  [I1]
  move_if
    then when not far, node.parent becomes none  [I2]
  add_two
    refuses id is known as taken  [B1 mandatory]
  add_two
    then create Node new with parent = id, on = no  [B2]
  add_two
    then create Node id with parent, on = no  [B3]
  free
    then for every Node n with n is inside node: n.parent becomes none  [F1]
  free_marked
    then for every Node n with n.on: n.parent becomes none  [F2]
  dissolve
    then for every Node n with n.parent is not none and n.parent = node: n.parent becomes node.parent  [D1]
  gather
    then for every Node n with n.on: n.parent becomes to; node.on becomes yes  [G1]
  swap
    then a.parent becomes b.parent; b.parent becomes a.parent  [W1]
  spread
    then for every Node n with n.on: create Node new with parent = none, on = no  [C1]
  fill
    then for every Node n with n.on: create Node new with parent = node, on = no  [C2]
  split
    refuses id is known as taken  [P1 mandatory]
  split
    then create Node id with parent = node, on = no; for every Node n with n.parent is not none and n.parent = node: n.parent becomes id  [P2]
"""


EXACT = z3.Bool('inside_is_exact')


def errors(text, light=False):
    """light: only reads the spec, without its proofs"""
    spec = fllc.check_text(text, keep=True, light=True)[0] if light else fllc.check_text(text)
    return [(c, m) for lv, c, m in spec.findings if lv != 'ok' and lv != 'info']


def without(rule):
    import increments
    out = increments.apply(PARTS, increments.Increment(f'increment T\n  retire {rule}'))[0]
    assert len(out) < len(PARTS) and f'[{rule}' not in out
    return out


def small(facts, universe):
    """the same facts about a world of just these things, with every "for all" and "there is" written out: Z3 then has a
    finite puzzle that it always decides, and quickly. universe: {sort: its things}"""
    memo, decls = {}, {}

    def flat(e):
        if e in memo:
            return memo[e]
        if z3.is_quantifier(e):
            ways = itertools.product(*[universe[e.var_sort(i)] for i in range(e.num_vars())])
            every = [flat(z3.substitute_vars(e.body(), *reversed(w))) for w in ways]
            r = z3.And(*every) if e.is_forall() else z3.Or(*every)
        elif not e.children():
            r = e
        else:
            kids = [flat(c) for c in e.children()]
            r = z3.And(*kids) if z3.is_and(e) else z3.Or(*kids) if z3.is_or(e) else \
                z3.Distinct(*kids) if z3.is_distinct(e) else e.decl()(*kids)
        if z3.is_app(e) and e.decl().kind() == z3.Z3_OP_UNINTERPRETED:
            decls[e.decl().get_id()] = e.decl()
        memo[e] = r
        return r

    out = [flat(f) for f in facts] + [z3.Distinct(*els) for els in universe.values() if len(els) > 1]
    for d in decls.values():                           # and every function stays inside this world
        if d.range() in universe:
            for args in itertools.product(*[universe[d.domain(i)] for i in range(d.arity())]):
                out.append(z3.Or(*[d(*args) == e for e in universe[d.range()]]))
    return out


class Exact(unittest.TestCase):
    """the update of "inside" is the real one: compared, for every forest of up to 4 things and every input, with following
    the tree field step by step before and after the command"""

    def world(self, n):
        sizes = {'Node': n, 'Person': 1, 'Text': 1}
        _, ch = fllc.check_text(MOVES, keep=True, finite=sizes, light=True)
        return ch, ch.w.elements('Node'), {S: ch.w.elements(T) for T, S in ch.w.sorts.items()}

    def test_every_change(self):
        ch, els, all_things = self.world(4)
        exact = ch.w.tree_axioms('post')
        E = ch.w.state('pre')['exists']['Node']
        for cmd, d in ch.cmd_data.items():
            nodes = [v for n, v in ch.inputs[cmd].items() if v.k == 'rec' and n != 'id']
            known = [z3.Or(E(v.z), z3.Not(v.present)) if v.present is not None else E(v.z) for v in nodes]
            facts = ch.base() + d['inv_pre'] + d['sides'] + known + [c for _, c in d['eff']]
            facts += [z3.Not(c) for _, c, _ in d['rejects']]
            s = z3.Solver(); s.set(timeout=60000); s.add(small(facts + [z3.And(*exact) == EXACT], all_things))
            self.assertEqual(s.check(), z3.sat, cmd)
            # no circle afterwards (T0): then "inside" is exactly what the field says
            real = [z3.Not(ch.w.state('post')['inside']['Node'](e, e)) for e in els]
            s.add(real + [z3.Not(EXACT)])
            self.assertEqual(s.check(), z3.unsat, f'{cmd}: "inside" differs from the tree field')

    def test_every_circle_is_seen(self):
        """a circle in the field after the command always shows as a thing inside itself"""
        ch, els, all_things = self.world(4)
        post, pre = ch.w.state('post'), ch.w.state('pre')
        up, has, E = post['f'][('Node', 'parent')], post['f'][('Node', 'parent?')], pre['exists']['Node']
        for cmd, d in ch.cmd_data.items():
            nodes = [v for n, v in ch.inputs[cmd].items() if v.k == 'rec' and n != 'id']
            known = [z3.Or(E(v.z), z3.Not(v.present)) if v.present is not None else E(v.z) for v in nodes]
            step = {(a, b): z3.And(post['exists']['Node'](a), has(a), up(a) == b) for a in els for b in els}
            reach = dict(step)
            for _ in els[1:]:
                reach = {(a, b): z3.Or(step[a, b], *[z3.And(step[a, c], reach[c, b]) for c in els]) for a, b in reach}
            s = z3.Solver(); s.set(timeout=60000)
            facts = ch.base() + d['inv_pre'] + d['sides'] + known + [c for _, c in d['eff']]
            s.add(small(facts + [z3.Not(c) for _, c, _ in d['rejects']], all_things))
            s.add(z3.Or(*[reach[e, e] for e in els]), *[z3.Not(post['inside']['Node'](e, e)) for e in els])
            self.assertEqual(s.check(), z3.unsat, f'{cmd}: a circle that T0 does not see')

    def test_the_facts_of_the_proof_are_true(self):
        """the facts proofs start from hold in every forest of up to 4 things"""
        ch, els, all_things = self.world(4)
        exact, sizes = ch.w.tree_axioms('pre'), ch.w.finite
        ch.w.finite = None
        facts = ch.w.tree_axioms('pre')
        ch.w.finite = sizes
        circle = z3.Or(*[ch.w.state('pre')['inside']['Node'](e, e) for e in els])
        E, f = ch.w.state('pre')['exists']['Node'], ch.w.state('pre')['f']
        i0 = [z3.Implies(z3.And(E(e), f[('Node', 'parent?')](e)), E(f[('Node', 'parent')](e))) for e in els]
        s = z3.Solver(); s.set(timeout=60000)
        s.add(small(exact + i0 + [z3.Not(circle), z3.Not(z3.And(*facts))], all_things))
        self.assertEqual(s.check(), z3.unsat)


class Proofs(unittest.TestCase):
    def test_the_example_is_proved(self):
        self.assertEqual(errors(PARTS), [])

    def test_a_missing_rule_is_found(self):
        cases = [('M2', 'T0.Part.parent'), ('A3', 'V1'), ('M3', 'V1'), ('A5', 'V2'), ('M4', 'V2'), ('L2', 'V2'),
                 ('A6', 'V4'), ('M5', 'V4')]
        with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:       # each is a proof of its own
            all_found = pool.map(errors, [without(rule) for rule, _ in cases])
        for (rule, broken), found in zip(cases, all_found):
            found = [m for c, m in found if c == 'P3']
            self.assertTrue(any(m.startswith(broken + ' can be broken') for m in found), f'without {rule}: {found}')

    def test_half_a_circle_rule_is_not_enough(self):
        text = PARTS.replace('to ≠ part and to is not inside part else', 'to ≠ part else')
        self.assertNotEqual(text, PARTS)
        self.assertTrue(any(m.startswith('T0.Part.parent can be broken by move: it can put a Part inside itself')
                            for c, m in errors(text)))

    def test_only_the_top_of_what_is_removed(self):
        text = PARTS.replace('part.gone becomes yes; for every Part p with p is inside part: p.gone becomes yes', 'part.gone becomes yes')
        self.assertNotEqual(text, PARTS)
        self.assertTrue(any(m.startswith('V4 can be broken by remove') for c, m in errors(text)))


    def test_a_longer_circle_needs_the_whole_rule(self):
        """the rule specs had to make do with before trees: it looks two steps up and misses a circle of three"""
        for rule, seen in [('to = node or to.parent is not none and to.parent = node', True), ('to = node or to is inside node', False)]:
            text = MOVES[:MOVES.index('  lift(node)')] + '  add\n    refuses id is known as taken  [A1 mandatory]\n' \
                '  add\n    refuses parent is not none and parent is not known as unknown  [A2 mandatory]\n' \
                '  add\n    then create Node id with parent, on = no  [A3]\n' \
                '  move\n    refuses node is not known or to is not none and to is not known as unknown  [M0 mandatory]\n' \
                f'  move\n    refuses to is not none and ({rule}) as circle  [M1 mandatory]\n  move\n    then node.parent becomes to  [M2]\n'
            self.assertEqual([m.split(':')[0] for c, m in errors(text)], ['T0.Node.parent can be broken by move'] if seen else [])

    def test_one_thing_under_two_names(self):
        """with a = b this command would put one node in two places: no after-state, so no proof says anything about it"""
        text = MOVES[:MOVES.index('  add(id')] + '  put(a Node, b Node, to Node)\n' \
            '  put\n    refuses a is not known or b is not known or to is not known as unknown  [P1 mandatory]\n' \
            '  put\n    refuses to = a or to = b or to is inside a or to is inside b as circle  [P2 mandatory]\nEXTRA' \
            '  put\n    then a.parent becomes to; b.parent becomes none  [P4]\n'
        self.assertEqual([(c, m.split(',')[0]) for c, m in errors(text.replace('EXTRA', ''))],
                         [('P1', 'put: P4 can give Node.parent two values at once')])
        self.assertEqual(errors(text.replace('EXTRA', '  put\n    refuses a = b as same  [P3 mandatory]\n')), [])


class Words(unittest.TestCase):
    def one(self, text, code, words):
        found = errors(text, light=True)
        self.assertTrue(any(c == code and words in m for c, m in found), found)

    def test_a_tree_field_is_optional_and_of_its_own_kind(self):
        for bad in ('parent Node tree', 'parent optional Other tree', 'parent count tree'):
            self.one(MOVES.replace('parent optional Node tree', bad).replace('commands', '  Other: another.\n    n count\ncommands', 1),
                     'G6', 'a tree field is written')

    def test_one_tree_per_term(self):
        self.one(MOVES.replace('on yes/no', 'on yes/no, boss optional Node tree'), 'G6', 'two tree fields')

    def test_inside_needs_a_tree(self):
        self.one(PARTS.replace('p is not inside q or p.screen', 'p.screen is not inside q.screen or p.screen'), 'T2', 'needs a tree field')
        self.one(PARTS.replace('p is not inside q or p.screen', 'p is not inside q.screen or p.screen'), 'T2', 'two of the same tree')

    def test_moving_many_at_once_is_refused(self):
        self.one(MOVES.replace('with n.on: n.parent becomes none', 'with n.on and n.parent is not none: n.parent becomes n.parent.parent'),
                 'T4', 'move one Node per command')
        self.one(MOVES.replace('create Node new with parent = none', 'create Node new with parent = n'), 'T4', 'move one Node per command')

    def test_many_new_things_say_where_they_stand(self):
        self.one(MOVES.replace('create Node new with parent = none, on', 'create Node new with on'), 'T4', 'say where the new Nodes stand')

    def test_tree_as_a_plain_value(self):
        for word in ('tree', 'fixed'):
            spec = fllc.Spec(MOVES.replace('on yes/no\n', f'on yes/no, kind bush | {word}\n', 1))
            self.assertEqual(spec.records['Node']['fields']['kind']['vals'], ['bush', word])
            self.assertEqual([m for lv, c, m in spec.findings if lv == 'error'], [])


if __name__ == '__main__':
    unittest.main()
