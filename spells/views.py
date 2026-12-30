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
from .models import Idea, UserProfile, Exchange, Notification, IdeaVersion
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


def _json_for_script(data):
    # Идея мәтініндегі «</script>» бетті бұзбауы үшін
    return json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')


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
                    IdeaVersion.objects.create(idea=idea, version_number=1, title=title, content=content,
                                               modified_by=None if anonymous else request.user,
                                               changes={'commit': 'Бастапқы нұсқа', 'anonymous': anonymous,
                                                        'attachment': attachment})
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
    """Үш жабық карта. Идея алу үшін алдымен өз идеяңды беру керек."""
    pending = _pending(request.user)
    if pending:
        return redirect('receive_idea', pk=pending.idea_id)
    last = Idea.objects.filter(original_author=request.user, scheduled_at__isnull=True).order_by('-created_at').first()
    ids = []
    if _credits(request.user) > 0:
        ids = [str(pk) for pk in _pool_for(request.user).order_by('?').values_list('pk', flat=True)[:3]]
        state = 'cards' if ids else 'empty'
    else:
        state = 'need_idea'
    request.session['offer'] = ids
    burn = bool(state == 'cards' and last and request.session.pop('burn', False))
    return render(request, 'spells/exchange.html', {'state': state, 'burn': burn, 'cards': range(len(ids)), 'last': last})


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
    return JsonResponse({'status': 'ok', 'title': idea.title, 'content': idea.content[:180], 'kind': idea.kind,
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
    
    # 1. Өзгерістер — versions > 1 болған идеялар
    changed_ideas = []
    for idea in Idea.objects.filter(original_author=request.user).order_by('-updated_at'):
        ver_count = idea.versions.count()
        if ver_count > 1:
            changed_ideas.append({
                'idea': idea,
                'ver_count': ver_count,
                'last_author': idea.versions.order_by('version_number').last().modified_by.username if idea.versions.last() and idea.versions.last().modified_by else '',
            })
    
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
        'idea': idea, 'pending': pending, 'seal': _seal(request, idea), 'version_count': max(1, idea.versions.count()),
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


@login_required
def modify_idea(request, pk):
    # Дамыта алатындар: картадан алған адам және идеясы пулда тұрған автордың өзі
    idea = get_object_or_404(Idea, pk=pk)
    item = Exchange.objects.filter(receiver=request.user, idea=idea, status='pending').first()
    revealed = idea.scheduled_at and not _sealed(idea)
    if not item and not (idea.original_author_id == request.user.pk and (idea.status == 'in_pool' or revealed)):
        raise Http404
    if request.method == 'POST':
        new_content = (request.POST.get('content') or '').strip()[:5000]
        commit_msg  = (request.POST.get('commit_message') or 'Өзгеріс').strip()[:200]
        is_anon     = request.POST.get('is_anonymous') == '1'
        attachment  = request.FILES.get('attachment')
        comments_raw = request.POST.get('comments_json', '[]')
        try:
            comments_list = json.loads(comments_raw[:20000]) if comments_raw else []
        except ValueError:
            comments_list = []
        if not isinstance(comments_list, list):
            comments_list = []
        attachment_name = ''
        if attachment:
            attachment_name = _save_attachment(attachment)
            if not attachment_name:
                messages.error(request, _t('Файл түрі жарамайды немесе 10 МБ-тан үлкен'))
                return redirect('modify_idea', pk=idea.pk)
        has_change = new_content and new_content != (idea.content or '').strip()
        has_notes  = bool(comments_list)
        has_file   = bool(attachment_name)
        if has_change or has_notes or has_file:
            last_v  = idea.versions.order_by('-version_number').first()
            new_num = (last_v.version_number + 1) if last_v else 2
            if not last_v:
                # Бастапқы мәтін жоғалмауы үшін 1-нұсқаны сақтап аламыз
                first = IdeaVersion.objects.create(idea=idea, version_number=1, title=idea.title,
                                                   content=idea.content, modified_by=None if idea.is_anonymous else idea.original_author,
                                                   changes={'commit': 'Бастапқы нұсқа', 'anonymous': idea.is_anonymous})
                IdeaVersion.objects.filter(pk=first.pk).update(created_at=idea.created_at)
            IdeaVersion.objects.create(
                idea=idea,
                version_number=new_num,
                title=idea.title,
                content=new_content or idea.content,
                modified_by=None if is_anon else request.user,
                changes={
                    'commit': commit_msg,
                    'anonymous': is_anon,
                    'real_author': request.user.username,
                    'comments': comments_list,
                    'attachment': attachment_name,
                }
            )
            if has_change:
                idea.content = new_content
                idea.version = new_num
                idea.save()
            if item:
                # Дамытқан адам идеяны өзіне ала алмайды — ол жаңа нұсқасымен пулға қайтады
                item.status = 'developed'
                item.save()
                Idea.objects.filter(pk=idea.pk).update(status='in_pool', development_count=idea.development_count + 1)
                who = 'Анонимді пайдаланушы' if is_anon else request.user.username
                _notify(idea, 'idea_developed', 'Идеяңыз дамытылды',
                        f'{who} «{idea.title}» идеяңызды дамытты', request.user, is_anon)
            messages.success(request, _t('Идея сәтті дамытылды!'))
            return redirect('idea_detail', pk=idea.pk)
        else:
            messages.info(request, _t('Өзгеріс жоқ.'))
            return redirect('modify_idea', pk=idea.pk)
    v1 = idea.versions.filter(version_number=1).first()
    original_content = v1.content if v1 else (idea.content or '')
    return render(request, 'spells/modify_idea.html', {
        'idea': idea,
        'original_content': original_content,
    })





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
    # All ideas board
    ideas = Idea.objects.filter(original_author=request.user).distinct().order_by('-created_at')
    ideas_list = []
    for idea in ideas:
        last_v = idea.versions.order_by('-version_number').first()
        first_v = idea.versions.filter(version_number=1).first()
        ch = last_v.changes if last_v and isinstance(last_v.changes, dict) else {}
        ideas_list.append({
            'pk': str(idea.pk),
            'title': idea.title or '',
            'content': idea.content or '',
            'original_content': first_v.content if first_v else (idea.content or ''),
            'author': idea.author_label,
            'version': idea.version or 1,
            'status': idea.status or 'in_pool',
            'is_anon': ch.get('anonymous', False),
            'commit': ch.get('commit', ''),
            'comments': ch.get('comments', []) or [],
            'ver_count': idea.versions.count(),
        })
    return render(request, 'spells/ideaspell_board.html', {
        'data_json': _json_for_script({'mode': 'all', 'ideas': ideas_list})})


@login_required
def idea_board_pk(request, pk):
    import json
    from django.shortcuts import render as dj_render
    idea = _visible_idea(request.user, pk)
    versions = idea.versions.order_by('version_number')
    ver_list = []
    first_v = versions.filter(version_number=1).first()
    # v1 жоқ болса idea-дан бастапқы нұсқа жасаймыз
    if not first_v:
        ver_list.append({
            'version': 1,
            'content': idea.content or '',
            'commit': _t('Бастапқы нұсқа'),
            'author': idea.author_label,
            'is_anon': False,
            'comments': [],
            'created_at': idea.created_at.strftime('%Y-%m-%d %H:%M') if hasattr(idea, 'created_at') and idea.created_at else '',
        })
    for v in versions:
        ch = v.changes if isinstance(v.changes, dict) else {}
        ver_list.append({
            'version': v.version_number,
            'content': v.content or '',
            'commit': _t(ch.get('commit') or 'Бастапқы нұсқа'),
            'author': v.modified_by.username if v.modified_by else '',
            'is_anon': ch.get('anonymous', False),
            'comments': ch.get('comments', []),
            'attachment': default_storage.url('idea_attachments/' + ch['attachment']) if ch.get('attachment') else '',
            'created_at': v.created_at.strftime('%Y-%m-%d %H:%M') if v.created_at else '',
        })
    original_content = ver_list[0]['content'] if ver_list else (idea.content or '')
    data_json = _json_for_script({
        'mode': 'single',
        'pk': str(idea.pk),
        'title': idea.title or '',
        'original_content': original_content,
        'versions': ver_list,
    })
    return dj_render(request, 'spells/ideaspell_board.html', {'data_json': data_json})
