#!/usr/bin/env python3
"""Which specs were live at a certain time, and does the record still match git? Run: python3 checker/test_live.py"""
import hashlib, json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live
from rulebook.reading import Ask
from test_history import Repo
from test_rules import HOUSE, SHOP

LATER = SHOP.replace('size > max_size as too_big', 'size ≥ max_size as too_big')


class Live(Repo):
    def setUp(self):
        super().setUp()
        self.commit('2026-01-01', 'a shop', shop=SHOP, house=HOUSE, till=HOUSE.replace('House', 'Till'))

    def print_of(self, app='shop'):
        return live.fingerprint(live.now(self.specs, app)[0])

    def two(self):
        """two deployments, each committed"""
        live.record(self.specs, 'shop', '2026-01-02T10:00')
        self.commit('2026-01-02', 'live')
        self.commit('2026-02-01', 'bigger', shop=LATER)
        live.record(self.specs, 'shop', '2026-02-02T10:00')
        self.commit('2026-02-02', 'live')

    def at(self, *a):
        out, end = live.at(self.specs, 'shop', *a)
        return '\n'.join(out), end

    def test_the_fingerprint_is_of_all_that_binds_the_app(self):
        first = self.print_of()
        for name, text, same in (('shop.fll', LATER, False), ('house.fll', HOUSE.replace('is lost', 'is ever lost'), False), ('till.fll', 'context Till\n', True),
                                 ('shop.meta.json', '{"app": {"website": true}}', False), ('house.meta.json', '{"shared": {"KEEP": {"by": "platform"}}}', False)):
            path = os.path.join(self.specs, name)
            old = open(path, encoding='utf-8').read() if os.path.exists(path) else None
            self.write(name, text)
            self.assertEqual(self.print_of() == first, same, name)
            self.write(name, old) if old else os.remove(path)
        self.write('shop.fll', SHOP.replace('\n', '\r\n'))
        self.assertEqual(self.print_of(), first)                     # git on Windows writes other line ends

    def test_anybody_can_work_it_out_with_sha256sum(self):
        files = live.now(self.specs, 'shop')[0]
        self.assertEqual(sorted(f for f in files if not f.startswith('fll:')), ['specs/house.fll', 'specs/shop.fll'])
        self.assertEqual(len(files), 3)                              # and the words that come with FLL itself
        self.assertEqual(files['specs/shop.fll'], hashlib.sha256(SHOP.encode()).hexdigest())

    def test_what_was_live_on_a_day(self):
        self.two()
        then, end = self.at('2026-02-01', ['B1'])
        self.assertEqual(end, 0)
        self.assertIn('✓ shop at 2026-02-01 23:59: live from 2026-01-02 10:00 until 2026-02-02 10:00', then)
        self.assertIn('refuses size > max_size', then)                # it was in the spec that day, and not live yet
        now, _ = self.at(None, ['Shop.B1'])
        self.assertIn('until now', now)
        self.assertIn('refuses size ≥ max_size', now)
        self.assertIn('written down only on', now)                    # these days are long ago
        x = live.record(self.specs, './shop.fll')
        self.assertEqual(x['app'], 'shop')
        self.assertNotIn('written down only on', self.at(None)[0])
        self.assertEqual(self.at('2026-01-01')[1], 1)
        self.assertEqual(self.at('2026-02-01', ['NOPE'])[1], 1)
        with self.assertRaisesRegex(Ask, 'never recorded|ever recorded; there are of shop'):
            live.at(self.specs, 'till')

    def test_what_is_not_committed_is_not_recorded(self):
        self.write('house.fll', HOUSE + '# x\n')
        with self.assertRaisesRegex(Ask, 'not committed yet.*house.fll'):
            live.record(self.specs, 'shop')
        self.write('house.fll', HOUSE)
        self.write('till.fll', 'context Till\n')                      # another app may be worked on
        live.record(self.specs, 'shop')
        self.write('shop.meta.json', '{}')
        with self.assertRaisesRegex(Ask, 'shop.meta.json'):
            live.record(self.specs, 'shop')

    def test_a_record_that_was_tampered_with(self):
        self.two()
        self.assertEqual(live.check(self.specs)[1], 0)
        path = os.path.join(self.specs, 'live.jsonl')
        text = open(path, encoding='utf-8').read()
        one, two = text.splitlines()
        other = json.loads(one)
        other['files']['specs/shop.fll'] = hashlib.sha256(LATER.encode()).hexdigest()
        other['fingerprint'] = live.fingerprint(other['files'])
        for now, says in ((two, 'is gone or changed'), (text.replace('2026-01-02T10', '2026-01-01T10'), 'is gone or changed'), (json.dumps(other) + '\n' + two, 'says something else'),
                          (one.replace(json.loads(one)['fingerprint'], '0' * 64) + '\n' + two, 'is not that of its files')):
            self.write('live.jsonl', now)
            out, end = live.check(self.specs)
            self.assertEqual(end, 1)
            self.assertIn(says, '\n'.join(out))
            self.commit('2026-03-01', 'and committed')                # that does not hide it
            self.assertEqual(live.check(self.specs)[1], 1)
        self.write('live.jsonl', text + '{"app": "shop"}\n')
        with self.assertRaisesRegex(Ask, 'line 3: this is no deployment'):
            live.check(self.specs)

    def test_an_app_of_several_specs(self):
        self.commit('2026-01-03', 'more', shop__back=SHOP.replace('context Shop', 'context Shop.Back'))
        x = live.record(self.specs, 'shop/')
        self.assertEqual(x['app'], 'shop')
        self.assertTrue({'specs/shop.fll', 'specs/shop/back.fll', 'specs/house.fll'} <= set(x['files']))

    def test_from_the_command_line(self):
        got = self.run_it('live.py', 'record', self.specs, 'shop', '--at', '2026-01-02')
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertIn('Now commit', got.stdout)
        self.assertEqual(self.run_it('live.py', 'at', self.specs, 'shop', '2026-01-03', 'B1').returncode, 0)
        self.assertEqual(self.run_it('live.py', 'check', self.specs).returncode, 0)
        self.assertEqual(self.run_it('live.py', 'print', self.specs, 'shop').stdout.strip(), self.print_of())
        for args, end in ((('record', self.specs, 'nope'), 1), (('at', self.specs, 'shop', 'x'), 1), (('at', self.specs), 2), ((), 2), (('check', 'nope'), 2)):
            self.assertEqual(self.run_it('live.py', *args).returncode, end, args)


if __name__ == '__main__':
    unittest.main()
