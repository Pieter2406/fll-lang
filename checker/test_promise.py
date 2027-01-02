#!/usr/bin/env python3
"""A spec that was right in an older version is right now (../promised/README.md). Run: python3 test_promise.py

  python3 test_promise.py --keep ../promised/1.0.json TOOLS FOLDER    writes that file: the specs and stories in FOLDER and its syntax.grammar, and what the checker in TOOLS says
                                                                     of them. Once, when that version is published"""
import glob, json, multiprocessing, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
OLD = os.path.join(HERE, '..', 'promised')


def names(folder, kind):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(folder, '*.' + kind)))


def read(*path):
    with open(os.path.join(*path), encoding='utf-8') as f:
        return f.read()


def said(folder):
    """{spec: what it says, and what was proved of it}, and the same of a spec with each story on it"""
    with multiprocessing.Pool(4) as pool:
        return dict(pool.map(one, [(folder, n) for n in names(folder, 'fll') + names(folder, 'fli')]))


def one(job):
    import fllc, increments
    from diffs.doc import Doc
    folder, name = job
    spec, text = (name, read(folder, name)) if name.endswith('.fll') else applied(folder, name, increments)
    found = fllc.check_text(text, path=os.path.join(folder, spec)).findings
    return name, {'says': Doc(text).canonical(), 'proved': sorted({f'{code} {m.split(" (")[0]}' for how, code, m in found if how == 'ok'}), 'wrong': [m for how, _, m in found if how == 'error']}


def applied(folder, story, increments):
    """(the spec that this story fits on, that spec with the story in it)"""
    based = read(folder, story).split('based on ')[1].split()[0]
    name = next(n for n in names(folder, 'fll') if increments.spec_hash(read(folder, n)) == based)
    return name, increments.apply(read(folder, name), increments.load(os.path.join(folder, story), read(folder, name)))[0]


def versions():
    return [(os.path.basename(p)[:-5], json.loads(read(p))) for p in sorted(glob.glob(os.path.join(OLD, '*.json')))]


class Promise(unittest.TestCase):
    def test_old_specs(self):
        for version, kept in versions():
            with tempfile.TemporaryDirectory() as folder:
                for name, text in kept['files'].items():
                    with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
                        f.write(text)
                then, now = kept['said'], json.loads(json.dumps(said(folder)))
            self.assertEqual(set(then), set(now))
            for name in then:
                with self.subTest(version=version, spec=name):
                    self.assertEqual(now[name]['wrong'], [], 'an old spec is wrong now')
                    self.assertEqual({k: now[name]['says'].get(k) for k in then[name]['says']}, then[name]['says'], 'it says something else')
                    self.assertEqual(set(then[name]['proved']) - set(now[name]['proved']), set(), 'this is not proved any more')

    def test_old_syntax(self):
        """every example in the grammar of then is read by the grammar of now"""
        import grammar
        now = grammar.the()
        for version, kept in versions():
            then, n = grammar.read_grammar(kept['files']['syntax.grammar'])[1], 0
            for rule, texts in then.items():
                for text in texts:
                    n += 1
                    with self.subTest(version=version, rule=rule, text=text):
                        self.assertIsNone(unread(now, rule, text))
            self.assertGreater(n, 70)


def unread(now, rule, text):
    """what the grammar of now has against this piece of an older one, or None"""
    if rule not in now.rules:
        return 'there is no such rule now'
    tree, wrong = now.read(('\n§' if rule == 'Spec' else '') + text, rule)
    return wrong if tree is None else None


if __name__ == '__main__':
    if sys.argv[1:2] == ['--keep']:
        sys.path[:0] = [sys.argv[3]]
        out = {'files': {n: read(sys.argv[4], n) for n in sorted(os.listdir(sys.argv[4]))}, 'said': said(sys.argv[4])}
        with open(sys.argv[2], 'x', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
    else:
        sys.path[:0] = [HERE]
        unittest.main()
