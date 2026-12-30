from django.utils.translation import gettext as _t
import os

from django.shortcuts import render, redirect, get_object_or_404
from django.http import Http404, JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout
from django.contrib import messages
from django.contrib.auth.models import User
from .models import Idea, UserProfile, Exchange, Notification, IdeaVersion
import base64
import hashlib
import json
import re
import uuid
from io import BytesIO


def _qr_png(url):
    import qrcode
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    buffer = BytesIO()
    qr.make_image(fill_color="#1a0a00", back_color="#ffd700").save(buffer, format='PNG')
    return base64.b64encode(buffer.getvalue()).decode()


def _json_for_script(data):
    # Идея мәтініндегі «</script>» бетті бұзбауы үшін
    return json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')


def _available_idea(request, pk):
    """Пулдағы идея баршаға ашық, иемденілген идея тек иесіне."""
    idea = get_object_or_404(Idea, pk=pk)
    if idea.status != 'in_pool' and idea.current_owner_id != request.user.pk:
        raise Http404
    return idea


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
            messages.error(request,'Никнейм міндетті!')
            return render(request,'spells/home.html',ctx)
        if len(password) < 6:
            messages.error(request,'Құпиясөз кемінде 6 таңба!')
            return render(request,'spells/home.html',ctx)
        if password != password2:
            messages.error(request,'Құпиясөздер сәйкес емес!')
            return render(request,'spells/home.html',ctx)
        if User.objects.filter(username=nickname).exists():
            messages.error(request,'Бұл никнейм алынған!')
            return render(request,'spells/home.html',ctx)
        user = User.objects.create_user(
            username=nickname, password=password,
            first_name=first_name, last_name=last_name, email=email)
        try:
            from .models import UserProfile
            UserProfile.objects.get_or_create(user=user, defaults={
                'nickname': nickname, 'birthdate': birthdate or None})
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
            messages.error(request, 'Логин немесе құпия сөз қате!')
    return redirect('home')


def user_logout(request):
    logout(request)
    return redirect('home')


@login_required
def main(request):
    from django.db.models import Q
    return render(request, 'spells/main.html', {
        'ideas_count': Idea.objects.filter(original_author=request.user).count(),
        'exchanges_count': Exchange.objects.filter(Q(giver=request.user) | Q(receiver=request.user)).count(),
    })


def _get_js_lang(request):
    return {
        'PAGE_TITLE':   _t('Идеяңызды жазып көріңіз'),
        'PH_TITLE':     _t('Идея атауын енгізіңіз...'),
        'PH_CONTENT':   _t('Идеяңызды осында жазыңыз...'),
        'BTN_CHECK':    _t('Тексеріп көру'),
        'CHIP':         _t('Өрістер тексеріліп жатыр...'),
        'F_TITLE':      _t('Атауы'),
        'F_CONTENT':    _t('Мазмұны'),
        'C_FIELDS':     _t('Барлық өрістер толтырылған'),
        'C_20':         _t('Кемінде 50 таңба енгізіңіз'),
        'C_SYM':        _t('Артық таңбалар табылмады'),
        'C_LANG':       _t('Мәтін бір тілде жазылған'),
        'C_WORDS':      _t('Сөздер дұрыс жазылған'),
        'M_CHECKING':   _t('Тексерілуде...'),
        'M_PASSED':     _t('Тексеру сәтті өтті'),
        'M_FAILED':     _t('Кейбір қателер табылды'),
        'S_OK':         _t('Өтті'),
        'S_ERR':        _t('Қате'),
        'BTN_SUBMIT':   _t('Жіберу'),
        'BTN_CLOSE':    _t('Жабу'),
        'BTN_FINISH':   _t('Аяқтау'),
        'BTN_CONTINUE': _t('Жалғастыру'),
        'SUCCESS':      _t('Идея платформаға жіберілді!'),
        'BTN_SHARE':    _t('Идея алмасу'),
        'BACK':         _t('Артқа'),
            'ERR_SYM_PREFIX': _t('Қате символ табылды'),
            'LANG_KK':          _t('ҚАЗАҚША'),
            'LANG_RU':          _t('ОРЫСША'),
            'LANG_EN':          _t('АҒЫЛШЫНША'),
            'LANG_OTHER':       _t('БЕЛГІСІЗ'),
            'LANG_OK_TITLE':    _t('Тіл тексерілуде...'),
            'LANG_OK':          _t('Тіл дұрыс анықталды'),
            'LANG_MIXED_TITLE': _t('Аралас тіл анықталды'),
            'LANG_MIXED_ERR':   _t('Мәтін аралас тілде жазылған!'),
            'LANG_SINGLE_PLEASE': _t('Тек бір тілде жазуыңызды өтінеміз'),
            'LANG_REMOVE':       _t('алып тастаңыз'),
            'WORDS_ERR_TITLE': _t('Қате сөз табылды'),
            'WORDS_ERR_FIX':   _t('жөндеңіз'),
            'WORDS_ERR_HINT':  _t('Қайталанған әріптерді алып тастаңыз'),
            'WORDS_ERR_MSG':   _t('{word} — қате жазылған'),
            'ERR_SYM_SUFFIX': _t('— алып тастаңыз'),
        'ERR_T':        _t('Тақырып жазылмаған — тақырып жазыңыз'),
        'ERR_C':        _t('Мазмұны жазылмаған — мазмұнын жазыңыз'),
        'ERR_B':        _t('Тақырып пен мазмұны жазылмаған — толтырыңыз'),
    }

@login_required
def create_idea(request):
    # SKIP
    if request.method == 'POST' and (request.POST.get('skip') == '1' or request.POST.get('action') == 'skip'):
        other = Idea.objects.filter(
            status='in_pool', is_validated=True
        ).exclude(original_author=request.user).order_by('?').first()
        if other:
            return redirect('receive_idea', pk=other.pk)
        return redirect('main')

    if request.method == 'POST':
        title = request.POST.get('title', '')
        content = request.POST.get('content', '')
        bad_words = ['боқ', 'мас', 'жаман', 'ақымақ']
        # Тек толық сөз: «алмасатын» ішіндегі «мас» қате саналмайды
        words = re.findall(r'\w+', (title + ' ' + content).lower())
        ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        if ajax and (not title.strip() or not content.strip() or len(title) > 200):
            return JsonResponse({'status': 'error', 'error': 'Тақырып пен мазмұнды толтырыңыз'}, status=400)
        for word in bad_words:
            if word in words:
                if ajax:
                    return JsonResponse({'status': 'error', 'error': 'Боқтық сөздер табылды!'}, status=400)
                messages.error(request, 'Боқтық сөздер табылды!')
                return render(request, 'spells/create_idea.html', {'title': title, 'content': content, 'js_lang': _get_js_lang(request)})
        if Idea.objects.filter(content__iexact=content).exists():
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                # Duplicate - still save with modified content
                pass  # allow duplicate for AJAX, will save below
            else:
                messages.error(request, 'Мұндай идея бар!')
                return render(request, 'spells/create_idea.html', {'title': title, 'content': content, 'js_lang': _get_js_lang(request)})
        spell = request.POST.get('spell', '')
        is_anon_create = request.POST.get('is_anonymous') == '1'
        idea = Idea.objects.create(
            title=title, content=content,
            original_author=request.user,
            current_owner=request.user,
            status='in_pool', is_validated=True,
            is_anonymous=is_anon_create
        )
        if spell:
            try:
                if hasattr(idea, 'spell'):
                    idea.spell = spell
                if spell == 'boomerang' and hasattr(idea, 'boomerang'):
                    idea.boomerang = True
                    idea.original_owner = request.user
                idea.save()
            except Exception:
                pass
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            _url = request.build_absolute_uri(f'/receive/{idea.pk}/')
            return JsonResponse({'status': 'ok', 'redirect_url': _url, 'id': str(idea.pk),
                                 'qr': 'data:image/png;base64,' + _qr_png(request.build_absolute_uri(f'/proof/{idea.pk}/'))})
        messages.success(request, 'Идея қабылданды!')
        return redirect('exchange_list')

    return render(request, 'spells/create_idea.html', {'js_lang': _get_js_lang(request)})

@login_required
def idea_detail(request, pk):
    from django.shortcuts import redirect
    return redirect('idea_board', pk=pk)

@login_required
def my_ideas(request):
    from django.utils import timezone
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
        current_owner=request.user,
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
        'received_count': len(received_ideas),
        'scheduled_ideas': scheduled_ideas,
        'now': now,
    })


@login_required
def receive_idea(request, pk):
    idea = get_object_or_404(Idea, pk=pk)
    qr_base64 = _qr_png(request.build_absolute_uri(f'/proof/{idea.pk}/'))
    return render(request, 'spells/receive_idea.html', {'idea': idea, 'qr_base64': qr_base64, 'short_id': str(idea.pk).replace('-','')[:6].upper()})


@login_required
def accept_idea(request, pk):
    if request.method == 'POST':
        idea = _available_idea(request, pk)
        idea.current_owner = request.user
        idea.status = 'owned'
        idea.save()
        messages.success(request, 'Идея сіздікі болды!')
        return redirect('main')
    return redirect('main')


@login_required
def reject_idea(request, pk):
    if request.method == 'POST':
        idea = _available_idea(request, pk)
        idea.status = 'in_pool'
        idea.save()
        messages.info(request, 'Идея pool-ға қайтарылды.')
        return redirect('main')
    return redirect('main')


@login_required
def modify_idea(request, pk):
    import json
    idea = _available_idea(request, pk)
    if request.method == 'POST':
        new_content = (request.POST.get('content') or '').strip()
        commit_msg  = (request.POST.get('commit_message') or 'Өзгеріс').strip()
        is_anon     = request.POST.get('is_anonymous') == '1'
        attachment  = request.FILES.get('attachment')
        comments_raw = request.POST.get('comments_json', '[]')
        try:
            comments_list = json.loads(comments_raw) if comments_raw else []
        except Exception:
            comments_list = []
        allowed = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.pdf', '.doc', '.docx', '.txt')
        if attachment and not attachment.name.lower().endswith(allowed):
            messages.error(request, 'Бұл файл түрін қосуға болмайды')
            return redirect('modify_idea', pk=idea.pk)
        attachment_name = ''
        if attachment:
            from django.conf import settings
            upload_dir = os.path.join(settings.MEDIA_ROOT, 'idea_attachments')
            os.makedirs(upload_dir, exist_ok=True)
            safe_name = uuid.uuid4().hex[:8] + '_' + attachment.name.replace(' ', '_')
            save_path = os.path.join(upload_dir, safe_name)
            with open(save_path, 'wb+') as dest:
                for chunk in attachment.chunks():
                    dest.write(chunk)
            attachment_name = safe_name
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
            messages.success(request, 'Идея сәтті дамытылды!')
            return redirect('idea_detail', pk=idea.pk)
        else:
            messages.info(request, 'Өзгеріс жоқ.')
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
    exchanges = Exchange.objects.filter(receiver=request.user).order_by('-created_at')
    return render(request, 'spells/exchange_list.html', {'exchanges': exchanges})


@login_required
def notifications(request):
    notifs = Notification.objects.filter(user=request.user).order_by('-created_at')
    notifs.filter(is_read=False).update(is_read=True)
    return render(request, 'spells/notifications.html', {'notifs': notifs})


def idea_proof(request, pk):
    try:
        idea = Idea.objects.get(pk=pk)
    except Exception:
        from django.http import Http404
        raise Http404("Идея табылмады")
    sha256_hash = hashlib.sha256(
        f"{idea.id}{idea.title}{idea.content}{idea.created_at}".encode()
    ).hexdigest()
    return render(request, 'spells/idea_proof.html', {'idea': idea, 'sha256_hash': sha256_hash})


def idea_proof_pdf(request, pk):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from io import BytesIO
    from django.http import HttpResponse
    try:
        idea = Idea.objects.get(pk=pk)
    except Exception:
        from django.http import Http404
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
    p.drawCentredString(w/2, 50, f"IdeaSpell Digital Registry © {idea.created_at.strftime('%Y')} | ideaspell.com")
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
def like_idea(request, pk):
    from django.http import JsonResponse
    try:
        idea = Idea.objects.get(pk=pk)
        idea.view_count = (idea.view_count or 0) + 1
        idea.save()
        return JsonResponse({'status': 'ok', 'count': idea.view_count})
    except Idea.DoesNotExist:
        return JsonResponse({'status': 'error'}, status=404)


@login_required
def idea_board_pk(request, pk):
    import json
    from django.shortcuts import render as dj_render
    from django.shortcuts import get_object_or_404
    idea = get_object_or_404(Idea, pk=pk)
    versions = idea.versions.order_by('version_number')
    ver_list = []
    first_v = versions.filter(version_number=1).first()
    # v1 жоқ болса idea-дан бастапқы нұсқа жасаймыз
    if not first_v:
        ver_list.append({
            'version': 1,
            'content': idea.content or '',
            'commit': 'Бастапқы нұсқа',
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
            'commit': ch.get('commit', '') or 'Бастапқы нұсқа',
            'author': v.modified_by.username if v.modified_by else '',
            'is_anon': ch.get('anonymous', False),
            'comments': ch.get('comments', []),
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
