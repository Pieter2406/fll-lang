"""`fll guide`: what there is to read, from what is installed, so nobody needs the repository or a network for it (F29)."""
import os, re

# name: (file, its parts (None: all of it), what it is). A part is named by the first words of its heading, without the number.
GUIDES = {
    'language': ('language-v0.4.md', ('Five ideas', 'A spec file', 'All the keywords', 'Meaning', 'What the checker does', 'Still open'), 'the whole language, and what the checker proves'),
    'stories': ('increments-v0.2.md', ('What an increment looks like', 'When two', 'Dependent stories', 'A story over two', 'Spec toggles', 'Life of'), 'a story as a change to a spec: every line that it can have'),
    'code': ('loop/CONTRACT.md', None, 'how code is made from a spec: what each word of it means for who builds'),
    'app': ('apptest/README.md', None, 'try the rules on an app in any language, and stop a release that breaks one'),
    'new': ('apptest/new-service.md', None, 'you begin a service with nothing there yet: from an empty folder to its second change'),
    'existing': ('apptest/existing.md', None, 'you have a service and no spec: how to begin, and the order of work after that'),
    'flow': ('examples/bank/README.md', None, 'specs that act on what the others send: play them together'),
    'dotnet': ('examples/bank/dotnet/README.md', None, 'specs as a .NET solution: contracts in C#, and the rules under `dotnet test`'),
    'java': ('examples/bank/java/README.md', None, 'specs as a Java project: contracts in Java, and the rules under `mvn test`'),
    'tests': ('checker/README.md', ('The tests of a story',), 'the tests that come from a spec, as data'),
    'owners': ('checker/README.md', ('Owners',), 'the rules that only an owner changes'),
    'many': ('checker/scale.md', None, 'very many specs: find the right ones, the history of a rule, what was live, and is a law carried out'),
    'companies': ('companies.md', None, 'what the tools read, write and send, what they are built on, and how to install them without internet'),
    'promise': ('promised/README.md', None, 'what stays the same in every version 1.x'),
    'grammar': ('grammar/fll.grammar', None, 'the whole syntax, with an example at every rule'),
    'example': ('examples/docking.fll', None, 'a whole spec; fll guide example > docking.fll keeps it'),
    'example-story': ('examples/docking.DOCK-7.fli', None, 'a story on that spec'),
}
ALONE = ('grammar', 'example', 'example-story')                # files as they are: no text with links in it


def shown(text, tools, at):
    """a text as it is read here. Its links go to other files of the repository: to a guide when there is one, else only the words stay.
    at: the folder that the text stands in"""
    names = {file: f'fll guide {name}' for name, (file, _, _) in reversed(GUIDES.items())}

    def link(m):
        words, to = m.groups()
        if re.match(r'https?:', to):
            return f'{words} ({to})'
        guide = names.get(os.path.normpath(os.path.join(at, to.partition('#')[0])).replace(os.sep, '/')) if not to.startswith('#') else None
        bare = words.strip('`')
        return words if not guide or bare == guide else f'`{guide}`' if bare == os.path.basename(to.partition('#')[0]) else f'{words} (`{guide}`)'
    text = re.sub(r'\[([^\]\n]+)\]\(([^)\s]+)\)', link, text)
    for name, path in [('check', 'checker/fllc.py'), *tools.items()]:
        folder, file = path.rsplit('/', 1)
        text = re.sub(rf'(?<![\w/])(?:python3 )?(?:\.\./)?(?:{re.escape(folder)}/)?{re.escape(file)}\b', f'fll {name}', text)
    text = re.sub(r' +# or: fll .*', '', text)
    for file, guide in names.items():
        if '/README' not in file:
            text = re.sub(rf'`?(?:\.\./)?\b{re.escape(file)}\b`?(?! \(`fll guide)', f'`{guide}`', text)
    return text


def parts(text):
    """[(heading, its text)] of a Markdown text; what stands before the first heading of a part is left out"""
    out, code = [], False
    for line in text.split('\n'):
        code ^= line.startswith('```')
        if line.startswith('## ') and not code:
            out.append((line[3:], []))
        if out:
            out[-1][1].append(line)
    return [(head, '\n'.join(lines).rstrip()) for head, lines in out]


def bare(head):
    return re.sub(r'^\d+\w?\. ', '', head)


def guide(args, home, tools):
    """(what to print, None) or (None, what is wrong)"""
    wide = max(map(len, GUIDES)) + 2
    told = '\n'.join(f'  fll guide {name:{wide}}{what}' for name, (_, _, what) in GUIDES.items())
    if not args:
        return f'To read, for you or for the AI that writes for you:\n\n{told}\n\nOne part of a long one: fll guide language 2, or a word of its heading: fll guide language meaning', None
    name, *more = args
    if name not in GUIDES or len(more) > 1:
        return None, f'✗ there is no guide "{" ".join(args)}". There are:\n\n{told}'
    file, wanted, _ = GUIDES[name]
    try:
        with open(os.path.join(home, *file.split('/')), encoding='utf-8') as f:
            text = f.read()
    except OSError as e:
        return None, f'✗ {file}: {e.strerror}. It belongs to this version of fll: install that again'
    if name in ALONE:
        return (text.rstrip('\n'), None) if not more else (None, f'✗ "{name}" has no parts: fll guide {name}')
    have = parts(text)
    if more:
        number, word = more[0].lower().rstrip('.') + '.', more[0].lower()
        got = [t for head, t in have if head.lower().startswith(number) or not word[0].isdigit() and word in head.lower()][:1] if word else []
        if not got:
            return None, f'✗ "{name}" has no part "{more[0]}". It has:\n\n' + '\n'.join(f'  {head}' for head, _ in have if not wanted or bare(head).startswith(wanted))
    else:
        got = [text.rstrip()] if wanted is None else [t for head, t in have if bare(head).startswith(wanted)]
    return shown('\n\n'.join(got), tools, os.path.dirname(file)), None
