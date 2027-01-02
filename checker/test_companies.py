#!/usr/bin/env python3
"""What companies.md says of the tools: nothing is sent, and a page that they make loads nothing. Run: python3 test_companies.py"""
import glob, os, re, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
# put before everything else in each Python that starts: a connection is written down and refused
SHUT = '''import socket
def no(*args, **kw):
    with open({0!r}, 'a') as f:
        f.write(repr(args) + chr(10))
    raise OSError('there is no network here')
class Shut(socket.socket):
    connect = connect_ex = sendto = no
socket.socket = Shut
socket.getaddrinfo = socket.create_connection = no
'''
OUTSIDE = re.compile(r'''(?:<(?:script|img|iframe|link|source)\b[^>]*?\b(?:src|href)=|url\(|@import\s|\bfetch\(|sendBeacon\(|new WebSocket\()\s*["']?(?:https?:|wss?:|//)[^"')\s>]*''')


class Nothing(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir, self.seen = os.path.join(t.name, 'work'), os.path.join(t.name, 'seen')
        for d in ('work', 'shut'):
            os.mkdir(os.path.join(t.name, d))
        with open(os.path.join(t.name, 'shut', 'sitecustomize.py'), 'w') as f:
            f.write(SHUT.format(self.seen))
        self.env = {**os.environ, 'PYTHONPATH': os.pathsep.join([os.path.join(t.name, 'shut'), os.path.abspath(ROOT)]), 'XDG_CACHE_HOME': os.path.join(t.name, 'cache')}

    def run_(self, *args, code=0):
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=self.dir, env=self.env)
        self.assertEqual(r.returncode, code, f'{args}\n{r.stdout}{r.stderr}')
        return r.stdout

    def test_the_net_is_shut(self):
        """else the test below says nothing"""
        self.run_('-c', 'import urllib.request\ntry: urllib.request.urlopen("http://127.0.0.1:9")\nexcept OSError: pass')
        self.assertTrue(os.path.exists(self.seen))

    def test_nothing_is_sent(self):
        fll = lambda line: self.run_('-m', 'fll', *line.split())
        subprocess.run(['git', 'init', '-q', '.'], cwd=self.dir, check=True)
        for line in ('new a.fll', 'check a.fll', 'new ONE.fli a.fll', 'gaps a.fll ONE.fli', 'unsaid a.fll ONE.fli', 'page a.fll ONE.fli', 'story a.fll ONE.fli -o out', 'read a.fll', 'judge a.fll',
                     'view a.fll -o view.html', 'map a.fll -o map.html', 'board a.fll ONE.fli -o board.html', 'adapter a.fll -o adapter.py', 'dotnet a.fll -o net --name App',
                     'java a.fll -o java --name app', 'guide language', 'setup', 'ci'):
            with self.subTest(line):
                fll(line)
        self.assertFalse(os.path.exists(self.seen), 'a tool looked for the network')
        pages = glob.glob(os.path.join(self.dir, '*.html'))
        self.assertEqual(len(pages), 4)
        for p in pages:
            with open(p, encoding='utf-8') as f:
                self.assertEqual(OUTSIDE.findall(f.read()), [], f'{os.path.basename(p)} loads something from elsewhere')

    def test_no_tool_can(self):
        """what speaks over a network is not even named in them"""
        for path in [p for d in ('fll', 'checker', 'apptest', 'viz') for p in glob.glob(os.path.join(ROOT, d, '**', '*.py'), recursive=True)]:
            if not os.path.basename(path).startswith('test_'):
                with open(path, encoding='utf-8') as f:
                    self.assertIsNone(re.search(r'^\s*(?:import|from) .*\b(?:urllib|http|socket|ssl|requests|httpx|aiohttp|ftplib|smtplib)\b', f.read(), re.M), path)


if __name__ == '__main__':
    unittest.main()
