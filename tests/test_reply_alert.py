import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reply_alert
import run

NOW = datetime(2026, 12, 4, 19, 8, tzinfo=timezone.utc)
POST = 'https://x.com/JimmySportPicks/status/2128880879632335320'
TEXT = "Punch my ticket, Jimmy 🎟️ Kook'n has the dining car open."


class ReplyDrafts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.conf = Path(folder.name)
        self.sent = []
        for patch in (mock.patch.object(run, 'CONF', self.conf),
                      mock.patch.dict(os.environ, {reply_alert.TOPIC: 'private-topic-for-tests', 'KEENROUDY_NTFY_TOPIC': ''})):
            patch.start()
            self.addCleanup(patch.stop)

    def go(self, who='JimmySportPicks', post=POST, text=TEXT, now=NOW):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = reply_alert.main(['--who', who, '--post', post, '--about', "Who's riding?", '--text', text],
                                    now=now, send=self.sent.append)
        return code, out.getvalue()

    def test_the_tap_opens_the_reply_box_with_the_words(self):
        code, out = self.go()
        self.assertEqual(code, 0)
        self.assertIn('@JimmySportPicks', out)
        request = self.sent[0]
        self.assertIn('in_reply_to=2128880879632335320&text=Punch%20my%20ticket', request.get_header('Click'))
        self.assertIn(TEXT, request.data.decode())
        self.assertNotIn('private-topic', out)

    def test_the_general_alert_topic_stays_off(self):
        self.go()
        self.assertEqual(os.environ['KEENROUDY_NTFY_TOPIC'], '')

    def test_limits(self):
        self.go()
        self.assertIn('already sent', self.go()[1])
        other = 'https://x.com/JimmySportPicks/status/2128880879632335999'
        self.assertIn('already got a reply today', self.go(post=other, text='Something new.')[1])
        cody = 'https://x.com/CodyBrownBets/status/2128905711417757932'
        self.assertIn('already used', self.go('@CodyBrownBets', cody)[1])
        self.assertEqual(self.go('@CodyBrownBets', cody, 'Castle over 5.5 assists for me.')[0], 0)
        joey = 'https://x.com/JoeyWalkerPicks/status/2128925540279345426'
        self.assertEqual(self.go('@JoeyWalkerPicks', joey, "I'm in.")[0], 0)
        dan = 'https://x.com/DanGambleAI/status/2128925540279345427'
        self.assertIn('3 replies already', self.go('@DanGambleAI', dan, 'Cup night.')[1])
        self.assertEqual(self.go('@DanGambleAI', dan, 'Cup night.', NOW + timedelta(days=1))[0], 0)
        self.assertEqual(len(json.loads((self.conf / 'reply-drafts.json').read_text())), 4)

    def test_no_links_no_begging_and_the_right_account(self):
        for text in ('See keenkooks at https://keenkooks.com', 'Follow me for more.', 'x' * 241):
            self.assertEqual(self.go(text=text)[0], 1, text)
        self.assertIn('belongs to @JimmySportPicks', self.go('@CodyBrownBets')[1])
        self.assertEqual(self.go(post='https://example.com/status/1')[0], 1)
        self.assertFalse(self.sent)

    def test_a_failed_alert_is_not_counted(self):
        with mock.patch.object(run, 'alert', return_value=False):
            self.assertEqual(self.go()[0], 1)
        self.assertFalse((self.conf / 'reply-drafts.json').exists())
        self.assertEqual(self.go()[0], 0)


class ReplyDeadlineTests(unittest.TestCase):
    def test_deadline_reads_the_post_time_from_its_id(self):
        import reply_alert as ra
        post = 'https://x.com/CodyBrownBets/status/2129961930034991436'
        at = ra.posted_at(post)
        self.assertEqual(at.date().isoformat(), '2026-12-07')
        line = ra.deadline(post, at + timedelta(minutes=30))
        self.assertTrue(line.startswith('Reply by '), line)
        self.assertIn('90 minutes left', line)
        self.assertIn('past its best window', ra.deadline(post, at + timedelta(hours=3)))


if __name__ == '__main__':
    unittest.main()
