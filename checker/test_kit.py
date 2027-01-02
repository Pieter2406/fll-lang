#!/usr/bin/env python3
"""What two teams ran into that used FLL for the first time (../loop/trials, round 1): each small thing that cost them a round. Run: python3 test_kit.py"""
import os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'apptest')]
import answers, fllc, gate, play, test_dotnet, test_hints


class DotNet(test_dotnet.Kit):
    def test_an_app_with_names_of_its_own(self):
        """a class Refused or Period of the app itself goes before one of the contract when `using` stands outside the namespace"""
        self.kit('--name', 'Bank')
        self.write('namespace Bank;\npublic class Refused : System.Exception { }\npublic class Period { }\npublic class PersonId { }\npublic class Linq { }\n', 'app', 'src', 'Accounts', 'Own.cs')
        code, said = self.run_('dotnet', 'build', self.path('app', 'tests', 'Spec'), '-o', self.path('bin'), '-v', 'q')
        self.assertEqual(code, 0, said)

    def test_what_is_built_stays_out_of_the_repository(self):
        self.kit('--name', 'Bank')
        self.assertEqual(self.read('app', '.gitignore').split(), ['bin/', 'obj/'])
        self.write('mine\n', 'app', '.gitignore')
        self.kit('--name', 'Bank')
        self.assertEqual(self.read('app', '.gitignore'), 'mine\n')


class Small(unittest.TestCase):
    def file(self, text, name='a.fll'):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        with open(os.path.join(t.name, name), 'w', encoding='utf-8') as f:
            f.write(text)
        return os.path.join(t.name, name)

    def test_a_remark_makes_no_other_spec(self):
        """a contract and its tests stay as they are when only a remark, an answer or an empty line changed"""
        mark = lambda text: gate.mark(self.file(text))
        was = mark('context A\n\nsettings\n  most 3\n')
        self.assertEqual(mark('context A\n# Answers\n#   Q1 how many? | three | most\nsettings  \n\n  # really\n  most 3'), was)
        self.assertNotEqual(mark('context A\n\nsettings\n  most 4\n'), was)
        self.assertNotEqual(mark('context A\n\nsettings\n   most 3\n'), was)

    def test_the_whole_message_of_a_program_that_does_not_start(self):
        with self.assertRaises(play.Broken) as e:
            play.Adapter([sys.executable, '-c', 'print("Possible reasons for this include:\\n  * You misspelled it\\n  * The file is not there")'])
        self.assertIn('The file is not there', str(e.exception))

    def test_a_program_that_goes_on_talking(self):
        with self.assertRaises(play.Broken) as e:
            play.Adapter([sys.executable, '-c', 'import time\nprint("starting …", flush=True)\ntime.sleep(60)'])
        self.assertIn('starting …', str(e.exception))

    def test_how_a_word_and_a_query_are_written(self):
        self.assertIn('`b is long means …`', test_hints.said('b is long means', 'b long means'))
        self.assertIn('`known` and `new` are for commands', ' '.join(m for _, _, m in fllc.check_text(test_hints.SPEC + '\nqueries\n  shown(known room) gives the room\n', light=True).findings))

    def test_answers_point_to_a_word_and_a_function(self):
        spec = test_hints.SPEC.replace('    room Room fixed', '    half(n count) means n ÷ 2\n    room Room fixed')
        says = lambda head: answers.answers('', spec, f'{head}\n#   Q1 how long? | two hours | long\n#   Q2 and half? | rounded down | half\n')['wrong']
        self.assertEqual(says('# Answers'), [])
        self.assertEqual(says('# Answers (the owner could not be asked)'), [])
        self.assertIn('a line `# Answers`', says('# Questions')[0])


if __name__ == '__main__':
    unittest.main()
