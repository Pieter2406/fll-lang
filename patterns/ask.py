#!/usr/bin/env python3
"""What a story may leave out: questions for who writes it, before anything is built.

  python3 patterns/ask.py STORY …        the story as text (.txt, .md), as an increment (.fli) or a whole spec (.fll); more files are read together

It looks for the ideas that several apps share (undo, a person says yes first, private, …) and prints the questions of each idea that the
story speaks of, and three that hold for every story. It does not know what the story answers already: skip those. What the story does
not answer goes to the person who knows what is wanted. checker/gaps.py is the other half: it plays what a story does say.
"""
import re, sys
import for_spec

ALWAYS = ['How many may there be of each thing, and what happens with one more?',
          'What are the lowest and highest number a person may give?',
          'A text is empty, only spaces, or there already in other capitals: what then?']


def questions(text):
    """[(title or None, the word that brought it, [question])], the proven ideas first; None: for every story"""
    lib = for_spec.library()
    out = []
    for p in sorted((p for p in lib.values() if 'words' in p), key=lambda p: p['status'] != 'proven'):
        found = re.search(p['words'], text, re.I)
        if found:
            out.append((p['title'], found.group(), [q[2:] for q in p['parts']['Ask'].split('\n')]))
    return out + [(None, '', ALWAYS)]


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
        sys.exit(__doc__)
    text = ''
    for path in sys.argv[1:]:
        with open(path, encoding='utf-8') as h:
            text += h.read() + '\n'
    for title, word, ask in questions(text):
        print(f'\n{title} (the story says "{word}")' if title else '\nEvery story')
        for q in ask:
            print(f'- {q}')
