"""Идеяға арналған Git: коммит, тармақ, үш жақты біріктіру және «кім жазды»."""
import hashlib
import re
from difflib import SequenceMatcher

from .models import Branch, IdeaVersion


def _match(a, b):
    return SequenceMatcher(None, a, b, autojunk=False)


# ── Коммит ──────────────────────────────────────────────────────────────

def seal_sha(v):
    """Git-тегідей: хэш мәтінге, хабарға, уақытқа және ата-коммиттерге тәуелді.
    Аты жасырылған автордың ник-аты хэшке кірмейді, әйтпесе оны болжап табуға болады."""
    anon = (v.changes or {}).get('anonymous')
    parts = [v.parent.sha if v.parent else '', v.merge_parent.sha if v.merge_parent else '',
             '' if anon or not v.modified_by else v.modified_by.username,
             v.created_at.isoformat(), (v.changes or {}).get('commit', ''), v.title, v.content]
    return hashlib.sha1('\0'.join(parts).encode()).hexdigest()


def root(idea):
    """Бірінші коммит. Ескі идеяларда ол болмауы мүмкін, сонда бастапқы мәтіннен жасалады."""
    first = idea.versions.order_by('version_number').first()
    if first:
        return first
    first = IdeaVersion.objects.create(
        idea=idea, version_number=1, title=idea.title, content=idea.content,
        modified_by=None if idea.is_anonymous else idea.original_author,
        changes={'commit': 'Бастапқы нұсқа', 'anonymous': idea.is_anonymous,
                 'real_author': idea.original_author.username if idea.original_author else ''})
    IdeaVersion.objects.filter(pk=first.pk).update(created_at=idea.created_at)
    first.created_at = idea.created_at
    first.sha = seal_sha(first)
    first.save(update_fields=['sha'])
    return first


def head(idea, branch=None):
    """Тармақтың соңғы коммиті. branch=None — негізгі тармақ."""
    root(idea)
    last = idea.versions.filter(branch=branch).order_by('-version_number').first()
    return last or branch.base


def commit(idea, parent, content, user, anonymous, message, branch=None, merge_parent=None, **extra):
    number = idea.versions.order_by('-version_number').values_list('version_number', flat=True).first() + 1
    v = IdeaVersion.objects.create(
        idea=idea, version_number=number, title=idea.title, content=content, branch=branch,
        parent=parent, merge_parent=merge_parent, modified_by=None if anonymous else user,
        changes={'commit': message, 'anonymous': anonymous, 'real_author': user.username if user else '', **extra})
    v.sha = seal_sha(v)
    v.save(update_fields=['sha'])
    if branch is None:
        idea.content = content
        idea.version = number
        idea.save(update_fields=['content', 'version', 'updated_at'])
    return v


def new_branch(idea, base, user, anonymous, name=''):
    name = re.sub(r'[^\w-]+', '-', name.lower()).strip('-_')[:30] or ('көлеңке' if anonymous else user.username.lower())
    taken, unique, n = set(idea.branches.values_list('name', flat=True)) | {'негізгі', 'main'}, name, 2
    while unique in taken:
        unique, n = f'{name}-{n}', n + 1
    return Branch.objects.create(idea=idea, name=unique, owner=user, is_anonymous=anonymous, base=base)


# ── Біріктіру ───────────────────────────────────────────────────────────

def ancestors(v, by_id):
    seen, todo = set(), [v.pk]
    while todo:
        pk = todo.pop()
        if pk and pk not in seen:
            seen.add(pk)
            todo += [by_id[pk].parent_id, by_id[pk].merge_parent_id]
    return seen


def merge_base(idea, a, b):
    by_id = {v.pk: v for v in idea.versions.all()}
    return max((by_id[pk] for pk in ancestors(a, by_id) & ancestors(b, by_id)), key=lambda v: v.version_number)


def _sentences(text):
    return re.findall(r'\S.*?(?:[.!?…]+[»”"\')]*(?=\s|$)|(?=\n)|$)\s*', text.strip(), re.S)


def _join(parts):
    out = ''
    for p in parts:
        if out and not out[-1].isspace():
            out += ' '
        out += p
    return out


def merge3(base, ours, theirs):
    """Сөйлем деңгейінде біріктіреді. Нәтиже: мәтін не {'ours','theirs'} — екеуі бір жерді өзгерткен."""
    A, B, C = _sentences(base), _sentences(ours), _sentences(theirs)
    a, b, c = ([s.strip() for s in x] for x in (A, B, C))
    # Екі жақта да өзгермеген сөйлемдер — тірек нүктелер
    in_b = {i + k: j + k for i, j, n in _match(a, b).get_matching_blocks() for k in range(n)}
    in_c = {i + k: j + k for i, j, n in _match(a, c).get_matching_blocks() for k in range(n)}
    result, ia, ib, ic = [], 0, 0, 0
    for i in [i for i in range(len(a)) if i in in_b and i in in_c] + [None]:
        ea, eb, ec = (len(a), len(b), len(c)) if i is None else (i, in_b[i], in_c[i])
        pa, pb, pc = a[ia:ea], b[ib:eb], c[ic:ec]
        if pb == pc or pc == pa:
            result.append(_join(B[ib:eb]))
        elif pb == pa:
            result.append(_join(C[ic:ec]))
        else:
            result.append({'ours': _join(B[ib:eb]), 'theirs': _join(C[ic:ec])})
        if i is not None:
            result.append(B[eb])
            ia, ib, ic = ea + 1, eb + 1, ec + 1
    merged = []
    for part in result:
        if isinstance(part, str) and merged and isinstance(merged[-1], str):
            merged[-1] = _join([x for x in (merged[-1], part) if x])
        elif part:
            merged.append(part)
    return merged


def resolve(parts, choices=None):
    """Таңдауларды қолданып, дайын мәтінді қайтарады. Таңдалмаған қайшылық болса — None."""
    out, n = [], 0
    for part in parts:
        if isinstance(part, dict):
            pick = (choices or {}).get(n)
            n += 1
            if pick not in ('ours', 'theirs', 'both'):
                return None
            part = _join([x for x in (part['ours'], part['theirs']) if x]) if pick == 'both' else part[pick]
        if part:
            out.append(part)
    return _join(out).strip()


def plan(branch):
    """Тармақты негізгіге біріктіруге дайындық: (негізгінің соңы, тармақтың соңы, бөліктер, ортақ коммит)."""
    ours, theirs = head(branch.idea), head(branch.idea, branch)
    base = merge_base(branch.idea, ours, theirs)
    return ours, theirs, merge3(base.content, ours.content, theirs.content), base


def merge(branch, content, user, anonymous):
    idea = branch.idea
    ours, theirs = head(idea), head(idea, branch)
    v = commit(idea, ours, content, user, anonymous, 'Біріктіру', merge_parent=theirs, kind='merge', name=branch.name)
    by_id = {x.pk: x for x in idea.versions.all()}
    inside = ancestors(v, by_id)
    # Тармақ басқа тармақтың үстінде өссе, оның коммиттері де бірге енді
    for b in idea.branches.filter(status='open'):
        if head(idea, b).pk in inside:
            b.close('merged')
    return v


# ── Айырма және «кім жазды» ─────────────────────────────────────────────

def stat(old, new):
    a, b = old.split(), new.split()
    same = sum(n for _, _, n in _match(a, b).get_matching_blocks())
    return len(b) - same, len(a) - same


def blame(idea):
    """Негізгі тармақтағы әр сөзді қай коммит қосқанын табады: [(сөз, коммит)]."""
    owners, words = {}, {}
    commits = list(idea.versions.select_related('modified_by').order_by('version_number'))
    for v in commits:
        words[v.pk] = re.findall(r'\S+\s*', v.content)
        mine = [w.strip() for w in words[v.pk]]
        who = [None] * len(mine)
        for parent in (v.parent_id, v.merge_parent_id):
            if parent in owners:
                theirs = [w.strip() for w in words[parent]]
                for i, j, n in _match(theirs, mine).get_matching_blocks():
                    for k in range(n):
                        who[j + k] = who[j + k] or owners[parent][i + k]
        owners[v.pk] = [w or v for w in who]
    last = [v for v in commits if v.branch_id is None]
    return list(zip(words[last[-1].pk], owners[last[-1].pk])) if last else []
