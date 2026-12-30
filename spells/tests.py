import shutil
import tempfile
from datetime import timedelta
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import git
from .models import Exchange, Idea, IdeaVersion, Notification

AJAX = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}
TEXT = 'Әр кіреберіске ортақ кітап сөресін қойып, көршілер кітап алмасатын болсын.'
OTHER = 'Аялдаманың төбесіне күн батареясын орнатып, адамдар телефонын тегін қуаттайтын болсын.'
MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class FlowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.aida = User.objects.create_user('aida', password='kupia-soz-1')
        self.berik = User.objects.create_user('berik', password='kupia-soz-1')
        self.client.force_login(self.aida)

    def create(self, content=TEXT, **extra):
        return self.client.post(reverse('create_idea'), {'title': 'Кітап сөресі', 'content': content, **extra}, **AJAX)

    def give_and_pick(self):
        """Аида идея береді, Берік өз идеясын беріп, Аиданың идеясын алады."""
        pk = self.create().json()['id']
        self.client.force_login(self.berik)
        self.client.post(reverse('create_idea'), {'title': 'Аялдама', 'content': OTHER}, **AJAX)
        self.client.get(reverse('exchange'))
        self.assertEqual(self.client.post(reverse('exchange_pick', args=[0])).status_code, 200)
        return Idea.objects.get(pk=pk)

    def test_register(self):
        self.client.logout()
        data = {'nickname': 'jana', 'password': 'kupia-soz-1', 'password2': 'kupia-soz-1'}
        self.assertEqual(self.client.post(reverse('register'), {**data, 'nickname': '<b>x</b>'}).status_code, 200)
        self.assertRedirects(self.client.post(reverse('register'), data), reverse('main'))

    def test_login_required(self):
        self.client.logout()
        for name in ('create_idea', 'exchange', 'my_ideas', 'main'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)

    def test_create(self):
        data = self.create().json()
        rows = data['seal']['matrix'].split('/')
        self.assertEqual({len(r) for r in rows}, {len(rows)})
        self.assertEqual(data['seal']['kind'], 'original')
        self.assertEqual(data['redirect_url'], reverse('exchange'))
        self.assertEqual(self.create().status_code, 400)                      # қайталанған идея
        self.assertEqual(self.create('Қысқа').status_code, 400)
        self.assertEqual(self.create('Бұл мас адам туралы жазылған өте ұзақ ой, елу таңбадан асады').status_code, 400)

    def test_drawing_and_file(self):
        from PIL import Image
        png = BytesIO()
        Image.new('RGB', (90, 70)).save(png, 'PNG')
        self.create(drawing=SimpleUploadedFile('d.png', png.getvalue()), attachment=SimpleUploadedFile('ой.txt', b'x'))
        idea = Idea.objects.get()
        self.assertTrue(idea.image.name.endswith('.jpg'))
        page = self.client.get(reverse('receive_idea', args=[idea.pk]))
        self.assertContains(page, 'idea_attachments/')
        front, back = page.content.decode().split('id="front"')[1].split('id="back"')
        self.assertNotIn(idea.image.url, front)      # сурет тек картаның артында
        self.assertIn(idea.image.url, back)
        self.assertEqual(self.create(OTHER, attachment=SimpleUploadedFile('x.html', b'x')).status_code, 400)
        self.create(OTHER, drawing=SimpleUploadedFile('d.png', b'not an image'))
        self.assertFalse(Idea.objects.get(content=OTHER).image)

    def test_cards_show_only_the_picture(self):
        from PIL import Image
        png = BytesIO()
        Image.new('RGB', (90, 70)).save(png, 'PNG')
        self.create(drawing=SimpleUploadedFile('d.png', png.getvalue()))
        idea = Idea.objects.get()
        self.client.force_login(self.berik)
        self.client.post(reverse('create_idea'), {'title': 'Аялдама', 'content': OTHER}, **AJAX)
        page = self.client.get(reverse('exchange'))
        self.assertContains(page, f'class="ph" src="{idea.image.url}"', count=1)
        for secret in (idea.title, 'кіреберіске', 'aida', str(idea.pk), idea.serial_number):
            self.assertNotContains(page, secret)
        data = self.client.post(reverse('exchange_pick', args=[0])).json()      # таңдаған соң ғана ашылады
        self.assertEqual((data['title'], data['content']), (idea.title, idea.content))

    def test_card_without_picture_keeps_logo(self):
        self.create()
        self.client.force_login(self.berik)
        self.client.post(reverse('create_idea'), {'title': 'Аялдама', 'content': OTHER}, **AJAX)
        page = self.client.get(reverse('exchange'))
        self.assertContains(page, 'class="lg"', count=1)
        self.assertNotContains(page, 'class="ph"')

    def test_give_to_receive(self):
        self.create()
        self.client.force_login(self.berik)
        self.assertContains(self.client.get(reverse('exchange')), 'алдымен өз идеяңды беру керек')
        self.assertEqual(self.client.post(reverse('exchange_pick', args=[0])).status_code, 409)

    def test_accept(self):
        idea = self.give_and_pick()
        self.assertEqual(self.client.post(reverse('exchange_pick', args=[0])).status_code, 409)
        self.assertRedirects(self.client.get(reverse('exchange')), reverse('receive_idea', args=[idea.pk]))
        self.client.post(reverse('accept_idea', args=[idea.pk]))
        idea.refresh_from_db()
        self.assertEqual((idea.current_owner, idea.status), (self.berik, 'owned'))
        self.assertEqual(Notification.objects.get().user, self.aida)
        self.assertContains(self.client.get(reverse('exchange')), 'алдымен өз идеяңды беру керек')
        self.client.force_login(self.aida)
        self.assertRedirects(self.client.get(reverse('modify_idea', args=[idea.pk])), reverse('idea_board', args=[idea.pk]))

    def test_reject_returns_to_pool(self):
        idea = self.give_and_pick()
        self.client.post(reverse('reject_idea', args=[idea.pk]))
        idea.refresh_from_db()
        self.assertEqual(idea.status, 'in_pool')
        self.assertFalse(Exchange.objects.exists())

    def develop(self, idea, content, **extra):
        return self.client.post(reverse('modify_idea', args=[idea.pk]), {'content': content, 'commit_message': 'Түзету', **extra})

    def merge(self, idea, branch=None, **choices):
        """Автор тармақты біріктіреді."""
        self.client.force_login(self.aida)
        branch = branch or idea.branches.filter(status='open').first()
        heads = f'{git.head(idea).sha}:{git.head(idea, branch).sha}'
        return self.client.post(reverse('merge_branch', args=[idea.pk, branch.pk]), {'action': 'merge', 'heads': heads, **choices})

    def test_develop_opens_branch(self):
        idea = self.give_and_pick()
        self.develop(idea, 'Жаңа </script> мәтін', branch_name='Баға & мерзім')
        idea.refresh_from_db()
        branch = idea.branches.get()
        self.assertEqual((idea.status, idea.current_owner, idea.content), ('in_pool', self.aida, TEXT))   # негізгі мәтін өзгермейді
        self.assertEqual((branch.name, branch.owner, git.head(idea, branch).content), ('баға-мерзім', self.berik, 'Жаңа </script> мәтін'))
        self.assertNotContains(self.client.get(reverse('idea_board', args=[idea.pk])), 'Жаңа </script>')
        self.assertEqual(Notification.objects.get().notification_type, 'idea_developed')
        # Берік өз тармағын жалғастыра алады, бірақ негізгіге де, біріктіруге де тиісе алмайды
        url = reverse('modify_idea', args=[idea.pk])
        self.assertRedirects(self.client.get(url), reverse('idea_board', args=[idea.pk]))
        self.develop(idea, 'Жаңа </script> мәтін')      # екі рет басылса, екінші коммит жасалмайды
        self.assertEqual(branch.commits.count(), 1)
        self.assertContains(self.client.get(f'{url}?branch={branch.pk}'), f'action="{url}?branch={branch.pk}"')
        self.client.post(f'{url}?branch={branch.pk}', {'content': 'Екінші қадам', 'base': git.head(idea, branch).pk})
        self.assertEqual(branch.commits.count(), 2)
        self.assertEqual(self.client.get(reverse('merge_branch', args=[idea.pk, branch.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('revert_idea', args=[idea.pk, git.root(idea).pk])).status_code, 404)

    def test_merge(self):
        idea = self.give_and_pick()
        self.develop(idea, TEXT + ' Апта сайын жаңартса.')
        self.assertRedirects(self.merge(idea), reverse('idea_board', args=[idea.pk]) + '?new=' + git.head(idea).sha[:7])
        idea.refresh_from_db()
        self.assertEqual(idea.content, TEXT + ' Апта сайын жаңартса.')
        self.assertEqual(idea.branches.get().status, 'merged')
        last = git.head(idea)
        self.assertEqual((last.parent, last.merge_parent), (git.root(idea), idea.versions.get(version_number=2)))
        self.assertEqual({v.modified_by for w, v in git.blame(idea) if w.strip() in ('Апта', 'кіреберіске')}, {self.aida, self.berik})
        self.assertTrue(Notification.objects.filter(user=self.berik, notification_type='branch_merged').exists())
        # Ескі нұсқаға қайту тарихты өшірмейді
        self.client.post(reverse('revert_idea', args=[idea.pk, git.root(idea).pk]))
        idea.refresh_from_db()
        self.assertEqual((idea.content, idea.versions.count()), (TEXT, 4))

    def test_merge_conflict(self):
        idea = self.give_and_pick()
        self.develop(idea, TEXT + ' Беріктің сөзі.')
        self.client.force_login(self.aida)
        self.develop(idea, TEXT + ' Аиданың сөзі.', base=git.head(idea).pk)
        branch = idea.branches.get()
        self.assertContains(self.client.get(reverse('merge_branch', args=[idea.pk, branch.pk])), 'name="c0"')
        self.merge(idea)
        self.assertEqual(idea.branches.get().status, 'open')      # таңдау жасалмаса, біріктірілмейді
        self.merge(idea, c0='both')
        idea.refresh_from_db()
        self.assertEqual(idea.content, TEXT + ' Аиданың сөзі. Беріктің сөзі.')

    def test_close_branch(self):
        idea = self.give_and_pick()
        self.develop(idea, TEXT + ' Артық сөз.', is_anonymous='1', comments_json='[{"quote":"а","text":"б","author":"berik"}]')
        branch = idea.branches.get()
        self.client.force_login(self.aida)
        for url in (reverse('idea_board', args=[idea.pk]), reverse('merge_branch', args=[idea.pk, branch.pk]), reverse('my_ideas')):
            self.assertNotIn('berik', self.client.get(url).content.decode().lower(), url)
        self.client.post(reverse('merge_branch', args=[idea.pk, branch.pk]), {'action': 'close'})
        idea.refresh_from_db()
        self.assertEqual((idea.branches.get().status, idea.content), ('closed', TEXT))

    def test_starter_idea_merges_itself(self):
        call_command('seed_ideas', verbosity=0)
        self.create()
        self.client.get(reverse('exchange'))
        self.client.post(reverse('exchange_pick', args=[0]))
        idea = Exchange.objects.get().idea
        self.develop(idea, idea.content + ' Жаңа ой.')
        idea.refresh_from_db()
        self.assertTrue(idea.content.endswith(' Жаңа ой.'))
        self.assertEqual(idea.branches.get().status, 'merged')

    def test_refused_idea_does_not_come_back(self):
        idea = self.give_and_pick()
        self.client.post(reverse('reject_idea', args=[idea.pk]))
        self.assertContains(self.client.get(reverse('exchange')), 'жаңа идея әзірге жоқ')

    def test_boomerang(self):
        pk = self.create(spell='boomerang').json()['id']
        idea = Idea.objects.get(pk=pk)
        self.assertEqual((idea.boomerang, idea.spells), (True, ['boomerang']))
        self.client.force_login(self.berik)
        self.client.post(reverse('create_idea'), {'title': 'Аялдама', 'content': OTHER}, **AJAX)
        self.client.get(reverse('exchange'))
        self.client.post(reverse('exchange_pick', args=[0]))
        self.develop(idea, TEXT + ' Жаңа ой.')
        idea.refresh_from_db()
        self.assertEqual(idea.status, 'draft')            # алдымен авторына оралды
        self.merge(idea)
        idea.refresh_from_db()
        self.assertEqual((idea.status, idea.boomerang_count), ('in_pool', 1))

    def test_shield(self):
        pk = self.create(spell='shield,boomerang').json()['id']
        idea = Idea.objects.get(pk=pk)
        self.assertEqual((idea.spells, idea.boomerang), (['shield'], False))
        Exchange.objects.create(idea=idea, giver=self.aida, receiver=self.berik, status='pending')
        self.client.force_login(self.berik)
        self.develop(idea, TEXT + ' Жаңа ой.')
        self.assertFalse(idea.branches.exists())
        self.assertNotContains(self.client.get(reverse('receive_idea', args=[pk])), reverse('modify_idea', args=[pk]))

    def test_fork_from_any_commit(self):
        idea = self.give_and_pick()
        self.develop(idea, TEXT + ' Бірінші.')
        first = git.root(idea)
        for _ in range(2):      # екі рет басылса да, бір-ақ тармақ
            self.develop(idea, TEXT + ' Екінші.', fork='1', base=first.pk, branch_name='екінші-жол')
        branch = idea.branches.get(name='екінші-жол')
        self.assertEqual((branch.base, branch.owner, idea.branches.count()), (first, self.berik, 2))
        stranger = User.objects.create_user('dana', password='kupia-soz-1')
        self.client.force_login(stranger)
        self.assertEqual(self.develop(idea, 'x', fork='1', base=first.pk).status_code, 404)

    def test_journey_and_certificate(self):
        idea = self.give_and_pick()
        self.assertRedirects(self.client.post(reverse('accept_idea', args=[idea.pk])), reverse('idea_journey', args=[idea.pk]) + '?new=1')
        self.assertContains(self.client.get(reverse('idea_journey', args=[idea.pk])), 'ИДЕЯ СЕНІКІ БОЛДЫ')
        self.client.logout()
        self.assertEqual(self.client.get(reverse('idea_journey', args=[idea.pk])).status_code, 302)
        page = self.client.get(reverse('idea_proof', args=[idea.pk]) + '?v=0000000')
        self.assertContains(page, 'ескі нұсқасынан алынған')
        self.assertNotContains(page, 'кіреберіске')       # ашық куәлікте идеяның мәтіні жоқ
        self.assertTrue(self.client.get(reverse('idea_proof_pdf', args=[idea.pk])).content.startswith(b'%PDF'))

    def test_merge3(self):
        base = 'Бірінші ой. Екінші ой. Үшінші ой.'
        both = git.merge3(base, base.replace('Бірінші', 'Алғашқы'), base.replace('Үшінші', 'Соңғы'))
        self.assertEqual(git.resolve(both), 'Алғашқы ой. Екінші ой. Соңғы ой.')
        clash = git.merge3(base, base.replace('Екінші', 'А'), base.replace('Екінші', 'Б'))
        self.assertIsNone(git.resolve(clash))
        self.assertEqual(git.resolve(clash, {0: 'theirs'}), 'Бірінші ой. Б ой. Үшінші ой.')

    def test_not_found_page(self):
        page = self.client.get('/joq-bet/')
        self.assertContains(page, 'БЕТ ТАБЫЛМАДЫ', status_code=404)
        self.assertContains(page, reverse('main'), status_code=404)

    def test_strangers_see_nothing(self):
        pk = self.create().json()['id']
        self.client.force_login(self.berik)
        for name in ('receive_idea', 'idea_board', 'modify_idea'):
            self.assertEqual(self.client.get(reverse(name, args=[pk])).status_code, 404, name)
        for name in ('modify_idea', 'accept_idea', 'reject_idea'):
            self.assertEqual(self.client.post(reverse(name, args=[pk]), {'content': 'x'}).status_code, 404, name)

    def test_anonymous_author_hidden(self):
        self.create(is_anonymous='1')
        idea = Idea.objects.get()
        Exchange.objects.create(idea=idea, giver=self.aida, receiver=self.berik, status='pending')
        self.client.force_login(self.berik)
        for name in ('receive_idea', 'idea_proof', 'idea_board'):
            self.assertNotIn('aida', self.client.get(reverse(name, args=[idea.pk])).content.decode().lower(), name)

    def test_capsule(self):
        post = lambda when: self.client.post(reverse('create_capsule'), {'text': 'Болашаққа хат', 'open_at': when.strftime('%Y-%m-%dT%H:%M')})
        self.assertEqual(post(timezone.now() - timedelta(days=2)).status_code, 400)
        self.assertEqual(post(timezone.now() + timedelta(days=2)).status_code, 200)
        idea = Idea.objects.get()
        self.assertNotContains(self.client.get(reverse('my_ideas')), 'Болашаққа хат')
        self.assertEqual(self.client.get(reverse('idea_proof', args=[idea.pk])).status_code, 404)
        Idea.objects.update(scheduled_at=timezone.now() - timedelta(minutes=1))
        self.assertContains(self.client.get(reverse('my_ideas')), 'Болашаққа хат')

    def test_starter_ideas_do_not_run_out(self):
        call_command('seed_ideas', verbosity=0)
        call_command('seed_ideas', verbosity=0)
        total = Idea.objects.filter(status='in_pool').count()
        self.create()
        self.client.get(reverse('exchange'))
        self.client.post(reverse('exchange_pick', args=[0]))
        self.assertEqual(Idea.objects.filter(status='in_pool').count(), total + 1)
        self.client.post(reverse('reject_idea', args=[Exchange.objects.get().idea_id]))
        self.assertFalse(Exchange.objects.exists())

    def test_filters(self):
        ok = 'Масштабты жоба: жаман ауаны көтеріп алып тазалайтын үлкен сүзгі орнату керек деп ойлаймын.'
        self.assertEqual(self.create(ok).status_code, 200)
        self.assertEqual(self.create(ok.replace('үлкен', 'шағын')).status_code, 400)   # бір сөзі ауысқан көшірме
        self.assertEqual(self.create(OTHER + ' сука').status_code, 400)

    def test_burn_once(self):
        self.create()
        call_command('seed_ideas', verbosity=0)
        self.assertContains(self.client.get(reverse('exchange')), 'id="own"')
        self.assertNotContains(self.client.get(reverse('exchange')), 'id="own"')

    def test_hall_hides_text(self):
        idea = self.give_and_pick()
        self.client.post(reverse('accept_idea', args=[idea.pk]))
        page = self.client.get(reverse('hall'))
        self.assertContains(page, idea.title)
        self.assertNotContains(page, 'көршілер')
        self.client.force_login(self.aida)
        self.assertContains(self.client.get(reverse('main')), 'class="tn-b"')
        self.assertContains(self.client.get(reverse('notifications')), 'berik')
        self.assertNotContains(self.client.get(reverse('main')), 'class="tn-b"')

    def test_profile(self):
        url = reverse('profile')
        self.client.post(url, {'save': 'info', 'first_name': '<b>А</b>', 'profession': 'Инженер', 'email': 'a@b.kz'})
        page = self.client.get(url)
        self.assertContains(page, 'Инженер')
        self.assertNotContains(page, '<b>А</b>')
        self.client.post(url, {'save': 'password', 'old_password': 'x', 'new_password1': 'jana-soz-77', 'new_password2': 'jana-soz-77'})
        self.assertFalse(self.client.login(username='aida', password='jana-soz-77'))
        self.client.force_login(self.aida)
        self.client.post(url, {'save': 'password', 'old_password': 'kupia-soz-1', 'new_password1': 'jana-soz-77', 'new_password2': 'jana-soz-77'})
        self.assertTrue(self.client.login(username='aida', password='jana-soz-77'))

    def test_kinds(self):
        idea = self.give_and_pick()
        self.assertContains(self.client.get(reverse('receive_idea', args=[idea.pk])), 'k-original')
        self.develop(idea, idea.content + ' Апта сайын жаңартса.')
        self.assertEqual(Idea.objects.get(pk=idea.pk).kind, 'original')   # автор әлі біріктірген жоқ
        self.merge(idea)
        self.assertEqual(Idea.objects.get(pk=idea.pk).kind, 'developed')
        IdeaVersion.objects.create(idea=idea, version_number=3, title='x', content='x')
        self.assertEqual(idea.kind, 'collab')
        idea.is_anonymous = True
        self.assertEqual(idea.kind, 'shadow')

    def test_languages(self):
        for lang, word in (('kk', 'ИДЕЯ АЛМАСУ'), ('ru', 'ОБМЕН ИДЕЯМИ'), ('en', 'IDEA EXCHANGE')):
            self.client.post(reverse('set_language'), {'language': lang, 'next': '/main/'})
            self.assertContains(self.client.get(reverse('main')), word)

    def test_pages_open(self):
        pk = self.create().json()['id']
        for name in ('home', 'main', 'create_idea', 'my_ideas', 'exchange', 'exchange_list', 'notifications', 'rules', 'hall', 'profile'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        for name in ('receive_idea', 'modify_idea', 'idea_board', 'idea_proof'):
            self.assertEqual(self.client.get(reverse(name, args=[pk])).status_code, 200, name)
        self.assertTrue(self.client.get(reverse('idea_proof_pdf', args=[pk])).content.startswith(b'%PDF'))
