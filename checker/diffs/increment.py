"""A story (.fli) as the operations it asks for. The grammar reads it (reader.Story)."""
import grammar, reader
from core.hints import told
from .lines import IncError, norm, strip_comment
from .doc import KINDS, item_key


class Op:
    def __init__(self, kind, **kw):
        self.kind = kind
        self.__dict__.update(kw)
    def __repr__(self):
        return f'{self.kind} {self.target}' + (f'.{self.field}' if getattr(self, 'field', None) else '')


class Increment:
    """a story as the operations it asks for. The grammar reads it (reader.Story); names: the words of several words of its spec"""
    def __init__(self, text, name=None, names=()):
        story = reader.Story(text, tuple(names))
        if story.wrong:
            raise IncError('not well-formed FLL\n' + '\n'.join(f'  {name or "increment"}:{n}:{c}: {m}\n      {text.split(chr(10))[n - 1].strip()}'
                                                             for n, c, m in told(story.wrong, text)))
        self.name, self.story, self.base = story.id, story.title, story.base
        self.depends = [d for c in story.changes if c['do'] == 'depends' for d in c['on']]
        self.toggles = [c['target'] for c in story.changes if c['do'] == 'toggle']
        self.toggle = self.toggles[0] if self.toggles else None
        self.ops = [self._op(c) for c in story.changes]

    def _op(self, c):
        do, what = c['do'], c.get('what')
        if do in ('depends', 'toggle'):
            return Op(do, target=None)
        if do == 'retire':
            return Op(do, target=c['target'])
        if do == 'set':
            unq = lambda s: norm(s[1:-1] if s.startswith('"') and s.endswith('"') else s)
            return Op(do, target=c['target'], field=c['field'], new=unq(c['new']), old=unq(c['old']))
        if what == 'when':
            return Op('add_part' if do == 'add' else 'remove_part', target=c['target'], field='when', value=norm(c['value']))
        if 'value' in c:
            return Op('add_in' if do == 'add' else 'remove_in', what=what, target=c['target'], field=c['field'], value=norm(c['value']))
        base = len(c['lines'][0]) - len(c['lines'][0].lstrip())     # what is added keeps its lines, further in than `add`
        pad = '    ' if what == 'rule' else '  '
        it = {'indent': len(pad), 'lines': [pad + strip_comment(c['lines'][0])[c['at']:].strip()] + [pad + l[base:] for l in c['lines'][1:]]}
        if what == 'rule':
            it['block'] = c['to'][0] if len(c['to']) == 1 else '+' + ', '.join(c['to'])
        it['key'] = item_key(KINDS[what], it)
        return Op('add', target=it['key'], section=KINDS[what], item=it)

    @property
    def changes(self):
        return [o for o in self.ops if o.kind not in ('depends', 'toggle')]


def load(path, spec=None):
    """the story in this file; spec: the text of the spec it is about (for its names of several words)"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    inc = Increment(text, path, grammar.several(spec) if spec else ())
    inc.path = path
    return inc
