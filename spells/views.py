from django.utils.translation import gettext as _t, gettext_lazy as _l
import os

from django.shortcuts import render, redirect, get_object_or_404
from django.http import Http404, JsonResponse
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.contrib.auth.models import User
from . import git
from .models import Branch, Idea, UserProfile, Exchange, Notification, IdeaVersion
import hashlib
import json
import random
import re
import uuid
from io import BytesIO


def _seal(request, idea):
    """QR-мөр: модульдер матрицасы. Суретін браузер өзі салады, сондықтан ол ұшқыннан жинала алады."""
    import qrcode
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    qr.add_data(request.build_absolute_uri(reverse('idea_proof', args=[idea.pk])))
    qr.make(fit=True)
    return {'matrix': '/'.join(''.join('1' if x else '0' for x in row) for row in qr.get_matrix()),
            'number': idea.serial_number, 'date': timezone.localtime(idea.created_at).strftime('%d.%m.%Y'),
            'time': timezone.localtime(idea.created_at).strftime('%H:%M'), 'kind': idea.kind}


STARTER = 'ideaspell'  # бастапқы идеялардың иесі — платформаның өзі (seed_ideas командасы)
ATTACHMENTS = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.pdf', '.doc', '.docx', '.txt')
FILE_MAX = 10 * 1024 * 1024
BAD_WORDS = re.compile(r'\b(ху[йеёяи]|пизд|бля[дт]|[её]б(ан|а[лт]|уч|ну|ло)|муда[кч]|долбо[её]б|қотақ|жәлеп|ақымақ|fuck|shit|bitch|asshole)'
                       r'|\b(боқ|мас|көт|сука|бля|сігіл|сіктір)\b', re.I)
SAME = 0.8  # сөздерінің 80%-ы бірдей болса, идея көшірме саналады
QUOTES = [
    _l('Айтылмаған идея — ашылмаған сбиток.'),
    _l('Берілген идея жоғалмайды, ол екі адамда өмір сүреді.'),
    _l('Әр ұлы іс бір сөйлемнен басталған.'),
    _l('Идеяңды қызғанба: ол қолдан қолға өткен сайын күшейеді.'),
    _l('Бүгінгі ой — ертеңгі заклинание.'),
    _l('Бөтен ойға құлақ сал, ішінен өз ойыңды табасың.'),
]


def _copy_of(text):
    """Дәл көшірмені ғана емес, бірер сөзі ауыстырылған идеяны да табады."""
    words = set(re.findall(r'\w+', text.lower()))
    for other in Idea.objects.filter(is_validated=True).values_list('content', flat=True).iterator():
        theirs = set(re.findall(r'\w+', other.lower()))
        if words and len(words & theirs) / len(words | theirs) >= SAME:
            return True
    return False


def _stats(user):
    got = Exchange.objects.filter(receiver=user)
    return {'ideas': Idea.objects.filter(original_author=user, scheduled_at__isnull=True).count(),
            'got': got.filter(status='completed').count(), 'dev': got.filter(status='developed').count(),
            'credits': max(0, _credits(user))}


def nav_context(request):
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}
    return {'unread_count': Notification.objects.filter(user=user, is_read=False).count()}


def _pending(user):
    """Картадан шыққан, бірақ әлі шешім қабылданбаған идея."""
    return Exchange.objects.filter(receiver=user, status='pending').select_related('idea').first()


def _pending_or_404(user, pk):
    return get_object_or_404(Exchange.objects.select_related('idea'), receiver=user, idea_id=pk, status='pending')


def _credits(user):
    """«Бер, сонда аласың»: пулға берген идея саны − алған идея саны."""
    given = Idea.objects.filter(original_author=user, is_validated=True, scheduled_at__isnull=True).count()
    return given - Exchange.objects.filter(receiver=user).count()


def _pool_for(user):
    seen = Exchange.objects.filter(receiver=user).values('idea__title')
    return (Idea.objects.filter(status='in_pool', is_validated=True, scheduled_at__isnull=True)
            .exclude(original_author=user).exclude(title__in=seen))


def _sealed(idea):
    return bool(idea.scheduled_at and idea.scheduled_at > timezone.now())


def _uuid(text):
    try:
        return uuid.UUID(str(text))
    except ValueError:
        return None


def _visible_idea(user, pk):
    """Идеяны авторы, қазіргі иесі және оны алған адам ғана көреді."""
    idea = get_object_or_404(Idea, pk=pk)
    allowed = (user.is_staff or user.pk in (idea.original_author_id, idea.current_owner_id)
               or idea.exchanges.filter(receiver=user).exists())
    if not allowed or _sealed(idea):
        raise Http404
    return idea


def _notify(idea, kind, title, message, sender, hidden=False):
    if idea.original_author and idea.original_author != sender and idea.original_author.username != STARTER:
        Notification.objects.create(user=idea.original_author, notification_type=kind, title=title,
                                    message=message, related_idea=idea, related_user=None if hidden else sender)


def _clean_image(upload):
    """Ассоциация суретін қайта сақтаймыз: файл ішінде суреттен басқа ештеңе қалмайды."""
    from PIL import Image
    if not upload or upload.size > 4 * 1024 * 1024:
        return None
    try:
        image = Image.open(upload)
        if image.format != 'PNG' or image.width * image.height > 4_000_000:
            return None
        buffer = BytesIO()
        image.convert('RGB').save(buffer, 'JPEG', quality=88)
    except Exception:
        return None
    return ContentFile(buffer.getvalue(), name=uuid.uuid4().hex + '.jpg')


def _save_attachment(upload):
    """Файл атын қайтарады; түрі не көлемі жарамаса — None."""
    if not upload.name.lower().endswith(ATTACHMENTS) or upload.size > FILE_MAX:
        return None
    name = uuid.uuid4().hex[:8] + '_' + re.sub(r'[^\w.-]+', '_', upload.name)[-80:]
    return default_storage.save('idea_attachments/' + name, upload).split('/')[-1]


def home(request):
    return render(request, 'spells/home.html')


def register(request):
    if request.method == 'POST':
        nickname   = request.POST.get('nickname','').strip()
        password   = request.POST.get('password','')
        password2  = request.POST.get('password2','')
        first_name = request.POST.get('first_name','').strip()
        last_name  = request.POST.get('last_name','').strip()
        email      = request.POST.get('email','').strip()
        birthdate  = request.POST.get('birthdate','')
        ctx = {'nickname':nickname,'first_name':first_name,
               'last_name':last_name,'email':email,'birthdate':birthdate}
        if not nickname:
            messages.error(request, _t('Никнейм міндетті!'))
            return render(request,'spells/home.html',ctx)
        if not re.fullmatch(r'[\w.-]{3,30}', nickname):
            messages.error(request, _t('Никнейм 3–30 таңба: әріп, сан, _ . -'))
            return render(request,'spells/home.html',ctx)
        if len(password) < 8:
            messages.error(request, _t('Құпиясөз кемінде 8 таңба!'))
            return render(request,'spells/home.html',ctx)
        if password != password2:
            messages.error(request, _t('Құпиясөздер сәйкес емес!'))
            return render(request,'spells/home.html',ctx)
        if User.objects.filter(username__iexact=nickname).exists():
            messages.error(request, _t('Бұл никнейм алынған!'))
            return render(request,'spells/home.html',ctx)
        user = User.objects.create_user(
            username=nickname, password=password,
            first_name=first_name, last_name=last_name, email=email)
        try:
            from .models import UserProfile
            UserProfile.objects.get_or_create(user=user, defaults={
                'nickname': nickname, 'birthdate': birthdate or None,
                'profession': request.POST.get('profession', '').strip()[:100]})
        except Exception:
            pass
        login(request, user)
        return redirect('main')
    return render(request,'spells/home.html')





def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('main')
        else:
            messages.error(request, _t('Логин немесе құпия сөз қате!'))
    return redirect('home')


def user_logout(request):
    logout(request)
    return redirect('home')


@login_required
def main(request):
    return render(request, 'spells/main.html', {'stats': _stats(request.user), 'quote': random.choice(QUOTES)})


@login_required
def create_idea(request):
    if request.method == 'POST' and request.POST.get('skip') == '1':
        return redirect('exchange')

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        error = ''
        if not title or len(title) > 200:
            error = _t('Тақырып пен мазмұнды толтырыңыз')
        elif not 50 <= len(content) <= 5000:
            error = _t('Идея 50 таңбадан кем болмауы керек')
        elif BAD_WORDS.search(title + ' ' + content):
            error = _t('Боқтық сөздер табылды!')
        elif _copy_of(content):
            error = _t('Мұндай идея бар!')
        attachment = ''
        if not error and request.FILES.get('attachment'):
            attachment = _save_attachment(request.FILES['attachment'])
            if not attachment:
                error = _t('Файл түрі жарамайды немесе 10 МБ-тан үлкен')
        ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        if error:
            if ajax:
                return JsonResponse({'status': 'error', 'error': error}, status=400)
            messages.error(request, error)
            return render(request, 'spells/create_idea.html', {'title': title, 'content': content})
        anonymous = request.POST.get('is_anonymous') == '1'
        fields = dict(title=title, content=content, original_author=request.user, current_owner=request.user,
                      status='in_pool', is_validated=True, is_anonymous=anonymous,
                      spell='anonymous' if anonymous else '', image=_clean_image(request.FILES.get('drawing')))
        for attempt in range(5):
            try:
                with transaction.atomic():
                    idea = Idea.objects.create(**fields)
                    first = IdeaVersion.objects.create(idea=idea, version_number=1, title=title, content=content,
                                               modified_by=None if anonymous else request.user,
                                               changes={'commit': 'Бастапқы нұсқа', 'anonymous': anonymous, 'real_author': request.user.username,
                                                        'attachment': attachment})
                    first.sha = git.seal_sha(first)
                    first.save(update_fields=['sha'])
                break
            except IntegrityError:  # екі адам бір сәтте сақтаса, нөмір қайталанып қалуы мүмкін
                if attempt == 4:
                    raise
        request.session['burn'] = True  # алмасу бетінде сбиток бір рет өртенеді
        if ajax:
            return JsonResponse({'status': 'ok', 'redirect_url': reverse('exchange'), 'id': str(idea.pk),
                                 'proof_url': reverse('idea_proof', args=[idea.pk]), 'seal': _seal(request, idea)})
        messages.success(request, _t('Идея қабылданды!'))
        return redirect('exchange')

    return render(request, 'spells/create_idea.html')

@login_required
def idea_detail(request, pk):
    from django.shortcuts import redirect
    return redirect('idea_board', pk=pk)

@login_required
@require_POST
def create_capsule(request):
    """Уақыт капсуласы: идея белгіленген уақытқа дейін мөрленеді."""
    text = request.POST.get('text', '').strip()[:5000]
    try:
        when = parse_datetime(request.POST.get('open_at', ''))
        if when and timezone.is_naive(when):
            when = timezone.make_aware(when)
    except (ValueError, OverflowError):
        when = None
    if not text or not when or when <= timezone.now():
        return JsonResponse({'status': 'error', 'error': _t('Мәтін мен болашақ уақытты көрсетіңіз')}, status=400)
    Idea.objects.create(title=text[:60], content=text, original_author=request.user, current_owner=request.user,
                        status='draft', scheduled_at=when)
    return JsonResponse({'status': 'ok'})


@login_required
def exchange(request):
    """Үш жабық карта, артында авторының суреті. Идея алу үшін алдымен өз идеяңды беру керек."""
    pending = _pending(request.user)
    if pending:
        return redirect('receive_idea', pk=pending.idea_id)
    last = Idea.objects.filter(original_author=request.user, scheduled_at__isnull=True).order_by('-created_at').first()
    ideas = []
    if _credits(request.user) > 0:
        ideas = list(_pool_for(request.user).order_by('?').only('pk', 'image')[:3])
        state = 'cards' if ideas else 'empty'
    else:
        state = 'need_idea'
    request.session['offer'] = [str(i.pk) for i in ideas]
    burn = bool(state == 'cards' and last and request.session.pop('burn', False))
    return render(request, 'spells/exchange.html', {
        'state': state, 'burn': burn, 'last': last,
        # Таңдағанға дейін бетке тек сурет беріледі: атауы, мәтіні, авторы шықпайды
        'cards': [i.image.url if i.image else '' for i in ideas]})


@login_required
@require_POST
def exchange_pick(request, index):
    offer = request.session.pop('offer', [])
    again = JsonResponse({'status': 'error', 'redirect_url': reverse('exchange')}, status=409)
    if _pending(request.user) or index >= len(offer) or _credits(request.user) <= 0:
        return again
    with transaction.atomic():
        # Басқа біреу бұрын алып қойса, update 0 қайтарады
        if not Idea.objects.filter(pk=offer[index], status='in_pool').update(status='assigned'):
            return again
        idea = Idea.objects.get(pk=offer[index])
        Exchange.objects.create(idea=idea, giver=idea.current_owner or idea.original_author or request.user,
                                receiver=request.user, status='pending')
        if idea.original_author and idea.original_author.username == STARTER:
            # Бастапқы идеялар таусылмауы үшін пулға көшірмесі қайтады
            Idea.objects.create(title=idea.title, content=idea.content, original_author=idea.original_author,
                                current_owner=idea.original_author, status='in_pool', is_validated=True)
    return JsonResponse({'status': 'ok', 'title': idea.title, 'content': idea.content, 'kind': idea.kind,
                         'redirect_url': reverse('receive_idea', args=[idea.pk])})


@login_required
def hall(request):
    """Даңқ залы: тек атауы, авторы және саны. Мәтіні ашылмайды."""
    ideas = (Idea.objects.filter(is_validated=True).annotate(score=F('development_count') * 2 + F('exchange_count'))
             .filter(score__gt=0).exclude(original_author__username=STARTER).select_related('original_author').order_by('-score', 'created_at')[:20])
    return render(request, 'spells/hall.html', {'ideas': ideas})


@login_required
def profile(request):
    user = request.user
    p, _ = UserProfile.objects.get_or_create(user=user, defaults={'nickname': user.username})
    if request.POST.get('save') == 'info':
        get = lambda name, size: request.POST.get(name, '').strip()[:size]
        email = get('email', 254)
        try:
            if email:
                validate_email(email)
        except ValidationError:
            messages.error(request, _t('Email қате жазылған'))
            return redirect('profile')
        user.first_name, user.last_name, user.email = get('first_name', 50), get('last_name', 50), email
        p.profession, p.bio = get('profession', 100), get('bio', 500)
        user.save()
        p.save()
        messages.success(request, _t('Сақталды'))
        return redirect('profile')
    if request.POST.get('save') == 'password':
        form = PasswordChangeForm(user, request.POST)
        if form.is_valid():
            update_session_auth_hash(request, form.save())
            messages.success(request, _t('Құпиясөз ауысты'))
        elif 'old_password' in form.errors:
            messages.error(request, _t('Қазіргі құпиясөз қате'))
        else:
            messages.error(request, _t('Жаңа құпиясөздер сәйкес емес немесе тым оңай'))
        return redirect('profile')
    return render(request, 'spells/profile.html', {'p': p, 'stats': _stats(user)})


def rules(request):
    return render(request, 'spells/rules.html', {'kinds': ('original', 'developed', 'collab', 'shadow', 'capsule')})


@login_required
def my_ideas(request):
    now = timezone.now()
    
    # 1. Өзгерістер — біреу тармақ ашқан не бірнеше коммиті бар идеялар
    changed_ideas = []
    for idea in Idea.objects.filter(original_author=request.user).order_by('-updated_at'):
        ver_count = idea.versions.count()
        if ver_count > 1:
            last = idea.versions.select_related('modified_by').last()
            changed_ideas.append({
                'idea': idea,
                'ver_count': ver_count,
                'open_count': idea.branches.filter(status='open').count(),
                'last_author': last.modified_by.username if last.modified_by else _t('Анонимді'),
            })
    changed_ideas.sort(key=lambda x: -x['open_count'])

    # 2. Менің идеяларым — өз + current_owner идеялары
    my_ideas_list = []
    for idea in Idea.objects.filter(
        original_author=request.user,
        scheduled_at__isnull=True
    ).order_by('-created_at'):
        my_ideas_list.append({
            'idea': idea,
            'ver_count': idea.versions.count(),
        })
    # current_owner идеялары (басқа біреудің идеясы)
    received_ideas = []
    for idea in Idea.objects.filter(
        current_owner=request.user, status='owned',
        scheduled_at__isnull=True
    ).exclude(original_author=request.user).order_by('-created_at'):
        received_ideas.append({
            'idea': idea,
            'ver_count': idea.versions.count(),
        })
    
    # 3. Кейінге қалдырылған — scheduled_at бар, уақыты келмеген
    scheduled_ideas = []
    for idea in Idea.objects.filter(
        original_author=request.user,
        scheduled_at__isnull=False
    ).order_by('scheduled_at'):
        scheduled_ideas.append({
            'idea': idea,
            'revealed': idea.scheduled_at <= now,
            'scheduled_at': idea.scheduled_at,
        })
    
    return render(request, 'spells/my_ideas.html', {
        'changed_ideas': changed_ideas,
        'my_ideas_list': my_ideas_list,
        'received_ideas': received_ideas,
        'received_count': len(received_ideas) + len(my_ideas_list),
        'scheduled_ideas': scheduled_ideas,
        'now': now,
    })


@login_required
def receive_idea(request, pk):
    pending = Exchange.objects.filter(receiver=request.user, idea_id=pk, status='pending').exists()
    idea = _visible_idea(request.user, pk)
    first = idea.versions.filter(version_number=1).first()
    return render(request, 'spells/receive_idea.html', {
        'idea': idea, 'pending': pending, 'seal': _seal(request, idea), 'version_count': max(1, idea.versions.filter(branch=None).count()),
        'open_count': idea.branches.filter(status='open').count(), 'people': _shares(idea)[0] if idea.versions.exists() else [],
        'attachment': first.changes.get('attachment') if first else ''})


@login_required
@require_POST
def accept_idea(request, pk):
    item = _pending_or_404(request.user, pk)
    idea = item.idea
    with transaction.atomic():
        item.status = 'completed'
        item.save()
        idea.current_owner = request.user
        idea.status = 'owned'
        idea.exchange_count += 1
        idea.save()
        _notify(idea, 'idea_received', 'Идеяңыз жаңа иесін тапты',
                f'{request.user.username} «{idea.title}» идеяңызды қабылдады', request.user)
    messages.success(request, _t('Идея сіздікі болды!'))
    return redirect('my_ideas')


@login_required
@require_POST
def reject_idea(request, pk):
    item = _pending_or_404(request.user, pk)
    with transaction.atomic():
        idea = item.idea
        if idea.original_author and idea.original_author.username == STARTER:
            idea.delete()  # көшірмесі пулда бар
        else:
            Idea.objects.filter(pk=pk).update(status='in_pool')
            item.delete()
    return redirect('exchange')


def _maintains(user, idea):
    """Негізгі тармаққа автор ғана жаза алады. Идея жаңа иесіне өткен соң ешкім өзгертпейді."""
    return idea.original_author_id == user.pk and idea.status != 'owned' and not _sealed(idea)


def _clean_notes(raw):
    try:
        notes = json.loads(raw[:20000] or '[]')
    except ValueError:
        return []
    if not isinstance(notes, list):
        return []
    # Ник-ат сақталмайды: анонимді белгіде ол сыртқа шығып кетер еді
    return [{'quote': str(n.get('quote', ''))[:300], 'text': str(n.get('text', ''))[:1000]}
            for n in notes[:30] if isinstance(n, dict)]


def _tell(user, kind, title, message, idea, sender=None):
    if user and user.username != STARTER:
        Notification.objects.create(user=user, notification_type=kind, title=title, message=message,
                                    related_idea=idea, related_user=sender)


@login_required
def modify_idea(request, pk):
    """Коммит жазу. Автор негізгі тармаққа, қалғандар өз тармағына жазады."""
    idea = get_object_or_404(Idea, pk=pk)
    user = request.user
    item = Exchange.objects.filter(receiver=user, idea=idea, status='pending').first()
    mine = idea.branches.filter(owner=user, status='open')
    branch = None
    if request.GET.get('branch'):
        branch = mine.filter(pk=_uuid(request.GET['branch'])).first()
        if not branch:
            raise Http404
    elif not item and not _maintains(user, idea):
        # Идея сақталып қойған (артқа қайтты, екі рет басты): көруге құқығы бар адамды тарих бетіне апарамыз
        _visible_idea(user, pk)
        text = (request.POST.get('content') or '').replace('\r\n', '\n').strip()[:5000]
        if not (text and idea.versions.filter(content=text).exists()):
            messages.info(request, _t('Бұл идеяны қазір өзгерте алмайсың. Тарихы осы бетте.'))
        return redirect('idea_board', pk=pk)
    if _sealed(idea) or (branch and idea.status == 'owned'):
        raise Http404
    to_main = not item and not branch
    git.root(idea)
    # Жаңа тармақты негізгіден де, басқа ашық тармақтан да бастауға болады
    heads = [{'branch': b, 'commit': git.head(idea, b)} for b in [None, *idea.branches.filter(status='open')]]
    base = git.head(idea, branch)
    if item and not branch:
        wanted = _uuid(request.POST.get('base') or request.GET.get('base') or '')
        base = next((h['commit'] for h in heads if h['commit'].pk == wanted), base)

    def page(draft=None):
        return render(request, 'spells/modify_idea.html', {
            'idea': idea, 'base': base, 'draft': base.content if draft is None else draft, 'to_main': to_main,
            'branch': branch, 'heads': heads if item and not branch else [], 'message': request.POST.get('commit_message', ''),
            'base_name': branch.name if branch else next((h['branch'].name for h in heads if h['branch'] and h['commit'] == base), '')})

    if request.method != 'POST':
        return page()
    content = (request.POST.get('content') or '').replace('\r\n', '\n').strip()[:5000]
    message = (request.POST.get('commit_message') or '').strip()[:200] or 'Өзгеріс'
    anonymous = request.POST.get('is_anonymous') == '1' or bool(branch and branch.is_anonymous) or (to_main and idea.is_anonymous)
    notes = _clean_notes(request.POST.get('comments_json', '[]'))
    if (branch or to_main) and str(base.pk) != request.POST.get('base'):
        messages.error(request, _t('Бұл тармаққа жаңа коммит түсіпті. Мәтініңді соған қарап қайта сақта'))
        return page(content)
    if not content or BAD_WORDS.search(content + ' ' + message):
        messages.error(request, _t('Боқтық сөздер табылды!') if content else _t('Мәтін бос болмауы керек'))
        return page(content)
    attachment = ''
    if request.FILES.get('attachment'):
        attachment = _save_attachment(request.FILES['attachment'])
        if not attachment:
            messages.error(request, _t('Файл түрі жарамайды немесе 10 МБ-тан үлкен'))
            return page(content)
    if content == base.content.strip() and not notes and not attachment:
        messages.info(request, _t('Өзгеріс жоқ.'))
        return page(content)
    with transaction.atomic():
        if item and not branch:
            branch = git.new_branch(idea, base, user, anonymous, request.POST.get('branch_name', ''))
        saved = git.commit(idea, base, content, user, anonymous, message, branch, comments=notes, attachment=attachment)
        if item:
            # Дамытқан адам идеяны өзіне ала алмайды: идея пулға қайтады, тармақ авторын күтеді
            item.status = 'developed'
            item.save()
            Idea.objects.filter(pk=idea.pk).update(status='in_pool', development_count=F('development_count') + 1)
            idea.refresh_from_db()
            _notify(idea, 'idea_developed', 'Идеяңыз дамытылды', f'«{idea.title}»: {branch.name}', user, anonymous)
            if not idea.original_author or idea.original_author.username == STARTER:
                # Қарап шығатын автор жоқ: қайшылық болмаса, тармақ бірден біріктіріледі
                ready = git.resolve(git.plan(branch)[2])
                if ready:
                    git.merge(branch, ready, idea.original_author, False)
        elif branch:
            _notify(idea, 'idea_developed', 'Идеяңыз дамытылды', f'«{idea.title}»: {branch.name}', user, anonymous)
    messages.success(request, _t('Коммит сақталды!'))
    return redirect(reverse('idea_board', args=[idea.pk]) + '?new=' + saved.sha[:7])


@login_required
def merge_branch(request, pk, branch_pk):
    """Автор тармақты қарап шығады: біріктіреді не жабады."""
    idea = get_object_or_404(Idea, pk=pk)
    branch = get_object_or_404(Branch.objects.select_related('owner'), pk=branch_pk, idea=idea)
    if not _maintains(request.user, idea):
        raise Http404
    if branch.status != 'open':
        return redirect('idea_board', pk=pk)
    ours, theirs, parts, base = git.plan(branch)
    conflicts = sum(isinstance(p, dict) for p in parts)
    author = None if idea.is_anonymous else request.user
    if request.method == 'POST':
        if request.POST.get('action') == 'close':
            branch.close('closed')
            _tell(branch.owner, 'branch_closed', 'Тармағың жабылды', f'«{idea.title}»: {branch.name}', idea, author)
            messages.info(request, _t('Тармақ жабылды. Ол тарихта қалады'))
            return redirect('idea_board', pk=pk)
        if request.POST.get('heads') != f'{ours.sha}:{theirs.sha}':
            messages.error(request, _t('Тармақ жаңарып кетті, қайта қарап шық'))
            return redirect('merge_branch', pk=pk, branch_pk=branch_pk)
        content = git.resolve(parts, {n: request.POST.get(f'c{n}') for n in range(conflicts)})
        if not content or len(content) > 5000:
            messages.error(request, _t('Мәтін 5000 таңбадан асты') if content else _t('Әр қайшылықта бір нұсқаны таңда'))
            return redirect('merge_branch', pk=pk, branch_pk=branch_pk)
        with transaction.atomic():
            saved = git.merge(branch, content, request.user, idea.is_anonymous)
            _tell(branch.owner, 'branch_merged', 'Тармағың біріктірілді', f'«{idea.title}»: {branch.name}', idea, author)
        messages.success(request, _t('Тармақ негізгі идеяға біріктірілді!'))
        return redirect(reverse('idea_board', args=[pk]) + '?new=' + saved.sha[:7])
    n, view = 0, []
    for part in parts:
        if isinstance(part, dict):
            view.append({'n': n, **part})
            n += 1
        else:
            view.append({'text': part})
    commits = [_commit_row(c) for c in idea.versions.filter(branch=branch).select_related('modified_by', 'parent')]
    return render(request, 'spells/idea_merge.html', {
        'idea': idea, 'branch': branch, 'ours': ours, 'theirs': theirs, 'parts': view, 'conflicts': conflicts, 'commits': commits,
        'stat': git.stat(base.content, theirs.content)})


@login_required
@require_POST
def revert_idea(request, pk, version_pk):
    """Ескі нұсқаға қайту. Тарих өшпейді: ескі мәтін жаңа коммит болып қосылады."""
    idea = get_object_or_404(Idea, pk=pk)
    if not _maintains(request.user, idea):
        raise Http404
    old = get_object_or_404(IdeaVersion, pk=version_pk, idea=idea)
    current = git.head(idea)
    if old.content == current.content:
        messages.info(request, _t('Өзгеріс жоқ.'))
        return redirect('idea_board', pk=pk)
    with transaction.atomic():
        saved = git.commit(idea, current, old.content, request.user, idea.is_anonymous, 'Қайтару', kind='revert', name=old.sha[:7])
    messages.success(request, _t('Ескі нұсқа қайтарылды'))
    return redirect(reverse('idea_board', args=[pk]) + '?new=' + saved.sha[:7])


@login_required
def idea_history(request, pk):
    return redirect('idea_board', pk=pk)


@login_required
def exchange_list(request):
    exchanges = Exchange.objects.filter(receiver=request.user).exclude(status='pending').select_related('idea').order_by('-created_at')
    return render(request, 'spells/exchange_list.html', {'exchanges': exchanges})


@login_required
def notifications(request):
    notifs = list(Notification.objects.filter(user=request.user).select_related('related_idea', 'related_user')[:100])
    for n in notifs:
        n.fresh = not n.is_read
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return render(request, 'spells/notifications.html', {'notifs': notifs})


def idea_proof(request, pk):
    idea = get_object_or_404(Idea, pk=pk)
    if _sealed(idea):
        raise Http404
    sha256_hash = hashlib.sha256(
        f"{idea.id}{idea.title}{idea.content}{idea.created_at}".encode()
    ).hexdigest()
    return render(request, 'spells/idea_proof.html', {'idea': idea, 'sha256_hash': sha256_hash, 'seal': _seal(request, idea)})


def idea_proof_pdf(request, pk):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from io import BytesIO
    from django.http import HttpResponse
    idea = get_object_or_404(Idea, pk=pk)
    if _sealed(idea):
        raise Http404
    from django.conf import settings
    pdfmetrics.registerFont(TTFont('DejaVu', str(settings.BASE_DIR / 'static/fonts/DejaVuSans.ttf')))
    F = 'DejaVu'
    sha256_hash = hashlib.sha256(
        f"{idea.id}{idea.title}{idea.content}{idea.created_at}".encode()
    ).hexdigest()
    author_name = idea.author_label
    short_id = str(idea.id)[:8].upper()
    short_title = idea.title[:40] + '...' if len(idea.title) > 40 else idea.title
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    w, h = A4
    p.setFillColor(HexColor('#050508'))
    p.rect(0, 0, w, h, fill=1, stroke=0)
    p.saveState()
    p.translate(w/2, h/2)
    p.rotate(45)
    p.setFillColor(HexColor('#c9a227'))
    p.setFillAlpha(0.05)
    p.setFont(F, 52)
    p.drawCentredString(0, 0, "IDEASPELL")
    p.restoreState()
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(2)
    p.rect(25, 25, w-50, h-50, fill=0, stroke=1)
    p.setLineWidth(0.5)
    p.rect(32, 32, w-64, h-64, fill=0, stroke=1)
    p.setFillColor(HexColor('#c9a227'))
    p.setFont(F, 26)
    p.drawCentredString(w/2, h-80, "IDEASPELL")
    p.setFillColor(HexColor('#a0832a'))
    p.setFont(F, 9)
    p.drawCentredString(w/2, h-97, "DIGITAL REGISTRY — OFFICIAL OWNERSHIP CERTIFICATE")
    p.setFillColor(HexColor('#0d2a0d'))
    p.roundRect(w/2-110, h-130, 220, 24, 4, fill=1, stroke=0)
    p.setStrokeColor(HexColor('#4CAF50'))
    p.setLineWidth(0.8)
    p.roundRect(w/2-110, h-130, 220, 24, 4, fill=0, stroke=1)
    p.setFillColor(HexColor('#4CAF50'))
    p.setFont(F, 8)
    p.drawCentredString(w/2, h-114, "VERIFIED BY IDEASPELL REGISTRY")
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(0.5)
    p.line(50, h-148, w-50, h-148)
    p.setFillColor(HexColor('#0a0818'))
    p.roundRect(50, h-210, w-100, 48, 4, fill=1, stroke=0)
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(0.5)
    p.roundRect(50, h-210, w-100, 48, 4, fill=0, stroke=1)
    p.setFillColor(HexColor('#a0832a'))
    p.setFont(F, 7)
    p.drawCentredString(w/2, h-168, "IDEA TITLE")
    p.setFillColor(HexColor('#ffd700'))
    p.setFont(F, 13)
    p.drawCentredString(w/2, h-188, short_title)
    p.setFillColor(HexColor('#0a0818'))
    p.roundRect(50, h-310, w-100, 85, 4, fill=1, stroke=0)
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(0.3)
    p.roundRect(50, h-310, w-100, 85, 4, fill=0, stroke=1)
    rows = [
        ("Idea ID:", short_id),
        ("Автор:", author_name),
        ("Тіркелген күні:", idea.created_at.strftime('%d.%m.%Y')),
        ("Тіркелген уақыты:", idea.created_at.strftime('%H:%M') + " UTC+5"),
    ]
    y_row = h - 238
    for label, value in rows:
        p.setFillColor(HexColor('#a0832a'))
        p.setFont(F, 8)
        p.drawString(70, y_row, label)
        p.setFillColor(HexColor('#ffffff'))
        p.setFont(F, 8)
        p.drawString(210, y_row, str(value))
        y_row -= 18
    p.setFillColor(HexColor('#0a0818'))
    p.roundRect(50, h-500, w-100, 175, 4, fill=1, stroke=0)
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(0.3)
    p.roundRect(50, h-500, w-100, 175, 4, fill=0, stroke=1)
    p.setFillColor(HexColor('#a0832a'))
    p.setFont(F, 7)
    p.drawCentredString(w/2, h-338, "РЕСМИ РАСТАУ МӘТІНІ")
    lines = [
        "Осы сертификатпен IdeaSpell Digital Registry жүйесі",
        "Қазақстан Республикасының қолданыстағы заңнамасына сәйкес",
        f"(ID: {short_id}) бірегей тіркеу нөмірімен тіркелген",
        f"«{short_title}» атты цифрлық идеяның",
        f"{author_name} тұлғасына тиесілі екенін",
        "және IdeaSpell платформасының ішкі интеллектуалдық",
        "электрондық реестрінде уақыт белгісімен (timestamp)",
        "ресми түрде бекітілгенін растайды.",
        "",
        "Аталған тіркеу жазбасы криптографиялық SHA-256",
        "бақылау коды арқылы қорғалған және жүйеде",
        "өзгертілмейтін цифрлық дерек ретінде сақталады.",
        "",
        "Бұл құжат IdeaSpell платформасында тіркелген",
        "цифрлық авторлық құқық фактісін растау мақсатында берілді.",
    ]
    y_text = h - 358
    for line in lines:
        p.setFillColor(HexColor('#d4c5a0'))
        p.setFont(F, 8)
        p.drawCentredString(w/2, y_text, line)
        y_text -= 13
    p.setFillColor(HexColor('#0a0818'))
    p.roundRect(50, h-558, w-100, 42, 4, fill=1, stroke=0)
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(0.3)
    p.roundRect(50, h-558, w-100, 42, 4, fill=0, stroke=1)
    p.setFillColor(HexColor('#a0832a'))
    p.setFont(F, 7)
    p.drawString(65, h-522, "SHA-256:")
    p.setFillColor(HexColor('#ffd700'))
    p.setFont(F, 7)
    p.drawString(115, h-522, sha256_hash[:45] + "...")
    p.setFillColor(HexColor('#888888'))
    p.setFont(F, 6.5)
    p.drawString(65, h-536, sha256_hash[45:] + "  [INTEGRITY VERIFIED]")
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(1.2)
    p.circle(w/2, h-615, 38, fill=0, stroke=1)
    p.circle(w/2, h-615, 33, fill=0, stroke=1)
    p.setFillColor(HexColor('#c9a227'))
    p.setFont(F, 8)
    p.drawCentredString(w/2, h-613, "IDEASPELL")
    p.setFont(F, 6)
    p.drawCentredString(w/2, h-623, "DIGITAL REGISTRY")
    p.setStrokeColor(HexColor('#c9a227'))
    p.setLineWidth(0.4)
    p.line(50, 75, w-50, 75)
    p.setFillColor(HexColor('#a0832a'))
    p.setFont(F, 7)
    p.drawCentredString(w/2, 62, "Электрондық верификация: " + request.build_absolute_uri(f'/proof/{idea.pk}/'))
    p.drawCentredString(w/2, 50, f"IdeaSpell Digital Registry © {idea.created_at.strftime('%Y')} | {request.get_host()}")
    p.drawCentredString(w/2, 38, f"Тіркелген күні: {idea.created_at.strftime('%d.%m.%Y %H:%M')} UTC+5")
    p.showPage()
    p.save()
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="IdeaSpell_Certificate_{short_id}.pdf"'
    return response


@login_required
def ideaspell_board(request):
    return redirect('my_ideas')


def _message(v):
    """Коммит хабары. Дайын мәтіндер қолданушының тіліне аударылады."""
    ch = v.changes or {}
    text = _t(ch.get('commit') or 'Өзгеріс')
    return f"{text}: {ch['name']}" if ch.get('name') else text


def _commit_row(v):
    ch = v.changes or {}
    hidden = ch.get('anonymous') or not v.modified_by
    author = _t('Анонимді') if hidden else v.modified_by.username
    added, removed = git.stat(v.parent.content if v.parent else '', v.content)
    return {
        'id': str(v.pk), 'sha': v.sha, 'n': v.version_number, 'message': _message(v), 'author': author,
        'letter': '?' if hidden else author[:1].upper(), 'kind': ch.get('kind') or ('commit' if v.parent_id else 'root'),
        'date': timezone.localtime(v.created_at).strftime('%d.%m.%Y %H:%M'), 'added': added, 'removed': removed,
        'content': v.content, 'parent': str(v.parent_id or ''), 'merge': str(v.merge_parent_id or ''), 'branch': str(v.branch_id or ''),
        'notes': [{'quote': n.get('quote', ''), 'text': n.get('text', '')} for n in ch.get('comments') or [] if isinstance(n, dict)],
        'file': default_storage.url('idea_attachments/' + ch['attachment']) if ch.get('attachment') else ''}


def _shares(idea):
    """Мәтіннің әр бөлігін кім жазғаны және авторлардың үлесі."""
    people, parts = {}, []
    for word, v in git.blame(idea):
        ch = v.changes or {}
        hidden = ch.get('anonymous') or not v.modified_by
        key = (bool(hidden), ch.get('real_author') or '') if hidden else (False, v.modified_by.username)
        who = people.setdefault(key, {'n': len(people), 'name': _t('Анонимді') if hidden else v.modified_by.username, 'words': 0})
        who['words'] += 1
        if parts and parts[-1]['v'] == v.pk:
            parts[-1]['text'] += word
        else:
            parts.append({'v': v.pk, 'who': who['n'], 'c': who['n'] % 7, 'name': who['name'], 'text': word, 'title': f'{v.sha[:7]} · {who["name"]} · {_message(v)}'})
    total = sum(p['words'] for p in people.values()) or 1
    for p in people.values():
        p['percent'], p['c'], p['letter'] = round(p['words'] * 100 / total), p['n'] % 7, '?' if p['name'] == _t('Анонимді') else p['name'][:1].upper()
    return sorted(people.values(), key=lambda p: -p['words']), parts


@login_required
def idea_board_pk(request, pk):
    """Идеяның Git беті: тармақтар, коммиттер тізімі және «кім жазды»."""
    idea = _visible_idea(request.user, pk)
    git.root(idea)
    commits = [_commit_row(v) for v in idea.versions.select_related('modified_by', 'parent').order_by('version_number')]
    main_head, own, color = git.head(idea), None, {'': 0}
    pending = Exchange.objects.filter(receiver=request.user, idea=idea, status='pending').exists()
    branches = []
    for i, b in enumerate(idea.branches.select_related('owner')):
        color[str(b.pk)] = i % 6 + 1
        hidden = b.is_anonymous or not b.owner
        row = {'id': str(b.pk), 'color': i % 6 + 1, 'name': b.name, 'status': b.status, 'author': _t('Анонимді') if hidden else b.owner.username,
               'commits': sum(c['branch'] == str(b.pk) for c in commits), 'head': str(git.head(idea, b).pk)}
        branches.append(row)
        if b.status == 'open' and b.owner_id == request.user.pk and idea.status != 'owned':
            own = row
    names = {b['id']: b['name'] for b in branches}
    for c in commits:
        c['color'], c['branch_name'] = color[c['branch']], names.get(c['branch'], '')
    maintains = _maintains(request.user, idea)
    people, parts = _shares(idea)
    return render(request, 'spells/idea_git.html', {
        'idea': idea, 'commits': list(reversed(commits)), 'branches': branches, 'people': people, 'parts': parts,
        'open_branches': [b for b in branches if b['status'] == 'open'], 'maintains': maintains, 'own': own, 'pending': pending,
        'data': {'commits': commits, 'branches': branches, 'head': str(main_head.pk), 'can_revert': maintains, 'new': request.GET.get('new', '')[:7],
                 'revert_url': reverse('revert_idea', args=[idea.pk, uuid.UUID(int=0)])}})
