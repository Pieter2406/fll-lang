#!/usr/bin/env python3
"""The names of a spec in a line of a report, as a person says them: `Room.closed` is “closed” of a room, `too_small` is “too small”,
and a rule is told by what it says. story.py and unsaid.py print their lines through this; what they give as data keeps the names."""
import os, re, sys, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core.texts import low, many, says
from english import RANKS, Page, a

WIDE = 118
SHORT = 110                                                    # letters of a sentence that are shown


class Spoken:
    def __init__(self, *specs):
        """the spec before the story and the one after it"""
        self.fields, self.rules, self.wheres, self.kinds = set(), {}, {}, {}
        for s in specs:
            page = Page(s, None)
            self.kinds.update({x: low(x) for T in s.records for x in (T, many(T))})
            self.fields |= {f'{T}.{f}' for T, r in s.records.items() for f in r['fields']}
            done = [(title, lines) for c in s.commands for title, lines in page.told(c)[1] if title == 'Then:']
            for _, lines in (*page.statements(), *done):
                for id, line in lines:
                    self.rules.setdefault(id, []).append(self.bare(line, id=True))
            self.wheres.update({key: self.bare(line).removeprefix('always: ') for key, line in page.settings() if key.startswith('where ')})
        self.texts = {f'{i["id"]} ({text})': self.rule(i['id'], n) for n, s in enumerate(specs) for i in s.invariants
                      for text in (' '.join(i['text'].split()), short(i['text']))}
        self.words = self.glossary(specs[-1])

    def glossary(self, spec):
        """{a word as unsaid.py writes it: what it means, in words}"""
        lines = {of[0].lower(): self.bare(line).replace('**', '') for of, line in Page(spec, None).words() if len(of) == 1}
        out = {}
        for m in spec.says:
            if 'function' in m:
                key, sign = f'{m["function"]}()', f'{m["function"]}({", ".join(" ".join(p) for p in m["params"])}) {m["how"]}'
            else:
                key, sign = f'{m["term"]} is {" ".join(m["word"].split())}', f'{m["term"]}: {m["param"]} is {plain(m["word"])} means'
            if key.lower() in lines:
                out[f'{sign} {plain(m["body"])}.'] = f'“{lines[key.lower()].split(". How it is worked out")[0]}.”'
        return out

    @staticmethod
    def bare(line, id=False):
        """a line of the plain English, without its bullet, its breaks and its id"""
        line = re.sub(r'\s+', ' ', line.strip().removeprefix('- '))
        return (re.sub(r' \([^()]*\)$', '', line) if id else line).rstrip('.')

    def rule(self, id, which=0):
        """what it says: before the story (0), or after it (-1)"""
        return f'“{self.rules[id][min(which, len(self.rules[id]) - 1)]}” ({id})' if id in self.rules else id

    def __call__(self, text):
        for written, said in (*self.texts.items(), *self.words.items()):
            text = text.replace(written, said)
        text = re.sub(r'`(where [^`]*)`', lambda m: f'“{self.wheres.get(m[1], m[1])}”', text)
        text = re.sub(r'^(\w+|“.*”) no longer holds, and its code may lean on that$', lambda m: f'this no longer always holds, and its code may lean on that: {self.rule(m[1])}', text)
        text = re.sub(r'(?<= is not the same): .*=.*', '', text)                        # the case, in the words of the solver
        text = re.sub(r'^((?:promise|axiom|obligation|undo) (?:gone|new) or changed: .*?) ?\((?:\w+ )? ?(?:%s) [^()]*\)$' % '|'.join(RANKS), r'\1', text)
        text = re.sub(r'\b[A-Z]\w*\.\w+\b', lambda m: '“{1}” of {0}'.format(*map(low, m[0].split('.'))).replace(' of ', f' of {a(low(m[0].split(".")[0])).split()[0]} ') if m[0] in self.fields else m[0], text)
        text = re.sub(r'\b[A-Z]\w*\b(?! [A-Z]\b)', lambda m: self.kinds.get(m[0], m[0]), text)
        text = text.replace('(none of its fields)', '(only that it is there)').replace('none of these commands', 'none of these')
        text = re.sub(r'\bcommand(s?)\b', r'action\1', text)
        text = re.sub(r'\bit uses (.+?): \1 (?=is |has )', r'it uses \1, which ', text)
        text = re.sub(r'\b(refuse[sd]? as )(\w+(?:(?:, | and )(?:as )?\w+)*)', lambda m: m[1] + says([f'“{low(r)}”' for r in re.split(r'(?:, | and )(?:as )?', m[2])]), text)
        text = re.sub(r'\bwhat (\w+(?:(?:, | and )\w+)*) do(?:es)?\)', lambda m: 'it does this: ' + '; '.join(self.rule(id, -1) for id in re.split(', | and ', m[1])) + ')', text)
        return re.sub(r'(?<![\w.`])[a-z]+(?:_[a-z0-9]+)+\b', lambda m: low(m[0]), text)


def plain(v):
    """without its spacing, but not in a text"""
    return re.sub(r'"[^"]*"|\s+', lambda m: m[0] if m[0][0] == '"' else ' ', str(v)).strip()


def short(text):
    text = plain(text)
    return text if len(text) <= SHORT else text[:SHORT].rsplit(' ', 1)[0] + ' …'


def tell(text, first='', under=None):
    """print it, folded; what goes on stands under its first word"""
    print(textwrap.fill(text, WIDE, initial_indent=first, subsequent_indent=' ' * len(first) if under is None else under, break_long_words=False, break_on_hyphens=False))
