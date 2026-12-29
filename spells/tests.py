import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .checks import check_text, find_bad_words
from .models import Exchange, Idea, Notification
from .templatetags.spells_ui import word_diff

AJAX = {'headers': {'X-Requested-With': 'XMLHttpRequest'}}


class IdeaSpellTests(TestCase):
    def setUp(self):
        self.users = {n: User.objects.create_user(n, password='kupia-soz-1') for n in ('aida', 'berik', 'dana')}

    def as_user(self, name):
        self.client.force_login(self.users[name])

    def write(self, name, title, content, **extra):
        self.as_user(name)
        return self.client.post(reverse('create_idea'), {'title': title, 'content': content, **extra}, **AJAX)

    def draw(self, name):
        """Алмасу бетін ашып, бірінші картаны таңдау."""
        self.as_user(name)
        page = self.client.get(reverse('exchange'))
        self.assertEqual(page.context['state'], 'cards')
        return self.client.post(reverse('exchange_pick', args=[0])).json()

    def prepare(self):
        self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнатып, телефон қуаттайтын орын жасау')
        self.write('berik', 'Кітап сөресі', 'Әр кіреберіске ортақ кітап сөресін қойып, көршілер алмасуы керек')
        self.draw('berik')
        return Idea.objects.get(title='Күн батареясы')

    def test_register_and_login(self):
        data = {'nickname': 'jana', 'first_name': 'Жана', 'last_name': 'Адам', 'birthdate': '2000-01-02',
                'password': 'kupia-soz-1', 'password2': 'kupia-soz-1'}
        self.assertRedirects(self.client.post(reverse('register'), data), reverse('main'))
        self.assertEqual(User.objects.get(username='jana').profile.full_name, 'Жана Адам')
        self.client.post(reverse('logout'))
        self.assertRedirects(self.client.post(reverse('login'), {'username': 'jana', 'password': 'kupia-soz-1'}),
                             reverse('main'))
        self.client.post(reverse('logout'))
        self.assertEqual(self.client.post(reverse('register'), data).status_code, 400)

    def test_checks(self):
        long = 'Қаланы масштабтау туралы ұзақ ой, ол елу таңбадан асып тұруы керек'
        self.assertEqual(check_text('Масштаб', long), [])
        self.assertEqual(find_bad_words('масштаб'), [])
        self.assertEqual(find_bad_words('сен ақымақ!'), ['ақымақ'])
        self.assertTrue(check_text('Қысқа', 'елу таңбаға жетпейтін мәтін'))
        self.assertTrue(check_text('Идея', long + '!!'))
        self.assertEqual(check_text('Идея', long + ' и это объект другой'), [])  # қазақша мен орысша аралас бола береді
        self.assertTrue(check_text('Идея', long + ' with english'))
        self.assertTrue(check_text('Идея', long + ' өөөөте'))

    def test_create_makes_sealed_idea_with_qr(self):
        data = self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнату керек, телефон тегін қуатталады').json()
        self.assertTrue(data['qr'].startswith('data:image/png;base64,'))
        idea = Idea.objects.get(pk=data['id'])
        self.assertEqual((idea.serial_number, idea.status, idea.versions.count()), ('ID-0001', 'in_pool', 1))

    def test_plagiarism_and_bad_words_rejected(self):
        self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнату керек, телефон тегін қуатталады')
        r = self.write('berik', 'Менің ойым', 'аялдамаға  күн батареясын орнату керек, телефон тегін қуатталады.')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.write('berik', 'Ой', 'Мынау бір ақымақ нәрсе туралы жазылған ұзақ ой, елу таңбадан асады').status_code, 400)
        self.assertEqual(Idea.objects.count(), 1)

    def test_must_give_before_receiving(self):
        self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнату керек, телефон тегін қуатталады')
        self.as_user('berik')
        self.assertEqual(self.client.get(reverse('exchange')).context['state'], 'need_idea')
        self.assertEqual(self.client.post(reverse('exchange_pick', args=[0])).status_code, 409)

    def test_accept(self):
        idea = self.prepare()
        self.assertEqual(self.client.get(reverse('receive_idea', args=[idea.pk])).status_code, 200)
        self.client.post(reverse('accept_idea', args=[idea.pk]))
        idea.refresh_from_db()
        self.assertEqual((idea.status, idea.current_owner), ('owned', self.users['berik']))
        self.assertEqual(Notification.objects.get().user, self.users['aida'])
        # Алынған идея енді өзгермейді
        self.assertEqual(self.client.get(reverse('modify_idea', args=[idea.pk])).status_code, 404)
        # Берілген бір идеяға — бір алмасу
        self.assertEqual(self.client.get(reverse('exchange')).context['state'], 'need_idea')

    def test_reject_returns_to_pool(self):
        idea = self.prepare()
        self.client.post(reverse('reject_idea', args=[idea.pk]))
        idea.refresh_from_db()
        self.assertEqual(idea.status, 'in_pool')
        self.assertFalse(Exchange.objects.exists())

    def test_develop(self):
        idea = self.prepare()
        r = self.client.post(reverse('modify_idea', args=[idea.pk]), {
            'content': idea.content + ' және жарық қосу', 'commit_message': 'Жарық', 'is_anonymous': '1',
            'comments_json': json.dumps([{'word': 0, 'text': 'Қай аялдама?'}]),
            'attachment': SimpleUploadedFile('../../evil.txt', b'ok')})
        self.assertRedirects(r, reverse('idea_history', args=[idea.pk]))
        idea.refresh_from_db()
        self.assertEqual((idea.status, idea.version), ('in_pool', 2))
        version = idea.versions.get(version_number=2)
        self.assertIsNone(version.modified_by)
        self.assertTrue(version.changes['attachment'].startswith('idea_attachments/'))
        self.assertNotIn('evil', version.changes['attachment'])
        # Дамытқан адам идеяны ала алмайды
        self.write('berik', 'Екінші ой', 'Мектепке робототехника үйірмесін ашып, робот құрастыруды үйрету жоспары')
        self.assertEqual(self.client.get(reverse('exchange')).context['state'], 'empty')
        # Автор анонимнің атын көрмейді
        self.as_user('aida')
        self.assertNotContains(self.client.get(reverse('idea_history', args=[idea.pk])), 'berik')
        self.assertNotContains(self.client.get(reverse('notifications')), 'berik')

    def test_original_text_stays_protected_after_development(self):
        idea = self.prepare()
        old = idea.content
        self.client.post(reverse('modify_idea', args=[idea.pk]), {'content': 'Мүлдем басқа мәтін жазылды осы жерге, елу таңбадан да асып тұр'})
        self.assertEqual(self.write('dana', 'Көшірме', old).status_code, 400)

    def test_dangerous_attachment_rejected(self):
        idea = self.prepare()
        r = self.client.post(reverse('modify_idea', args=[idea.pk]), {
            'content': idea.content, 'attachment': SimpleUploadedFile('x.html', b'<script>')})
        self.assertEqual(r.status_code, 400)

    def test_strangers_cannot_open_or_decide(self):
        idea = self.prepare()
        self.as_user('dana')
        for name in ('receive_idea', 'modify_idea', 'idea_history'):
            self.assertEqual(self.client.get(reverse(name, args=[idea.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('accept_idea', args=[idea.pk])).status_code, 404)

    def test_anonymous_idea_hides_author(self):
        data = self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнату керек, телефон тегін қуатталады', spell='anonymous').json()
        self.client.logout()
        page = self.client.get(reverse('idea_proof', args=[data['id']]))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'aida')

    def test_drawing_is_sanitized(self):
        bad = json.dumps({'w': 10, 'h': 10, 'paths': [{'d': 'M 1 1 L 2 2', 'c': '#ffffff', 'w': 3},
                                                      {'d': '"><script>', 'c': '#ffffff', 'w': 3}]})
        pk = self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнату керек, телефон тегін қуатталады', drawing=bad).json()['id']
        self.assertEqual(len(Idea.objects.get(pk=pk).drawing['paths']), 1)

    def test_capsule_hidden_until_time(self):
        self.as_user('aida')
        when = (timezone.localtime() + timedelta(days=2)).strftime('%Y-%m-%dT%H:%M')
        self.assertEqual(self.client.post(reverse('create_capsule'), {'text': 'Құпия ой', 'open_at': when}).status_code, 200)
        self.assertNotContains(self.client.get(reverse('my_ideas')), 'Құпия ой')
        self.assertEqual(self.client.post(reverse('create_capsule'), {'text': 'x', 'open_at': '2020-01-01T00:00'}).status_code, 400)
        Idea.objects.update(scheduled_at=timezone.now() - timedelta(minutes=1))
        self.assertContains(self.client.get(reverse('my_ideas')), 'Құпия ой')

    def test_proof_pdf(self):
        pk = self.write('aida', 'Күн батареясы', 'Аялдамаға күн батареясын орнату керек, телефон тегін қуатталады').json()['id']
        self.assertTrue(self.client.get(reverse('idea_proof_pdf', args=[pk])).content.startswith(b'%PDF'))

    def test_all_pages_in_three_languages(self):
        idea = self.prepare()
        for lang in ('kk', 'ru', 'en'):
            self.client.post(reverse('set_language'), {'language': lang, 'next': '/'})
            for name in ('main', 'rules', 'profile', 'create_idea', 'my_ideas', 'exchange_list',
                         'notifications'):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200, (lang, name))
            for name in ('receive_idea', 'modify_idea', 'idea_history', 'idea_proof'):
                self.assertEqual(self.client.get(reverse(name, args=[idea.pk])).status_code, 200, (lang, name))
        self.assertContains(self.client.get(reverse('my_ideas')), 'My ideas')

    def test_word_diff(self):
        words = word_diff('бір екі үш', 'бір жаңа үш // ескерту', [{'word': 2, 'text': 'неге?'}])
        self.assertEqual([(w['op'], w['word']) for w in words],
                         [('same', 'бір'), ('del', 'екі'), ('add', 'жаңа'), ('same', 'үш'), ('note', '//'), ('note', 'ескерту')])
        self.assertEqual(words[3]['notes'], ['неге?'])
