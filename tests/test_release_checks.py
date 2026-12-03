import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import release_checks
import run
import post_windows
from datetime import datetime,timedelta,timezone


class ReleaseChecksTests(unittest.TestCase):
    def test_public_release_does_not_wait_for_spaced_x_slot(self):
        target=datetime(2026,10,24,10,45,tzinfo=timezone.utc)
        self.assertFalse(post_windows.public_release_open(target-timedelta(minutes=16),target))
        self.assertTrue(post_windows.public_release_open(target,target))
        source=Path(run.__file__).read_text()
        release=source.split('def release_private(')[1].split('def release_private_isolated')[0]
        self.assertIn('post_windows.public_release_open(now, target)',release)
        self.assertNotIn('if now < due - post_windows.DISCORD_PLAY_LEAD',release)
        self.assertIn('buffer_post.free_slot',release)
        self.assertIn('post_windows.deadline',release)
    def test_the_checks_never_see_or_repeat_a_private_destination(self):
        link = 'https://discord.com/api/webhooks/123456789012345678/' + 'a' * 40
        env = {'PATH': '/usr/bin', 'DISCORD_RECAPS_WEBHOOK_URL': link, 'BUFFER_TOKEN': 'b' * 24,
               'KEENROUDY_CARD_PROOF': '0', 'HOME': '/Users/keen'}
        removed = release_checks.clean_environment(env, settings={'KEENROUDY_CARD_PROOF'})
        self.assertEqual(removed, ['BUFFER_TOKEN', 'DISCORD_RECAPS_WEBHOOK_URL', 'KEENROUDY_CARD_PROOF'])
        self.assertEqual(env, {'PATH': '/usr/bin', 'HOME': '/Users/keen'})
        text = release_checks.scrub(f"('{link}', 'Cooked') and {'b' * 24}",
                                    {'BUFFER_TOKEN': 'b' * 24, 'PATH': '/usr/bin/with/a/long/path'})
        self.assertNotIn('a' * 40, text)
        self.assertNotIn('b' * 24, text)
        self.assertIn('[private link]', text)
        self.assertIn('[BUFFER_TOKEN]', text)

    def test_a_failed_check_cannot_put_a_private_link_in_the_alert(self):
        link = 'https://discord.com/api/webhooks/123456789012345678/' + 'z' * 40
        failed = SimpleNamespace(returncode=1, stdout='', stderr=f"- ('{link}', 'Cooked')")
        with patch.object(run.subprocess, 'run', return_value=failed), self.assertRaises(run.RunError) as caught:
            run.run_tests()
        self.assertNotIn('z' * 40, str(caught.exception))
        sent = []
        with tempfile.TemporaryDirectory() as folder, patch.object(run, 'CONF', Path(folder)), \
                patch.dict(run.os.environ, {'KEENROUDY_NTFY_TOPIC': 'topic-for-test'}):
            run.alert("Kook'n private play held", f'play: {link}', send=sent.append)
        self.assertEqual(len(sent), 1)
        self.assertNotIn(b'z' * 40, sent[0].data)

    def test_required_tests_cannot_silently_disappear(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError, 'Missing mandatory'):
                release_checks.suite(folder)

    def test_runtime_is_bounded_and_runs_both_checks(self):
        ok = SimpleNamespace(returncode=0, stdout='', stderr='')
        with patch.object(run.subprocess, 'run', return_value=ok) as call:
            run.run_tests()
        self.assertEqual(call.call_count, 2)
        self.assertIn('scripts/release_checks.py', call.call_args_list[0].args[0])
        self.assertEqual([c.kwargs['timeout'] for c in call.call_args_list], [120,60])

    def test_failure_or_timeout_never_allows_release(self):
        for failure in (SimpleNamespace(returncode=1, stdout='', stderr='failure'),
                        subprocess.TimeoutExpired('release checks', 120)):
            with self.subTest(failure=str(failure)):
                kwargs = {'side_effect':failure} if isinstance(failure, Exception) else {'return_value':failure}
                with patch.object(run.subprocess, 'run', **kwargs), self.assertRaises(run.RunError):
                    run.run_tests()
