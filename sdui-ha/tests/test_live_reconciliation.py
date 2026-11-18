"""Offline regression checks; never contact SDUI, InfoPoint or Home Assistant."""
import importlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import requests

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = Path(os.environ.get('SDUI_TEST_APP_ROOT', str(ROOT)))
sys.path.insert(0, str(APP_ROOT))
from app.config import Account, Settings
from app.core.sdui_client import SduiClient
from app.core.web_server import make_handler
from app.modules.grades import GradesModule


def response(status, payload=None):
    r = requests.Response()
    r.status_code = status
    r._content = json.dumps(payload or {}).encode()
    return r


class OfflineCase(unittest.TestCase):
    def setUp(self):
        for target in ('requests.sessions.Session.send', 'socket.create_connection'):
            guard = patch(target, side_effect=AssertionError('Network forbidden in offline tests'))
            guard.start()
            self.addCleanup(guard.stop)
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)


class ClientTests(OfflineCase):
    def setUp(self):
        super().setUp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.client = SduiClient('test-user', 'test-password', 'test-school', Path(temp.name) / 'cache.json')
        self.client._token_valid = Mock(return_value='synthetic-token')
        self.client.session.request = Mock()

    def test_get_decodes_json_and_preserves_params(self):
        self.client.session.request.return_value = response(200, {'data': []})
        self.assertEqual(self.client.get('example', {'page': 1}), {'data': []})
        args, kwargs = self.client.session.request.call_args
        self.assertEqual(args, ('GET', 'https://api.sdui.app/v1/example'))
        self.assertEqual(kwargs['params'], {'page': 1})
        self.assertEqual(kwargs['timeout'], 30)

    def test_auth_retry_is_bounded_and_clears_cache(self):
        self.client.cache_file.write_text('synthetic')
        self.client.session.request.side_effect = [response(401), response(403)]
        with self.assertRaises(requests.HTTPError):
            self.client.get('example')
        self.assertEqual(self.client.session.request.call_count, 2)
        self.assertFalse(self.client.cache_file.exists())

    def test_write_auth_retry_preserves_method_body(self):
        self.client.session.request.side_effect = [response(401), response(204)]
        self.assertTrue(self.client.mark_chat_read('42'))
        calls = self.client.session.request.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(calls[0].args[0], 'POST')
        self.assertEqual(calls[0].kwargs['json'], {})

    def test_success_statuses_stop_immediately(self):
        for status in (200, 201, 202, 204):
            with self.subTest(status=status):
                self.client.session.request.reset_mock()
                self.client.session.request.return_value = response(status)
                self.assertTrue(self.client.mark_chat_read('42'))
                self.assertEqual(self.client.session.request.call_count, 1)

    def test_live_route_fallback_order(self):
        self.client.session.request.side_effect = [response(404), response(405), response(404), response(204)]
        self.assertTrue(self.client.mark_chat_read('42'))
        self.assertEqual([c.args for c in self.client.session.request.call_args_list], [
            ('POST', 'https://api.sdui.app/v1/channels/chats/42/read'),
            ('PUT', 'https://api.sdui.app/v1/channels/chats/42/read'),
            ('POST', 'https://api.sdui.app/v1/channels/chats/42/messages/read'),
            ('PUT', 'https://api.sdui.app/v1/channels/chats/42/messages/read')])

    def test_all_unknown_routes_return_false(self):
        self.client.session.request.side_effect = [response(404)] * 4
        self.assertFalse(self.client.mark_chat_read('42'))
        self.assertEqual(self.client.session.request.call_count, 4)

    def test_server_error_does_not_try_other_routes(self):
        self.client.session.request.return_value = response(500)
        self.assertFalse(self.client.mark_chat_read('42'))
        self.assertEqual(self.client.session.request.call_count, 1)

    def test_timeout_does_not_retry_write(self):
        self.client.session.request.side_effect = requests.Timeout('synthetic timeout')
        self.assertFalse(self.client.mark_chat_read('42'))
        self.assertEqual(self.client.session.request.call_count, 1)


class ChatTests(OfflineCase):
    def handler(self, client, path='/chat/test/42'):
        account = Account('Test', 'erwachsener', 'test', 'synthetic')
        cls = make_handler({'test': (account, client)})
        handler = cls.__new__(cls)
        handler.path = path
        handler.wfile = io.BytesIO()
        handler.send_response = Mock()
        handler.end_headers = Mock()
        handler._respond = Mock()
        return handler

    def test_open_loads_before_marking_and_renders_on_mark_failure(self):
        client = Mock()
        client.get.return_value = {'data': []}
        client.mark_chat_read.return_value = False
        handler = self.handler(client)
        handler.do_GET()
        self.assertEqual([c[0] for c in client.mock_calls], ['get', 'mark_chat_read'])
        client.mark_chat_read.assert_called_once_with('42')
        self.assertIn(b'Keine Nachrichten', handler._respond.call_args.args[0])

    def test_load_failure_never_marks_read(self):
        client = Mock()
        client.get.side_effect = requests.Timeout('synthetic')
        self.handler(client).do_GET()
        client.mark_chat_read.assert_not_called()

    def test_invalid_route_or_unknown_account_never_contacts_sdui(self):
        for path in ('/invalid', '/chat/missing/42'):
            client = Mock()
            self.handler(client, path).do_GET()
            self.assertEqual(client.mock_calls, [])


class GradesTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.account = Account('Test', 'kind', 'test', 'synthetic', '42')
        self.settings = Settings('test', 'http://invalid', 'synthetic', 300, Path('/unused'),
                                 'test', [self.account], infopoint_url='https://example.invalid/',
                                 infopoint_username='test', infopoint_password='synthetic')
        self.ha = Mock()

    def test_success_keeps_sensors_and_adds_status(self):
        with patch('app.modules.grades.fetch_page', return_value='<p>Letzte Aktualisierung: synthetic</p>'):
            GradesModule().run(self.account, Mock(), self.ha, self.settings)
        calls = self.ha.push.call_args_list
        self.assertEqual([c.args[0] for c in calls],
                         ['sensor.test_noten', 'sensor.test_fehlzeiten', 'sensor.test_infopoint_status'])
        self.assertEqual(calls[-1].args[1], 'verbunden')
        self.assertEqual(calls[-1].args[2]['fehler'], '')

    def test_failure_reports_status_keeps_unavailable_and_reraises(self):
        with patch('app.modules.grades.fetch_page', side_effect=RuntimeError('synthetic')):
            with self.assertRaisesRegex(RuntimeError, 'synthetic'):
                GradesModule().run(self.account, Mock(), self.ha, self.settings)
        calls = self.ha.push.call_args_list
        self.assertEqual([(c.args[0], c.args[1]) for c in calls],
                         [('sensor.test_infopoint_status', 'fehler'), ('sensor.test_noten', 'unverfuegbar')])

    def test_non_target_account_does_not_fetch(self):
        with patch('app.modules.grades.fetch_page') as fetch:
            GradesModule().run(Account('Other', 'erwachsener', 'test', 'synthetic'), Mock(), self.ha, self.settings)
        fetch.assert_not_called()
        self.ha.push.assert_not_called()


class BootstrapTests(OfflineCase):
    def run_bootstrap(self, options, env=None):
        with patch.dict(os.environ, env or {}, clear=True), \
             patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.read_text', return_value=json.dumps(options)), \
             patch('os.execvp') as execute, patch('builtins.print'):
            runpy.run_path(str(ROOT / 'home-assistant-addon/bootstrap.py'), run_name='__main__')
            result = dict(os.environ)
            execute.assert_called_once_with('python', ['python', '-m', 'app.main'])
            return result

    def test_supervisor_priority_and_classbook_option(self):
        env = self.run_bootstrap({'ha_token': 'synthetic-manual', 'entity_prefix': 'test',
                                  'log_level': 'debug', 'classbook_id': 'synthetic'},
                                 {'SUPERVISOR_TOKEN': 'synthetic-supervisor'})
        self.assertEqual(env['HA_URL'], 'http://supervisor/core')
        self.assertEqual(env['HA_TOKEN'], 'synthetic-supervisor')
        self.assertEqual(env['SDUI_ENTITY_PREFIX'], 'test')
        self.assertEqual(env['SDUI_LOG_LEVEL'], 'debug')
        self.assertEqual(env['SDUI_CLASSBOOK_ID'], 'synthetic')
        self.assertEqual(env['ACCOUNT_1_ROLE'], 'kind')
        self.assertEqual(env['ACCOUNT_2_ROLE'], 'erwachsener')

    def test_identifier_options_are_passed_through(self):
        env = self.run_bootstrap({'ha_token': 'synthetic', 'classbook_id': 'cb', 'classbook_fallback_course_id': 'co',
                                  'kind_cloud_id': 'kc', 'adult_cloud_id': 'ac',
                                  'kind_user_id': 'ku', 'adult_user_id': 'au'})
        self.assertEqual(env['SDUI_CLASSBOOK_ID'], 'cb')
        self.assertEqual(env['SDUI_CLASSBOOK_FALLBACK_COURSE_ID'], 'co')
        self.assertEqual(env['SDUI_CLOUD_FALLBACK_KIND_ID'], 'kc')
        self.assertEqual(env['SDUI_CLOUD_FALLBACK_ERWACHSENER_ID'], 'ac')
        self.assertEqual(env['SDUI_USER_FALLBACK_KIND_ID'], 'ku')
        self.assertEqual(env['SDUI_USER_FALLBACK_ERWACHSENER_ID'], 'au')

    def test_manual_fallback(self):
        env = self.run_bootstrap({'ha_token': 'synthetic', 'ha_url': 'http://example.invalid'})
        self.assertEqual(env['HA_URL'], 'http://example.invalid')
        self.assertEqual(env['HA_TOKEN'], 'synthetic')

    def test_missing_token_stops_before_exec(self):
        with self.assertRaisesRegex(SystemExit, 'HA-Token fehlt'):
            self.run_bootstrap({})

    def test_missing_options_stops_before_exec(self):
        with patch('pathlib.Path.exists', return_value=False), patch('os.execvp') as execute:
            with self.assertRaisesRegex(SystemExit, 'Konfiguration fehlt'):
                runpy.run_path(str(ROOT / 'home-assistant-addon/bootstrap.py'))
            execute.assert_not_called()


class PersonalDefaultsTests(OfflineCase):
    def test_no_numeric_identifiers_or_personal_defaults_in_sources(self):
        import re
        addon = ROOT / 'home-assistant-addon'
        for path in list((ROOT / 'app').rglob('*.py')) + list((addon / 'app').rglob('*.py')) + [addon / 'bootstrap.py']:
            self.assertEqual(re.findall(r'["\'][0-9]{5,}["\']', path.read_text(encoding='utf-8')), [], str(path))
        options = json.loads((addon / 'config.yaml').read_text(encoding='utf-8'))['options']
        for key in ('slink', 'kind_name', 'adult_name', 'classbook_id', 'kind_cloud_id', 'adult_cloud_id',
                    'kind_user_id', 'adult_user_id', 'classbook_fallback_course_id'):
            self.assertEqual(options[key], '')

    def test_classbook_without_id_is_skipped_without_requests(self):
        from app.modules.classbook import ClassbookModule
        account = Account('Test', 'kind', 'test', 'synthetic', '42')
        settings = Settings('test', 'http://invalid', 'synthetic', 300, Path('/unused'), 'test', [account])
        client, ha = Mock(), Mock()
        ClassbookModule().run(account, client, ha, settings)
        client.get.assert_not_called()
        ha.assert_not_called()


class PackagingTests(OfflineCase):
    def test_app_copies_identical(self):
        source = {str(p.relative_to(ROOT / 'app')): p.read_bytes() for p in (ROOT / 'app').rglob('*.py')}
        copied = {str(p.relative_to(ROOT / 'home-assistant-addon/app')): p.read_bytes()
                  for p in (ROOT / 'home-assistant-addon/app').rglob('*.py')}
        self.assertEqual(source, copied)

    def test_single_bootstrap_mapping_is_wired_into_image(self):
        addon = ROOT / 'home-assistant-addon'
        dockerfile = (addon / 'Dockerfile').read_text()
        self.assertIn('COPY bootstrap.py /app/bootstrap.py', dockerfile)
        self.assertIn('FROM base-${BUILD_ARCH}', dockerfile)
        self.assertNotIn('BUILD_FROM', dockerfile)
        self.assertNotIn('ENTRYPOINT', dockerfile)
        self.assertIn('CMD ["python", "/app/bootstrap.py"]', dockerfile)
        self.assertNotIn('COPY rootfs /', dockerfile)
        self.assertFalse((addon / 'rootfs/etc/services.d/sdui-ha/run').exists())

    def test_log_level_and_fallback(self):
        for requested, expected in [('DEBUG', 10), ('invalid', 20)]:
            with patch.dict(os.environ, {'SDUI_LOG_LEVEL': requested}), patch('logging.basicConfig') as configure:
                module = importlib.import_module('app.main')
                importlib.reload(module)
                self.assertEqual(configure.call_args.kwargs['level'], expected)


if __name__ == '__main__':
    unittest.main()
