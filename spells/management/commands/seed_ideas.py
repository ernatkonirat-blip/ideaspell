from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from spells.models import Idea
from spells.views import STARTER

IDEAS = [
    ('Кітап сөресі бар кіреберіс', 'Әр кіреберіске шағын кітап сөресін қойып, көршілер оқыған кітабын қалдырып, орнына басқасын алатын болсын.'),
    ('Тыныш сағат', 'Күніне бір сағат бүкіл үй телефон мен теледидарды өшіріп, бірге тамақ ішсе немесе кітап оқыса, әңгіме көбейер еді.'),
    ('Аула бақшасы', 'Аула ішіндегі бос жерге ортақ бақша салып, балалар өз қолымен көкөніс өсіріп үйренетін орын жасау керек.'),
    ('Құралдар кітапханасы', 'Бұрғы, баспалдақ сияқты сирек керек құралдарды ортақ қоймада сақтап, көршілер кезекпен алып тұратын болсын.'),
    ('Маршрут әңгімесі', 'Автобустағы экраннан жол бойындағы ғимараттар мен көшелердің тарихын көрсетіп тұрса, қаланы күнде танып жүрер едік.'),
    ('Дағды алмасу күні', 'Айына бір рет студенттер бір-біріне білетінін тегін үйретсін: біреуі гитара, біреуі бағдарламалау, біреуі тігін үйретеді.'),
    ('Жаңбыр суы', 'Мектеп шатырынан аққан жаңбыр суын ыдысқа жинап, ауладағы ағаштар мен гүлдерді сонымен суаруға болады.'),
    ('Қателер мұражайы', 'Адамдар сәтсіз шыққан жобаларын әкеліп, одан не үйренгенін жазып қоятын көрме ашылса, қателесуден қорықпас едік.'),
    ('Ата-әже дауысы', 'Үлкендердің балалық шағы туралы әңгімесін дауыспен жазып алып, отбасы мұрағатына жинап отыратын қарапайым қосымша жасау.'),
]
# Әр идеяның ассоциация суреті (static/images/starter). Аты жұмбақ: картаны таңдағанға дейін ештеңе білдірмейді
PICTURES = [
    'a962b20445c0f4cb9e62b4e258129dda.jpg',
    'e2d18f6d341bb76cac0f6ba24be227d7.jpg',
    '6933c27ef7f3e22e3abb314f6d6bfe0f.jpg',
    'b3358a1c278210b7a4fc5a9b75fe4416.jpg',
    'fb0e2b938e4ec71cb5c03bfabbb26d9a.jpg',
    '24e4b5ae898e4f48e6f7c27c96352b5b.jpg',
    '6cb06f24939abd354ccaceb27e27c5d4.jpg',
    '5e4cc5d01a26a2e55df29157df0cbaa9.jpg',
    '4dcfd9e2fb4aee8572e493572c16bace.jpg',
]


def picture(name):
    path = 'ideas/starter/' + name
    if not default_storage.exists(path):
        default_storage.save(path, ContentFile((settings.BASE_DIR / 'static/images/starter' / name).read_bytes()))
    return path


class Command(BaseCommand):
    help = 'Пул бос тұрмауы үшін платформа атынан бастапқы идеяларды қосады'

    def handle(self, *args, **options):
        owner, created = User.objects.get_or_create(username=STARTER, defaults={'first_name': 'IdeaSpell'})
        if created:
            owner.set_unusable_password()
            owner.save()
        added = 0
        for (title, content), name in zip(IDEAS, PICTURES):
            image = picture(name)
            Idea.objects.filter(original_author=owner, title=title, image='').update(image=image)
            Idea.objects.filter(original_author=owner, title=title, image=None).update(image=image)
            if not Idea.objects.filter(original_author=owner, title=title, status='in_pool').exists():
                Idea.objects.create(title=title, content=content, original_author=owner, current_owner=owner,
                                    status='in_pool', is_validated=True, image=image)
                added += 1
        self.stdout.write(f'Қосылған идея: {added}')
