from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.contrib.auth.models import Permission
from django.core.signing import TimestampSigner
from django.test import TestCase

from omogenjudge.accounts.register import register_account
from omogenjudge.storage.models import Account

DETAILS = {p: {'client_id': 'id', 'client_secret': 'secret'} for p in ('github', 'discord')}


def _response(data):
    return mock.Mock(json=lambda: data, text='access_token=token&token_type=bearer')


@mock.patch('omogenjudge.frontend.accounts.login.OAUTH_DETAILS', DETAILS)
class OAuthTest(TestCase):

    def _start(self, provider='github'):
        response = self.client.get(f'/accounts/o/{provider}/')
        return parse_qs(urlparse(response['Location']).query)['state'][0]

    def _callback(self, state, email='victim@example.com', provider='github'):
        details = {
            'https://api.github.com/user': {'login': 'victim', 'name': 'Victim'},
            'https://api.github.com/user/emails': [{'email': email, 'primary': True, 'verified': True}],
            'https://discord.com/api/users/@me': {'username': 'victim', 'email': email, 'verified': True},
        }
        with mock.patch('omogenjudge.frontend.accounts.login.requests') as requests:
            requests.post.return_value = _response({})
            requests.get.side_effect = lambda uri, **kwargs: _response(details[uri])
            query = {'code': 'code'}
            if state is not None:
                query['state'] = state
            return self.client.get(f'/accounts/o/{provider}/', query), requests.post.called

    def _logged_in(self, client=None):
        return '_auth_user_id' in (client or self.client).session

    def test_state_is_required(self):
        register_account(username='victim', full_name='Victim', email='victim@example.com', password=None)
        for provider in ('github', 'discord'):
            for state in (None, '', 'wrong', 'å'):
                with self.subTest(provider=provider, state=state):
                    self._start(provider)
                    _, code_used = self._callback(state, provider=provider)
                    self.assertFalse(code_used)
                    self.assertFalse(self._logged_in())
            state = self._start(provider)
            self._callback(state, provider=provider)
            self.assertTrue(self._logged_in())
            self.client.logout()
            self._callback(state, provider=provider)
            self.assertFalse(self._logged_in())

    def test_preregistered_account_is_taken_back(self):
        attacker = self.client_class()
        attacker.post('/accounts/register/', {
            'username': 'attacker', 'full_name': 'Attacker', 'email': 'victim@example.com',
            'password': 'password123', 'password_confirmation': 'password123'})
        self.assertTrue(self._logged_in(attacker))
        account = Account.objects.get(username='attacker')
        self.assertFalse(account.email_validated)

        self._callback(self._start())
        self.assertTrue(self._logged_in())
        self.assertFalse(attacker.get('/archive/').wsgi_request.user.is_authenticated)
        account.refresh_from_db()
        self.assertTrue(account.email_validated)
        self.assertFalse(account.has_usable_password())

    def test_verified_account_keeps_password(self):
        account = register_account(username='victim', full_name='Victim', email='victim@example.com',
                                   password='password123', email_validated=True)
        self._callback(self._start())
        account.refresh_from_db()
        self.assertTrue(account.check_password('password123'))

    def test_created_account_is_verified(self):
        self._callback(self._start())
        self.client.post('/accounts/o/create/', {'username': 'victim', 'full_name': 'Victim'})
        self.assertTrue(Account.objects.get(username='victim').email_validated)


class VerifyAccountTest(TestCase):

    def test_tokens(self):
        account = register_account(username='user', full_name='User', email='user@example.com', password='password')
        token = TimestampSigner().sign_object({'account_id': account.account_id, 'email': account.email})
        self.assertEqual(404, self.client.get('/accounts/verify-account/bad').status_code)
        with mock.patch('django.core.signing.time.time', return_value=10 ** 11):
            self.assertRedirects(self.client.get(f'/accounts/verify-account/{token}'), '/accounts/login/',
                                 fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.client.get(f'/accounts/verify-account/{token}')
        self.assertIn('_auth_user_id', self.client.session)


class AccountAdminTest(TestCase):

    def test_staff_can_not_gain_privileges(self):
        staff = Account.objects.create(username='staff', full_name='Staff', email='staff@example.com', is_staff=True)
        staff.user_permissions.add(*Permission.objects.filter(codename__in=['change_account', 'view_account']))
        user = Account.objects.create(username='user', full_name='User', email='user@example.com')
        self.client.force_login(staff)
        data = {'username': 'renamed', 'full_name': 'User', 'email': 'user@example.com', 'password': 'x',
                'is_superuser': 'on', 'is_staff': 'on', 'last_login_0': '2026-01-01', 'last_login_1': '00:00:00'}
        self.assertEqual(302, self.client.post(f'/admin/storage/account/{user.pk}/change/', data).status_code)
        self.assertEqual(403, self.client.post(f'/admin/storage/account/{staff.pk}/change/', data).status_code)
        user.refresh_from_db()
        staff.refresh_from_db()
        self.assertEqual('renamed', user.username)
        self.assertFalse(user.is_superuser or user.is_staff or staff.is_superuser)
