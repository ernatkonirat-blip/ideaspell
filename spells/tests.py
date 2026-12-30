from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Idea

AJAX = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}
TEXT = 'Әр кіреберіске ортақ кітап сөресін қойып, көршілер кітап алмасатын болсын.'


class OriginalFlowTests(TestCase):
    def setUp(self):
        self.aida = User.objects.create_user('aida', password='kupia-soz-1')
        self.berik = User.objects.create_user('berik', password='kupia-soz-1')
        self.client.force_login(self.aida)

    def create(self, content=TEXT, **extra):
        return self.client.post(reverse('create_idea'), {'title': 'Кітап сөресі', 'content': content, **extra}, **AJAX)

    def test_register(self):
        self.client.logout()
        r = self.client.post(reverse('register'), {'nickname': 'jana', 'password': 'kupia-soz-1', 'password2': 'kupia-soz-1'})
        self.assertRedirects(r, reverse('main'))

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('create_idea')).status_code, 302)

    def test_create_returns_qr(self):
        data = self.create().json()
        self.assertTrue(data['qr'].startswith('data:image/png;base64,'))
        self.assertEqual(Idea.objects.get().serial_number, 'ID-0001')

    def test_bad_word_is_whole_word(self):
        self.assertEqual(self.create().status_code, 200)
        self.assertEqual(self.create('Бұл мас адам туралы жазылған ой').status_code, 400)

    def test_modify_keeps_original(self):
        pk = self.create().json()['id']
        self.client.force_login(self.berik)
        self.client.post(reverse('modify_idea', args=[pk]), {'content': 'Жаңа </script> мәтін', 'commit_message': 'Түзету'})
        versions = Idea.objects.get(pk=pk).versions
        self.assertEqual(list(versions.values_list('version_number', 'content')), [(1, TEXT), (2, 'Жаңа </script> мәтін')])
        page = self.client.get(reverse('idea_board', args=[pk]))
        self.assertNotContains(page, 'Жаңа </script>')

    def test_owned_idea_is_closed_to_others(self):
        pk = self.create().json()['id']
        self.client.post(reverse('accept_idea', args=[pk]))
        self.client.force_login(self.berik)
        for name in ('modify_idea', 'accept_idea', 'reject_idea'):
            self.assertEqual(self.client.post(reverse(name, args=[pk]), {'content': 'x'}).status_code, 404)

    def test_html_attachment_rejected(self):
        pk = self.create().json()['id']
        self.client.post(reverse('modify_idea', args=[pk]), {'content': 'y', 'attachment': SimpleUploadedFile('x.html', b'<b>')})
        self.assertFalse(Idea.objects.get(pk=pk).versions.exists())

    def test_anonymous_author_hidden(self):
        pk = self.create(is_anonymous='1', spell='anonymous').json()['id']
        self.client.force_login(self.berik)
        for name in ('receive_idea', 'idea_proof', 'idea_board'):
            self.assertNotContains(self.client.get(reverse(name, args=[pk])), 'aida')
            self.assertNotContains(self.client.get(reverse(name, args=[pk])), 'AIDA')

    def test_pages_open(self):
        pk = self.create().json()['id']
        for name in ('home', 'main', 'create_idea', 'my_ideas', 'ideaspell_board', 'exchange_list', 'notifications'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        for name in ('receive_idea', 'modify_idea', 'idea_board', 'idea_proof'):
            self.assertEqual(self.client.get(reverse(name, args=[pk])).status_code, 200, name)
        self.assertTrue(self.client.get(reverse('idea_proof_pdf', args=[pk])).content.startswith(b'%PDF'))
