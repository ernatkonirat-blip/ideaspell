import base64
import hashlib
import json
import random
import re
import uuid
from io import BytesIO
from pathlib import Path

import qrcode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import F, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .checks import check_text, find_bad_words, find_duplicate
from .js_strings import create_idea_strings
from .models import Comment, Exchange, Idea, IdeaVersion, Notification, UserProfile, ValidationLog
from .templatetags.spells_ui import word_diff

BOOMERANG_CHANCE = 0.40
ATTACHMENT_TYPES = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.pdf', '.doc', '.docx', '.txt'}
ATTACHMENT_MAX = 10 * 1024 * 1024


def get_quotes():
    return [
        _('Берілген идея жоғалмайды — ол жол табады.'),
        _('Алу үшін алдымен бөліс.'),
        _('Әр ой — біреудің жауабы.'),
        _('Идея қолдан қолға өткен сайын өседі.'),
        _('Үндемей қалған ой — ашылмаған хат.'),
    ]


# ─── Көмекші функциялар ──────────────────────────────────────────────────────

def get_profile(user):
    nickname = user.username[:50]
    if UserProfile.objects.filter(nickname=nickname).exclude(user=user).exists():
        nickname = f'{nickname[:40]}-{user.pk}'
    return UserProfile.objects.get_or_create(user=user, defaults={'nickname': nickname})[0]


def bump(user, field):
    get_profile(user)
    UserProfile.objects.filter(user=user).update(**{field: F(field) + 1})


def notify(user, kind, title, message, idea, by=None):
    if user and user != by:
        Notification.objects.create(user=user, notification_type=kind, title=title, message=message,
                                    related_idea=idea, related_user=by)


def make_qr(url):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=8, border=3)
    qr.add_data(url)
    qr.make(fit=True)
    buffer = BytesIO()
    qr.make_image(fill_color='#1a0a00', back_color='#ffd700').save(buffer, format='PNG')
    return base64.b64encode(buffer.getvalue()).decode()


def proof_qr(request, idea):
    return make_qr(request.build_absolute_uri(reverse('idea_proof', args=[idea.pk])))


def pending_exchange(user):
    return Exchange.objects.filter(receiver=user, status='pending').select_related('idea').first()


def exchange_credits(user):
    """«Бер, сонда аласың»: пулға салған идея саны − алған идея саны."""
    given = Idea.objects.filter(original_author=user, is_validated=True).count()
    return given - Exchange.objects.filter(receiver=user).count()


def available_ideas(user):
    """Пулдағы идеялар: өзінікі емес және өзі дамытпаған."""
    developed = IdeaVersion.objects.filter(changes__real_author=user.username).values('idea')
    return (Idea.objects.filter(status='in_pool', is_validated=True)
            .exclude(original_author=user).exclude(current_owner=user).exclude(pk__in=developed))


def get_boomerang_idea(user):
    """Boomerang идеяны таңда — 40% ықтималдықпен иесіне оралады."""
    ideas = Idea.objects.filter(boomerang=True, status='in_pool', is_validated=True,
                                original_owner=user, development_count__gt=0)
    if ideas.exists() and random.random() < BOOMERANG_CHANCE:
        return ideas.order_by('?').first()
    return None


def can_view(user, idea):
    return (user.is_staff or user in (idea.original_author, idea.current_owner)
            or idea.exchanges.filter(receiver=user).exists())


def viewable_idea(user, pk):
    idea = get_object_or_404(Idea, pk=pk)
    if not can_view(user, idea):
        raise Http404
    return idea


def pending_idea(user, pk):
    """Осы пайдаланушыға шыққан, әлі шешім қабылданбаған идея."""
    return get_object_or_404(Exchange.objects.select_related('idea', 'giver'),
                             idea_id=pk, receiver=user, status='pending')


def clean_drawing(raw):
    """Картаның артындағы сурет: тек сызық координаттары, түс және эмодзи қабылданады."""
    try:
        data = json.loads(raw or '{}')
        paths = [{'d': p['d'], 'c': p['c'], 'w': max(1, min(20, int(p['w'])))}
                 for p in data.get('paths', [])[:300]
                 if re.fullmatch(r'[ML0-9.\s-]{1,20000}', p['d']) and re.fullmatch(r'#[0-9a-fA-F]{6}', p['c'])]
        emoji = [{'t': str(e['t'])[:8], 'x': float(e['x']), 'y': float(e['y']), 's': max(10, min(200, int(e['s'])))}
                 for e in data.get('emoji', [])[:40]]
        if paths or emoji:
            return {'w': int(data['w']), 'h': int(data['h']), 'paths': paths, 'emoji': emoji}
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return {}


def save_attachment(upload):
    ext = Path(upload.name).suffix.lower()
    if ext not in ATTACHMENT_TYPES or upload.size > ATTACHMENT_MAX:
        raise ValidationError(_('Файл түрі жарамсыз немесе 10 МБ-тан үлкен'))
    return default_storage.save(f'idea_attachments/{uuid.uuid4().hex}{ext}', upload)


# ─── Кіру / тіркелу ──────────────────────────────────────────────────────────

def home(request):
    if request.user.is_authenticated:
        return redirect('main')
    return render(request, 'spells/home.html')


def register(request):
    if request.method != 'POST':
        return redirect('home')
    fields = ['nickname', 'first_name', 'last_name', 'birthdate', 'profession', 'phone']
    form = {f: request.POST.get(f, '').strip() for f in fields}
    password = request.POST.get('password', '')
    ctx = {'form': form, 'show_register': True}

    errors = []
    if not re.fullmatch(r'[\w.@+-]{3,50}', form['nickname']):
        errors.append(_('Ник 3–50 таңба: әріп, сан немесе _ . -'))
    elif User.objects.filter(username__iexact=form['nickname']).exists():
        errors.append(_('Бұл ник бос емес'))
    if password != request.POST.get('password2', ''):
        errors.append(_('Құпиясөздер сәйкес емес'))
    try:
        validate_password(password)
    except ValidationError as e:
        errors.extend(e.messages)
    try:
        birthdate = parse_date(form['birthdate']) if form['birthdate'] else None
    except ValueError:
        birthdate = None
    if errors:
        for error in errors:
            messages.error(request, error)
        return render(request, 'spells/home.html', ctx, status=400)

    with transaction.atomic():
        user = User.objects.create_user(username=form['nickname'], password=password,
                                        first_name=form['first_name'][:150], last_name=form['last_name'][:150])
        UserProfile.objects.create(user=user, nickname=form['nickname'], birthdate=birthdate,
                                   full_name=f"{form['first_name']} {form['last_name']}".strip()[:200],
                                   profession=form['profession'][:100], phone=form['phone'][:20])
    login(request, user)
    return redirect('main')


def user_login(request):
    if request.method == 'POST':
        user = authenticate(request, username=request.POST.get('username', '').strip(),
                            password=request.POST.get('password', ''))
        if user:
            login(request, user)
            return redirect('main')
        messages.error(request, _('Логин немесе құпия сөз қате'))
    return redirect('home')


@require_POST
def user_logout(request):
    logout(request)
    return redirect('home')


# ─── Негізгі беттер ──────────────────────────────────────────────────────────

@login_required
def main(request):
    return render(request, 'spells/main.html', {
        'ideas_count': Idea.objects.filter(original_author=request.user).count(),
        'exchanges_count': Exchange.objects.filter(receiver=request.user).exclude(status='pending').count(),
        'pool_count': Idea.objects.filter(status='in_pool').count(),
        'quote': random.choice(get_quotes()),
    })


@login_required
def time_cards(request):
    return render(request, 'spells/time_cards.html')


def rules(request):
    return render(request, 'spells/rules.html')


@login_required
def profile(request):
    item = get_profile(request.user)
    if request.method == 'POST':
        for field, limit in (('full_name', 200), ('profession', 100), ('phone', 20), ('bio', 1000)):
            setattr(item, field, request.POST.get(field, '').strip()[:limit])
        item.save()
        messages.success(request, _('Профиль сақталды'))
        return redirect('profile')
    return render(request, 'spells/profile.html', {'profile': item, 'credits': max(0, exchange_credits(request.user))})


# ─── Идея жазу ───────────────────────────────────────────────────────────────

@login_required
def create_idea(request):
    if request.method != 'POST':
        return render(request, 'spells/create_idea.html', {'js_strings': create_idea_strings()})

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    title = request.POST.get('title', '').strip()[:200]
    content = request.POST.get('content', '').strip()[:5000]
    spell = request.POST.get('spell', '')
    if spell not in ('anonymous', 'boomerang'):
        spell = ''

    errors = check_text(title, content)
    if find_bad_words(f'{title} {content}'):
        errors.append(_('Боқтық сөздер табылды'))
    if find_duplicate(content, IdeaVersion.objects.all()):
        errors.append(_('Мұндай идея жүйеде бар'))
    if errors:
        if is_ajax:
            return JsonResponse({'status': 'error', 'errors': errors}, status=400)
        for error in errors:
            messages.error(request, error)
        return render(request, 'spells/create_idea.html', {
            'title': title, 'content': content, 'js_strings': create_idea_strings()}, status=400)

    with transaction.atomic():
        idea = Idea(title=title, content=content, original_author=request.user, current_owner=request.user,
                    drawing=clean_drawing(request.POST.get('drawing')), spell=spell,
                    is_anonymous=spell == 'anonymous', boomerang=spell == 'boomerang',
                    original_owner=request.user if spell == 'boomerang' else None)
        idea.seal()
        IdeaVersion.objects.create(idea=idea, version_number=1, title=title, content=content,
                                   modified_by=None if idea.is_anonymous else request.user,
                                   changes={'commit': '', 'anonymous': idea.is_anonymous})
        ValidationLog.objects.create(idea=idea, passed=True)
        bump(request.user, 'total_ideas_created')

    if is_ajax:
        return JsonResponse({
            'status': 'ok', 'id': str(idea.pk), 'serial': idea.serial_number,
            'author': idea.author_name or _('Анонимді'),
            'date': timezone.localtime(idea.created_at).strftime('%d.%m.%Y %H:%M'),
            'qr': 'data:image/png;base64,' + proof_qr(request, idea),
            'redirect_url': reverse('exchange'),
        })
    messages.success(request, _('Идея қабылданды'))
    return redirect('exchange')


@login_required
@require_POST
def create_capsule(request):
    """Уақыт капсуласы: идея белгілі уақытқа дейін мөрленеді."""
    text = request.POST.get('text', '').strip()[:5000]
    try:
        when = parse_datetime(request.POST.get('open_at', ''))
    except ValueError:
        when = None
    if when and timezone.is_naive(when):
        when = timezone.make_aware(when)
    if not text or not when or when <= timezone.now():
        return JsonResponse({'status': 'error', 'errors': [_('Мәтін мен болашақ уақытты көрсетіңіз')]}, status=400)
    Idea.objects.create(title=text[:60], content=text, original_author=request.user, current_owner=request.user,
                        status='draft', scheduled_at=when)
    return JsonResponse({'status': 'ok'})


# ─── Алмасу рәсімі ───────────────────────────────────────────────────────────

@login_required
def exchange(request):
    pending = pending_exchange(request.user)
    if pending:
        return redirect('receive_idea', pk=pending.idea_id)
    if exchange_credits(request.user) <= 0:
        return render(request, 'spells/exchange.html', {'state': 'need_idea'})

    ids = list(available_ideas(request.user).order_by('?').values_list('pk', flat=True)[:3])
    boomerang = get_boomerang_idea(request.user)
    if boomerang:
        ids = [boomerang.pk] + ids[:2]
        random.shuffle(ids)
    request.session['offer'] = [str(i) for i in ids]
    return render(request, 'spells/exchange.html', {'state': 'cards' if ids else 'empty', 'cards': range(len(ids))})


@login_required
@require_POST
def exchange_pick(request, index):
    offer = request.session.pop('offer', [])
    if pending_exchange(request.user) or not 0 <= index < len(offer) or exchange_credits(request.user) <= 0:
        return JsonResponse({'status': 'error', 'redirect_url': reverse('exchange')}, status=409)
    with transaction.atomic():
        # Басқа біреу бұрын алып қойса, update 0 қайтарады
        if not Idea.objects.filter(pk=offer[index], status='in_pool').update(status='assigned'):
            return JsonResponse({'status': 'error', 'redirect_url': reverse('exchange')}, status=409)
        idea = Idea.objects.get(pk=offer[index])
        Exchange.objects.create(idea=idea, giver=idea.current_owner or idea.original_author or request.user,
                                receiver=request.user, status='pending')
        if idea.boomerang and idea.original_owner == request.user:
            Idea.objects.filter(pk=idea.pk).update(boomerang_count=F('boomerang_count') + 1)
    return JsonResponse({'status': 'ok', 'title': idea.title, 'content': idea.content[:220],
                         'redirect_url': reverse('receive_idea', args=[idea.pk])})


@login_required
def receive_idea(request, pk):
    item = pending_idea(request.user, pk)
    return render(request, 'spells/receive_idea.html', {'idea': item.idea, 'qr_base64': proof_qr(request, item.idea)})


@login_required
@require_POST
def accept_idea(request, pk):
    item = pending_idea(request.user, pk)
    idea = item.idea
    with transaction.atomic():
        item.status = 'completed'
        item.save()
        idea.current_owner = request.user
        idea.status = 'owned'
        idea.exchange_count += 1
        idea.save()
        bump(request.user, 'total_exchanges')
        notify(idea.original_author, 'idea_received', _('Идеяңыз жаңа иесін тапты'),
               _('%(user)s «%(title)s» идеяңызды алды') % {'user': request.user.username, 'title': idea.title},
               idea, request.user)
    messages.success(request, _('Идея сіздікі болды'))
    return redirect('my_ideas')


@login_required
@require_POST
def reject_idea(request, pk):
    item = pending_idea(request.user, pk)
    with transaction.atomic():
        Idea.objects.filter(pk=pk).update(status='in_pool')
        item.delete()
    messages.info(request, _('Идея пулға қайтарылды'))
    return redirect('main')


@login_required
def modify_idea(request, pk):
    item = pending_idea(request.user, pk)
    idea = item.idea
    if request.method != 'POST':
        return render(request, 'spells/modify_idea.html', {'idea': idea})

    content = request.POST.get('content', '').replace('\r\n', '\n').strip()[:5000]
    commit = request.POST.get('commit_message', '').strip()[:200]
    is_anon = request.POST.get('is_anonymous') == '1'
    try:
        raw = json.loads(request.POST.get('comments_json') or '[]')
        comments = [{'word': int(c['word']), 'text': str(c['text'])[:300]} for c in raw[:50] if c.get('text')]
    except (ValueError, KeyError, TypeError, AttributeError):
        comments = []

    errors = []
    old = idea.content.replace('\r\n', '\n').strip()
    changed = bool(content) and content != old
    upload = request.FILES.get('attachment')
    if not (changed or comments or upload):
        errors.append(_('Өзгеріс жоқ'))
    if find_bad_words(content + ' ' + commit + ' ' + ' '.join(c['text'] for c in comments)):
        errors.append(_('Боқтық сөздер табылды'))
    attachment = ''
    if upload and not errors:
        try:
            attachment = save_attachment(upload)
        except ValidationError as e:
            errors.extend(e.messages)
    if errors:
        for error in errors:
            messages.error(request, error)
        return render(request, 'spells/modify_idea.html', {'idea': idea, 'draft': content, 'commit': commit}, status=400)

    with transaction.atomic():
        last = idea.versions.order_by('-version_number').first()
        version = IdeaVersion.objects.create(
            idea=idea, version_number=(last.version_number if last else 1) + 1, title=idea.title,
            content=content or old, modified_by=None if is_anon else request.user,
            changes={'commit': commit, 'anonymous': is_anon, 'real_author': request.user.username,
                     'comments': comments, 'attachment': attachment})
        Comment.objects.bulk_create([
            Comment(idea_version=version, author=request.user, text=c['text'], start_index=c['word'], end_index=c['word'])
            for c in comments])
        idea.content = version.content
        idea.version = version.version_number
        idea.development_count += 1
        idea.status = 'in_pool'  # дамытқан адам идеяны ала алмайды — ол пулға қайтады
        idea.save()
        item.status = 'developed'
        item.save()
        bump(request.user, 'total_developments')
        who = _('Анонимді пайдаланушы') if is_anon else request.user.username
        notify(idea.original_author, 'idea_developed', _('Идеяңыз дамытылды'),
               _('%(user)s «%(title)s» идеяңызды дамытты') % {'user': who, 'title': idea.title},
               idea, None if is_anon else request.user)
    messages.success(request, _('Идея дамытылып, пулға қайтты'))
    return redirect('idea_history', pk=idea.pk)


# ─── Идеялар, тарих ──────────────────────────────────────────────────────────

@login_required
def my_ideas(request):
    now = timezone.now()
    mine = Idea.objects.filter(original_author=request.user)
    return render(request, 'spells/my_ideas.html', {
        'changed_ideas': mine.filter(development_count__gt=0).order_by('-updated_at'),
        'my_ideas_list': mine.filter(scheduled_at__isnull=True),
        'received_ideas': Idea.objects.filter(current_owner=request.user, status='owned')
                                      .exclude(original_author=request.user),
        'scheduled_ideas': [{'idea': i, 'revealed': i.scheduled_at <= now}
                            for i in mine.filter(scheduled_at__isnull=False).order_by('scheduled_at')],
    })


@login_required
def idea_detail(request, pk):
    return redirect('idea_history', pk=pk)


@login_required
def idea_history(request, pk):
    idea = viewable_idea(request.user, pk)
    if idea.scheduled_at and idea.scheduled_at > timezone.now():
        raise Http404
    versions, previous = [], None
    for v in idea.versions.select_related('modified_by'):
        changes = v.changes if isinstance(v.changes, dict) else {}
        anon = changes.get('anonymous')
        versions.append({
            'number': v.version_number, 'created_at': v.created_at, 'commit': changes.get('commit', ''),
            'author': '' if anon else (v.modified_by.username if v.modified_by else '—'),
            'attachment': default_storage.url(changes['attachment']) if changes.get('attachment') else '',
            'words': word_diff(previous if previous is not None else v.content, v.content, changes.get('comments')),
        })
        previous = v.content
    owners = idea.exchanges.filter(status='completed').select_related('receiver').order_by('created_at')
    return render(request, 'spells/idea_history.html', {
        'idea': idea, 'versions': versions, 'owners': owners, 'qr_base64': proof_qr(request, idea)})


@login_required
def exchange_list(request):
    return render(request, 'spells/exchange_list.html', {
        'exchanges': Exchange.objects.filter(Q(receiver=request.user) | Q(idea__original_author=request.user))
                                     .exclude(status='pending').select_related('idea', 'receiver')})


@login_required
def notifications(request):
    items = list(Notification.objects.filter(user=request.user)[:100])
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return render(request, 'spells/notifications.html', {'notifs': items})


@login_required
@require_POST
def like_idea(request, pk):
    idea = viewable_idea(request.user, pk)
    Idea.objects.filter(pk=idea.pk).update(view_count=F('view_count') + 1)
    return JsonResponse({'status': 'ok', 'count': idea.view_count + 1})


# ─── QR мөр және сертификат (ашық бет) ───────────────────────────────────────

def _sealed(pk):
    return get_object_or_404(Idea, pk=pk, is_sealed=True)


def _fingerprint(idea):
    first = idea.versions.filter(version_number=1).first()
    content = first.content if first else idea.content
    return hashlib.sha256(f'{idea.id}{idea.title}{content}{idea.created_at.isoformat()}'.encode()).hexdigest()


def idea_proof(request, pk):
    idea = _sealed(pk)
    return render(request, 'spells/idea_proof.html', {'idea': idea, 'sha256_hash': _fingerprint(idea)})


def idea_proof_pdf(request, pk):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader, simpleSplit
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    idea = _sealed(pk)
    font = 'DejaVuSans'
    pdfmetrics.registerFont(TTFont(font, str(settings.BASE_DIR / 'static' / 'fonts' / 'DejaVuSans.ttf')))
    created = timezone.localtime(idea.created_at)
    gold, dim = HexColor('#c9a227'), HexColor('#a0832a')

    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    p.setTitle(f'IdeaSpell {idea.serial_number}')
    w, h = A4

    def text(x, y, value, size, color, center=False):
        p.setFillColor(color)
        p.setFont(font, size)
        (p.drawCentredString if center else p.drawString)(x, y, value)

    p.setFillColor(HexColor('#050508'))
    p.rect(0, 0, w, h, fill=1, stroke=0)
    p.saveState()
    p.translate(w / 2, h / 2)
    p.rotate(45)
    p.setFillAlpha(0.05)
    text(0, 0, 'IDEASPELL', 52, gold, True)
    p.restoreState()
    p.setStrokeColor(gold)
    p.setLineWidth(2)
    p.rect(25, 25, w - 50, h - 50, fill=0, stroke=1)
    p.setLineWidth(0.5)
    p.rect(32, 32, w - 64, h - 64, fill=0, stroke=1)
    text(w / 2, h - 80, 'IDEASPELL', 26, gold, True)
    text(w / 2, h - 97, _('ИДЕЯ АВТОРЛЫҒЫНЫҢ КУӘЛІГІ'), 9, dim, True)
    p.line(50, h - 120, w - 50, h - 120)

    y = h - 160
    for line in simpleSplit(idea.title, font, 16, w - 130)[:4]:
        text(w / 2, y, line, 16, HexColor('#ffd700'), True)
        y -= 22
    y -= 20
    for label, value in [
        (_('Реттік нөмірі'), idea.serial_number),
        (_('Автор'), idea.author_name or _('Анонимді')),
        (_('Тіркелген күні'), created.strftime('%d.%m.%Y')),
        (_('Тіркелген уақыты'), created.strftime('%H:%M') + ' (UTC+5)'),
        ('ID', str(idea.pk)),
    ]:
        text(70, y, label, 9, dim)
        text(210, y, value, 10, HexColor('#ffffff'))
        y -= 22
    text(70, y - 6, 'SHA-256', 9, dim)
    digest = _fingerprint(idea)
    text(210, y - 6, digest[:32], 8, HexColor('#ffffff'))
    text(210, y - 18, digest[32:], 8, HexColor('#ffffff'))
    p.drawImage(ImageReader(BytesIO(base64.b64decode(proof_qr(request, idea)))), w / 2 - 65, 80, 130, 130)
    p.showPage()
    p.save()
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="IdeaSpell_{idea.serial_number}.pdf"'
    return response
