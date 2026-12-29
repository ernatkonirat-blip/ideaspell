"""Идеяны серверде тексеру: 5 ереже + боқтық сөздер + антиплагиат.

Браузердегі анимация (static/js/create_idea.js) осы ережелерді көрсетеді,
бірақ шешімді әрқашан сервер қабылдайды.
"""
import difflib
import re

from django.utils.translation import gettext as _

BAD_WORDS = ['боқ', 'мас', 'жаман', 'ақымақ', 'дурак', 'идиот', 'stupid', 'idiot']
MIN_LENGTH = 50
PLAGIARISM_RATIO = 0.9

_WORD = re.compile(r'\w+', re.UNICODE)


def normalize(text):
    return ' '.join(_WORD.findall((text or '').lower()))


def find_bad_words(text):
    # Тек толық сөз: «масштаб» ішіндегі «мас» қате болып саналмайды
    words = set(_WORD.findall(text.lower()))
    return sorted(words.intersection(BAD_WORDS))


def find_duplicate(content, queryset):
    target = normalize(content)
    if not target:
        return None
    for pk, other in queryset.values_list('pk', 'content'):
        other = normalize(other)
        if other == target:
            return pk
        matcher = difflib.SequenceMatcher(None, target, other, autojunk=False)
        if matcher.quick_ratio() >= PLAGIARISM_RATIO and matcher.ratio() >= PLAGIARISM_RATIO:
            return pk
    return None


def check_text(title, content):
    """5 ережені тексеріп, қателер тізімін қайтарады."""
    full = f'{title} {content}'
    errors = []
    if not title or not content:
        errors.append(_('Барлық өрістерді толтырыңыз'))
    if len(content) < MIN_LENGTH:
        errors.append(_('Кемінде 50 таңба керек'))
    if re.search(r'[!@#$%^&*()+=_-]{2,}', full):
        errors.append(_('Артық символдарды алып тастаңыз'))
    # Қазақша мен орысша аралас бола береді, қате — кириллица мен ағылшынша сөздің араласуы
    if re.search('[\u0400-\u04FF]', full) and re.search('[a-z]{3,}', full, re.I):
        errors.append(_('Мәтін бір тілде жазылуы керек'))
    if re.search(r'([^\W\d_])\1{3,}', full, re.I):
        errors.append(_('Қате жазылған сөздер бар'))
    return errors
