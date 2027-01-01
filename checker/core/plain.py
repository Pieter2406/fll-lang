"""What a spec says in plain words, which nothing proves, and the statements among them that send the reader to an old app."""
import re

APP = r"(?:today's|the (?:old|current|existing)) \w+"
LEANS = [re.compile(p, re.I) for p in (
    r"\bas (?:it (?:is|was|does) |they (?:are|were|do) )?(?:today|now)\b(?!['’])(?! (?:the|a|an|every|any|it|he|she|they|you)\b)",
    r"\b(?:stays?|remains?) as (?:the rules of )?" + APP + r"\b",
    r"\b(?:what(?:ever)?|everything|all)(?: that)? " + APP + r" (?:does|do|has|have)\b",
    r"\brules of (?:" + APP + r"|today)\b")]


def left_out(spec):
    """[(id, what the product does not do on purpose, the words it is about)]: the axioms that begin with `Not:`"""
    return [(x['id'], said, x.get('about') or []) for x in spec.axioms if (said := will_not(x['text']))]


def will_not(text):
    """what stands behind the `Not:` that a sentence begins with, or None"""
    return text[4:].strip() if text.startswith('Not:') else None


def leans(text):
    """does this sentence say "as it is today" instead of what that is? "As quick as today" compares, so it does not"""
    text = re.sub(r'\s+', ' ', text)
    return any(not re.search(r'\bas \w+ $', text[:m.start()]) for p in LEANS for m in p.finditer(text))


def sentences(text):
    """(those that say something themselves, those that lean on an old app)"""
    each = re.split(r'(?<=[.;])\s+', re.sub(r'\s+', ' ', text))
    return ' '.join(x for x in each if not leans(x)), ' '.join(x for x in each if leans(x))


def not_proved(spec, answers):
    """one line about what "0 errors" says nothing of, or None; `answers`: the states of the questions kept in the spec (answers.py)"""
    own = [x for x in spec.axioms + spec.promises if not x.get('inherited')]
    lean = [x['id'] for x in own if leans(x['text'])]
    out = []
    if own:
        out.append(f'{len(own)} statement{"s" * (len(own) > 1)} in plain words'
                   + (f', of which {len(lean)} lean{"s" * (len(lean) == 1)} on an old app ("as today"): {", ".join(lean)}' if lean else ''))
    loose = [f'{n} {state}' for state in ('assumed', 'open') if (n := answers.count(state))]
    if loose:
        out.append(f'of {len(answers)} answers {" and ".join(loose)}')
    return f'not proved: {"; ".join(out)}' if out else None
