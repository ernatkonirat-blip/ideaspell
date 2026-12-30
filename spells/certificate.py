"""PDF куәлік: идея картасының жақтауы, QR-мөр, идеяның жолы және авторлардың үлесі."""
from io import BytesIO

from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext as _t

KINDS = {'original': '#f4cf67', 'developed': '#68ccff', 'collab': '#70eca4', 'shadow': '#c092ff', 'capsule': '#ff96cd'}
COLORS = ['#f4cf67', '#68ccff', '#70eca4', '#c092ff', '#ff96cd', '#ffb060', '#7ee8e0']


def _lanes(path):
    """static/js/path.js ішіндегі layout(): әр коммиттің бағаны мен жолы."""
    commits, by, lane, busy = path['commits'], {c['id']: c for c in path['commits']}, {'': 0}, []
    for c in commits:
        c['i'] = max((by[p]['i'] + 1 for p in (c['parent'], c['merge']) if p in by), default=0)
    for b in path['branches']:
        own = [c for c in commits if c['branch'] == b['id']]
        if not own:
            continue
        start = by[own[0]['parent']]['i'] if own[0]['parent'] in by else 0
        end = max([own[-1]['i'] + .5] + [c['i'] for c in commits if c['merge'] in by and by[c['merge']]['branch'] == b['id']])
        n = 1
        while any(l == (step := (n + 1) // 2 if n % 2 else -n // 2) and s < end and start < e for l, s, e in busy):
            n += 1
        step = (n + 1) // 2 if n % 2 else -n // 2
        busy.append((step, start, end))
        lane[b['id']] = step
    return by, lane


def build(idea, seal, path, people, digest, url):
    from PIL import Image
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader, simpleSplit
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    fonts, images = settings.BASE_DIR / 'static/fonts', settings.BASE_DIR / 'static/images'
    pdfmetrics.registerFont(TTFont('Text', str(fonts / 'CormorantGaramond-SemiBold.ttf')))
    pdfmetrics.registerFont(TTFont('Head', str(fonts / 'CormorantSC-Bold.ttf')))
    out, (w, h) = BytesIO(), A4
    p = canvas.Canvas(out, pagesize=A4, pageCompression=1)
    p.setTitle(f'IdeaSpell {idea.serial_number}')
    p.setAuthor('IdeaSpell')
    gold, soft, cx, k = HexColor('#f0cf74'), HexColor('#d9c9a0'), w / 2, HexColor(KINDS[idea.kind])

    def line(text, y, size, color=soft, font='Text', x=cx):
        p.setFillColor(color)
        p.setFont(font, size)
        p.drawCentredString(x, y, text)

    p.setFillColor(HexColor('#040a22'))
    p.rect(0, 0, w, h, fill=1, stroke=0)
    p.radialGradient(cx, h * .66, h * .6, [HexColor('#0c1d4d'), HexColor('#040a22')], extend=False)
    # Жақтау созылмайды: биіктігі бетке тең, ені өз пропорциясымен
    fh = h - 16
    fw = fh * 788 / 1154
    p.drawImage(ImageReader(Image.open(images / 'frame_front.webp').convert('RGBA')), cx - fw / 2, 8, fw, fh, mask='auto')

    line('IDEASPELL', h - 128, 27, gold, 'Head')
    line(_t('Идея авторының куәлігі'), h - 146, 13)

    # QR-мөр
    size, cy = 122, h - 262
    p.setStrokeColor(k)
    for r, lw, dash in ((90, 1.4, ()), (85, .5, (1, 3)), (95, .4, ())):
        p.setLineWidth(lw)
        p.setDash(*dash) if dash else p.setDash()
        p.circle(cx, cy, r, fill=0)
    p.setDash()
    p.setFillColor(HexColor('#fff6dc'))
    p.roundRect(cx - size / 2, cy - size / 2, size, size, 5, fill=1, stroke=0)
    rows = seal['matrix'].split('/')
    # QR бір сурет болып қойылады: тіктөртбұрыштардан жинаса, арасында жіңішке саңылау көрінеді
    code = Image.new('RGB', (len(rows),) * 2, '#fff6dc')
    code.putdata([(18, 6, 31) if cell == '1' else (255, 246, 220) for row in rows for cell in row])
    inner = size - 16
    p.drawImage(ImageReader(code.resize((len(rows) * 12,) * 2, Image.NEAREST)), cx - inner / 2, cy - inner / 2, inner, inner)

    y = cy - 122
    for part in simpleSplit(idea.title, 'Head', 19, 360)[:3]:
        line(part, y, 19, k, 'Head')
        y -= 23
    hidden = idea.is_anonymous or not idea.original_author
    line(f"{_t('Автор')}: {_t('Анонимді') if hidden else idea.original_author.username}", y - 2, 15, gold)
    made = timezone.localtime(idea.created_at)
    line(f"№ {idea.serial_number}  ·  {made:%d.%m.%Y}  ·  {made:%H:%M} UTC+5", y - 21, 12.5)

    # Идеяның жолы
    by, lane = _lanes(path)
    top, bottom = y - 52, 224
    line(_t('Идеяның жолы'), top, 13.5, gold, 'Head')
    low, high = min(lane.values()), max(lane.values())
    cols = max(c['i'] for c in path['commits'])
    step = min(66, 330 / max(cols, 1))
    gap = min(36, (top - 24 - bottom) / max(high - low + 1, 1))
    mid = (top - 14 + bottom) / 2

    def spot(c):
        return cx + (c['i'] - cols / 2) * step, mid - (lane[c['branch']] - (low + high) / 2) * gap

    for c in path['commits']:
        for parent, color in ((c['parent'], c['color']), (c['merge'], by[c['merge']]['color'] if c['merge'] in by else 0)):
            if parent in by:
                (x1, y1), (x2, y2) = spot(by[parent]), spot(c)
                p.setStrokeColor(HexColor(COLORS[color]))
                p.setLineWidth(1.5)
                p.bezier(x1, y1, x1 + step * .55, y1, x2 - step * .55, y2, x2, y2)
    size = max(2.6, min(6, step * .2, gap * .32))
    for c in path['commits']:
        x, y1 = spot(c)
        p.setStrokeColor(HexColor(COLORS[c['color']]))
        p.setFillColor(HexColor(COLORS[c['color']]) if c['kind'] == 'merge' or c['id'] == path['head'] else HexColor('#0b0a22'))
        p.setLineWidth(1.5)
        p.circle(x, y1, size * (1.3 if c['id'] == path['head'] else 1), fill=1)

    y = 200
    counts = ((_t('Коммит'), len(path['commits'])), (_t('Тармақ'), len(path['branches']) + 1), (_t('Нұсқа'), sum(not c['branch'] for c in path['commits'])))
    line('   ·   '.join(f'{a}: {b}' for a, b in counts), y, 12.5)
    x, width = cx - 165, 330
    total = sum(a['words'] for a in people) or 1
    for a in people:
        part = width * a['words'] / total
        p.setFillColor(HexColor(COLORS[a['c']]))
        p.rect(x, y - 18, part, 6, fill=1, stroke=0)
        x += part
    names = [(f"{a['name']} {a['percent']}%", COLORS[a['c']]) for a in people[:4]]
    x = cx - (sum(pdfmetrics.stringWidth(t, 'Text', 11.5) for t, _ in names) + 16 * (len(names) - 1)) / 2
    for text, color in names:
        p.setFillColor(HexColor(color))
        p.setFont('Text', 11.5)
        p.drawString(x, y - 33, text)
        x += pdfmetrics.stringWidth(text, 'Text', 11.5) + 16

    line('SHA-256', 146, 10.5, gold)
    p.setFillColor(soft)
    p.setFont('Courier', 8.2)
    p.drawCentredString(cx, 134, digest[:32])
    p.drawCentredString(cx, 124, digest[32:])
    y = 107
    for part in simpleSplit(_t('Бұл куәлік идеяның IdeaSpell платформасында көрсетілген уақытта жазылғанын растайды. Мемлекеттік тіркеу емес.'), 'Text', 10.5, 330):
        line(part, y, 10.5)
        y -= 12
    host = url.split('//')[-1].split('/')[0]
    line(host, 70, 10.5, gold)
    p.linkURL(url, (cx - 80, 64, cx + 80, 82))
    p.showPage()
    p.save()
    return out.getvalue()
