"""A counterexample says the case in the spec's own words: the inputs, the things before, what the command makes or changes,
and the things for which the invariant no longer holds.

  python3 checker/test_case.py
"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fllc

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, '../examples/room-booking.fll')
BASE = open(PATH).read()
R12 = "    refuses some active Booking b: b has same room and b.slot overlaps slot as conflict  [R12 integrity]\n"


def error(text, start):
    return next(m for level, c, m in fllc.check_text(text, path=PATH).findings if level == 'error' and m.startswith(start))


class Case(unittest.TestCase):
    def test_the_case_is_told_and_is_true(self):
        """without the conflict rule: the Booking that was there, the new one, and that these two break I1; their slots do
        overlap and they stand in the same room"""
        self.assertIn(R12, BASE)
        m = error(BASE.replace(R12, ''), 'I1 can be broken by book')
        self.assertIn('counterexample with id=Booking 1, room=Room 1, slot=[', m)
        self.assertIn('it no longer holds for Booking 1 and Booking 2', m)
        old = re.search(r'before: .*Booking 2 \(room (Room \d), user Person \d, slot \[(\d+), (\d+)\), attendees \d+, status active\)', m)
        new = re.search(r'then: new Booking 1 \(room (Room \d), user Person \d, slot \[(\d+), (\d+)\), attendees \d+, status active\)', m)
        self.assertTrue(old and new, m)
        self.assertEqual(old.group(1), new.group(1))
        a, b, c, d = (int(x) for x in old.groups()[1:] + new.groups()[1:])
        self.assertTrue(a < d and c < b, m)                                     # the two slots overlap
        slot = re.search(r'slot=\[(\d+), (\d+)\)', m)
        self.assertEqual((c, d), (int(slot.group(1)), int(slot.group(2))))      # the new Booking has the slot of the input

    def test_a_change_is_told(self):
        """a command that sets a field: `<thing>.<field> becomes <value>`, with the value it had before"""
        text = BASE.replace('invariants\n', 'invariants\n  I9 functional every Booking b: b.status is active\n', 1)
        m = error(text, 'I9 can be broken by cancel')
        self.assertRegex(m, r'before: .*Booking 1 \(.*?status active\)')
        self.assertIn('then: Booking 1.status becomes cancelled', m)
        self.assertIn('it no longer holds for Booking 1', m)

    def test_settings_and_actor_only_when_read(self):
        m = error(BASE.replace(R12, ''), 'I1 can be broken by book')
        self.assertIn('settings: ', m)
        self.assertIn('max_minutes ', m)
        m = error("""context T
glossary
  Box: a box.
    size count
commands
  add_box(id, size)
  add_box
    apply Unique(Box)
  add_box
    then create Box id with size  [R2]
invariants
  I1 functional every Box b: b.size ≥ 1
""", 'I1 can be broken')
        self.assertEqual(m, 'I1 can be broken by add_box: counterexample with id=Box 1, size=0; then: new Box 1 (size 0); '
                            'it no longer holds for Box 1')

    def test_a_person_keeps_one_name(self):
        """two terms that are a Person: the invariant about Workers breaks for a Worker (not for the first Person term of
        the glossary), a person has one name whatever it is, and a Person input does not empty the case"""
        text = """context T
uses Kernel.Person
glossary
  Boss is a Person: someone who leads.
    budget count
  Worker is a Person: someone who works here.
    boss optional Boss, level count
  Job: a job of a worker.
    owner Worker, helper optional Person
commands
  raise(worker, level)
  take(job, who Person)
  raise
    apply Exists(Worker)
  raise
    refuses worker.boss is none or worker.boss ≠ worker as other  [R0]
  raise
    then worker.level becomes level  [R1]
  take
    apply Exists(Job)
  take
    then job.helper becomes who  [T1]
invariants
  I1 functional every Worker x: x.level ≤ 5
  I2 functional every Worker x: x.boss is none or x.boss.budget > x.level
  I3 functional every Job j: j.helper is none or j.helper ≠ j.owner
"""
        m = error(text, 'I1 can be broken by raise')
        self.assertIn('it no longer holds for Person 1 as Worker', m)
        self.assertNotIn('as Boss;', m.split('it no longer holds')[1])
        m = error(text, 'I2 can be broken by raise')                 # the worker is its own boss: both sides are shown
        self.assertRegex(m, r'Person 1 as Worker \(boss Person 1, level \d+\)')
        self.assertRegex(m, r'Person 1 as Boss \(budget \d+\)')
        m = error(text, 'I3 can be broken by take')
        self.assertIn('who=Person 1', m)
        self.assertRegex(m, r'before: Job 1 \(owner Person 1, helper .*\)')
        self.assertIn('then: Job 1.helper becomes Person 1', m)

    def test_an_input_that_is_not_there(self):
        m = error("""context T
glossary
  Team: a team.
    open yes/no
  Log: a line about a team.
    team Team
commands
  note(id, team)
  note
    apply Unique(Log)
  note
    then create Log id with team  [N1]
""", 'I0.Log.team can be broken by note')
        self.assertIn('before: no Team 1; then: new Log 1 (team Team 1)', m)

    def test_old_readers_still_work(self):
        """the increments page and the game cut the message at `: counterexample` and read what follows `counterexample with `"""
        m = error(BASE.replace(R12, ''), 'I1 can be broken by book')
        self.assertEqual(m.split(': counterexample')[0], 'I1 can be broken by book')
        self.assertNotIn('<', m)
        self.assertNotIn('Z3', m)


if __name__ == '__main__':
    unittest.main()
