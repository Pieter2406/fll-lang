"""A law, or another text that binds, as data beside the specs: LAW-1.law.json holds its articles, each with a number."""
import hashlib, json, os
from .reading import Ask, below

END = '.law.json'


def load(path):
    """{title, version, source, for: [apps] or None, articles: {number: {title, text}}}; or Ask"""
    def wrong(what):
        raise Ask(f'{path}: {what}')
    try:
        with open(path, encoding='utf-8') as f:
            got = json.load(f)
    except json.JSONDecodeError as e:
        wrong(f'no JSON: {e}')
    if not isinstance(got, dict) or not all(isinstance(got.get(k), str) for k in ('title', 'version')) or not isinstance(got.get('articles'), dict) or not got['articles']:
        wrong('a law is {"title": …, "version": …, "source": …, "for": [apps], "articles": {"1.2": {"title": …, "text": …}}}')
    for nr, a in got['articles'].items():
        if not isinstance(a, dict) or not isinstance(a.get('text'), str) or not a['text'].strip():
            wrong(f'article {nr} has no text')
    if got.get('for') is not None and not (isinstance(got['for'], list) and all(isinstance(a, str) for a in got['for'])):
        wrong('"for" must be a list of apps')
    return {'source': None, 'for': None, **got}


def articles(path):
    return load(path)['articles']


def laws(root):
    """{name: path}; LAW-1.law.json is called LAW-1"""
    out = {}
    for f in below(root, END):
        name = os.path.basename(f)[:-len(END)]
        if name in out:
            raise Ask(f'{out[name]} and {f} are both called {name}')
        out[name] = f
    return out


def mark(text):
    """a short hash of what a text says: other line ends or spaces are no change"""
    return hashlib.sha256(' '.join(text.split()).encode()).hexdigest()[:12]
