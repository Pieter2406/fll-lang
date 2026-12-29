#!/usr/bin/env python3
"""The checker stays readable: no large files or functions, a map that names every file, and a core that leans on nothing above it.
Run: python3 checker/test_size.py. It also says how many lines the checker is."""
import ast, glob, os, re, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FILE, FUNCTION = 600, 80                                       # lines, at most
FILES = sorted(os.path.relpath(f, HERE) for f in glob.glob(os.path.join(HERE, '**', '*.py'), recursive=True))
TOOLS = [f for f in FILES if not os.path.basename(f).startswith('test_')]


def read(f):
    with open(os.path.join(HERE, f), encoding='utf-8') as h:
        return h.read()


def too_large(name, text):
    """[what is too large in this file, in words]"""
    lines = text.count('\n')
    return [f'{name} has {lines} lines: split it by concern'] * (lines > FILE) + [
        f'{name}: {x.name} has {n} lines: cut it into functions of one job' for x in ast.walk(ast.parse(text))
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and (n := x.end_lineno - x.lineno + 1) > FUNCTION]


def imported(text):
    """the modules that this text imports, by their first name; from the same folder: ''"""
    out = set()
    for x in ast.walk(ast.parse(text)):
        if isinstance(x, ast.Import):
            out |= {a.name.split('.')[0] for a in x.names}
        elif isinstance(x, ast.ImportFrom):
            out.add('' if x.level else x.module.split('.')[0])
    return out


class Size(unittest.TestCase):
    def test_nothing_is_too_large(self):
        self.assertEqual([t for f in TOOLS for t in too_large(f, read(f))], [])

    def test_too_large_is_seen(self):
        body = lambda n: 'def f():\n' + '    x = 1\n' * (n - 1)
        self.assertEqual((too_large('a.py', body(FUNCTION)), len(too_large('a.py', body(FUNCTION + 1)))), ([], 1))
        self.assertEqual((too_large('a.py', 'x = 1\n' * FILE), len(too_large('a.py', 'x = 1\n' * (FILE + 1)))), ([], 1))

    def test_the_map(self):
        """MAP.md names every tool and every test, a part of a tool by its folder or in the __init__.py there; what it names is there"""
        text = read('MAP.md')
        named = set(re.findall(r'`([\w./]+(?:\.py|\.grammar|\.md|/))(?: [^`]*)?`', text))
        self.assertEqual([n for n in sorted(named) if not os.path.exists(os.path.join(HERE, n)) and n != '__init__.py'], [])
        for f in FILES:
            folder, name = os.path.split(f)
            if not folder:
                self.assertIn(f, named)
            elif name != '__init__.py':
                self.assertIn(folder + '/', named)
                self.assertRegex(read(os.path.join(folder, '__init__.py')), rf'(?m)^  {name[:-3]} ', f'{folder}/__init__.py does not say what {name} is')

    def test_core_stands_alone(self):
        """the proofs lean on the reader of the grammar and on nothing of the tools above them; the second reading takes no part of core"""
        ours = {f[:-3] for f in TOOLS if os.sep not in f} | {os.path.dirname(f) for f in TOOLS} - {''}
        for f in FILES:
            if f.startswith('core' + os.sep):
                self.assertLessEqual(imported(read(f)) & ours, {'grammar', 'reader', 'core'}, f)
        self.assertLessEqual(imported(read('reference.py')) & ours, {'fllc'})


if __name__ == '__main__':
    lines = lambda fs: sum(read(f).count('\n') for f in fs)
    print(f'{len(TOOLS)} files, {lines(TOOLS)} lines; tests: {len(FILES) - len(TOOLS)} files, {lines(set(FILES) - set(TOOLS))} lines')
    sys.stdout.flush()
    unittest.main()
