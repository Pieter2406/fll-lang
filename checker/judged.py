"""Tests with answers of an app, right ones and wrong ones, to hold a judge in another language to the one in ../apptest/play.py (test_dotnet.py, test_java.py).

  cases(folders, n, seed) -> [(test, answer)]   folders: packs with kept.json.gz. Of each answer a few things are changed by chance
  verdict(test, answer)   -> [what is otherwise or None, [what the app does not show]] as play.py says it"""
import copy, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'apptest')]
import gate, play

WORDS = ['open', 'closed', 'é "x"\n', '', '1']


def right(test):
    """the answer of an app that does what the test says, with names of its own for what it makes"""
    then, names = test['then'], {n: f'its-{k}' for k, n in enumerate(reversed(test['then'].get('new', [])))}
    state = copy.deepcopy(test['given'])
    if 'rejected' in then:
        return {'refused': then['rejected'][:1], 'state': state, 'events': []}
    for T, things in then.get('after', {}).items():
        for i, rec in things.items():
            state.setdefault(T, {}).setdefault(names.get(i, i), {}).update(play.renamed(copy.deepcopy(rec), names))
    return {'state': state, 'events': [play.renamed(copy.deepcopy(e), names) for e in then.get('events', [])]}


def made_up(rnd):
    """a test in which the app names a few things itself: much alike, so that it is hard to tell which is which, and they point to each other"""
    if rnd.random() < .15:
        return {'id': 'x', 'about': 'x', 'given': {'A': {'a1': {'size': 1}}}, 'when': {'command': 'go', 'inputs': {}}, 'actor': 'p', 'then': {'rejected': rnd.choice([['late'], ['late', 'full']]), 'or_also': rnd.choice([[], ['odd'], ['gone']])}}
    new = [f'n{k}' for k in range(rnd.randint(1, 6))]
    ref = lambda: {'ref': rnd.choice([*new, 'a1'])}
    rec = lambda: {'of': ref() if rnd.random() < .3 else None, 'size': int(rnd.random() < .2), 'all': [ref()] if rnd.random() < .2 else []}
    kinds = {n: rnd.choice('AAB') for n in new}
    after = {T: {n: rec() for n in new if kinds[n] == T} for T in sorted(set(kinds.values()))}
    after.setdefault('A', {})['a1'] = {'size': 2}
    sends = [{'event': rnd.choice(['made', 'told']), 'with': {'it': ref(), 'to': ref()} if rnd.random() < .5 else {'it': ref()}} for _ in range(rnd.randint(0, 4))]
    return {'id': 'x', 'about': 'x', 'given': {'A': {'a1': rec(), 'a2': rec()}, 'C': {}}, 'when': {'command': 'go', 'inputs': {}}, 'actor': 'p',
            'then': {'accepted': True, 'after': after, 'new': new, 'events': sends, 'open': [f'{kinds[n]} {n}.size' for n in new if rnd.random() < .2]}}


def spoilt(answer, rnd):
    """one thing of it is otherwise"""
    state = answer.get('state', {})
    there = [(T, i) for T, things in state.items() if not play.unseen(things) for i in things]
    how = rnd.randrange(14)
    if how < 5 and there:
        T, i = rnd.choice(there)
        f = rnd.choice([*state[T][i], 'more'])
        state[T][i][f] = {'ref': rnd.choice([i for _, i in there])} if rnd.random() < .4 else rnd.choice([None, True, 1, 0, rnd.choice(WORDS), {'ref': rnd.choice([i for _, i in there])}, {'unseen': 'not kept'}, {'start': 1, 'end': 2}, [1]])
    elif how == 5 and there:
        T, i = rnd.choice(there)
        del state[T][i]
    elif how == 6 and there:
        T, i = rnd.choice(there)
        state[T]['twin'] = copy.deepcopy(state[T][i])
    elif how == 7 and state:
        state[rnd.choice(list(state))] = {'unseen': 'not kept'}
    elif how == 8:
        answer['events'] = rnd.choice([[], {'unseen': 'not shown'}, [{'event': 'odd', 'with': {'b': 1, 'a': 'é'}}]])
    elif how in (9, 12, 13) and isinstance(answer.get('events'), list) and answer['events']:
        e = rnd.choice(answer['events'])
        rnd.choice([lambda: answer['events'].append(copy.deepcopy(e)), lambda: answer['events'].remove(e), lambda: e.setdefault('with', {}).update({a: 7 for a in list(e.get('with', {}))[:1]}), lambda: rnd.shuffle(answer['events']), lambda: e.update({'with': {**e.get('with', {}), 'it': {'ref': f'its-{rnd.randrange(6)}'}}})])()
    elif how == 10:
        answer.pop('refused', None) if 'refused' in answer else answer.update(refused=rnd.choice([['odd'], [], ['late', 'odd']]))
    elif how == 11:
        answer.update(rnd.choice([{'refused': ['odd']}, {'crashed': 'Oops: é'}, {'wrong': '0.001 is no whole number of cents'}, {}]))


def cases(folders, n, seed=1):
    rnd, out = random.Random(seed), []
    kept = [t for f in folders for t in gate.read(f)[0]['tests']]
    named = [t for t in kept if t['then'].get('new')]
    for k in range(n):
        test = made_up(rnd) if k % 3 else rnd.choice(named if named and k % 2 else kept)
        answer = right(test)
        for _ in range(rnd.choice([0, 1, 1, 2, 3])):
            spoilt(answer, rnd)
        out.append(json.loads(json.dumps((test, answer))))
    return out


def verdict(test, answer):
    said, hidden = play.judge(test, answer, one=True)
    return [said, hidden]
