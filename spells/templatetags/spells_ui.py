import difflib
import re

from django import template
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def icon(name, size=18):
    """SVG иконка (static/images/icons.svg спрайтынан)."""
    return format_html('<svg class="ico" width="{0}" height="{0}" aria-hidden="true"><use href="{1}#{2}"></use></svg>',
                       size, static('images/icons.svg'), name)


def _tokens(text):
    return re.findall(r'\S+|\n', text or '')


def word_diff(old, new, comments=()):
    """Сөз деңгейіндегі айырма: [{op, word, notes, index}]. op: same | add | del | note."""
    notes = {}
    for c in comments or []:
        if isinstance(c, dict):
            notes.setdefault(c.get('word'), []).append(c.get('text', ''))
    a, b = _tokens(old), _tokens(new)
    result = []

    def push(op, words, start=None):
        for offset, word in enumerate(words):
            index = None if start is None else start + offset
            result.append({'op': op, 'word': word, 'index': index, 'notes': notes.get(index, []) if index is not None else []})

    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            push('same', b[j1:j2], j1)
        else:
            push('del', a[i1:i2])
            push('add', b[j1:j2], j1)

    # «// ...» жолдың соңына дейін комментарий болып саналады
    in_note = False
    for token in result:
        if token['word'] == '\n':
            in_note = False
            token['newline'] = token['op'] != 'del'
        elif token['op'] != 'del':
            in_note = in_note or token['word'].startswith('//')
            if in_note:
                token['op'] = 'note'
    return [t for t in result if t['word'] != '\n' or t.get('newline')]
