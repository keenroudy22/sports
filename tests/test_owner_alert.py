import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import owner_alert


class OwnerAlertTests(unittest.TestCase):
    def test_sends_title_and_message(self):
        with patch.object(owner_alert.run, 'alert', return_value=True) as alert:
            self.assertEqual(owner_alert.main(['Giddey out', 'Bulls ML and Buzelis under hurt; both stand.']), 0)
        alert.assert_called_once()
        self.assertEqual(alert.call_args.args, ('Giddey out', 'Bulls ML and Buzelis under hurt; both stand.'))
        # Dec 10: the general topic is blank on purpose, so late news must use the topic the phone subscribes to.
        self.assertEqual(alert.call_args.kwargs['topic_env'], 'KEENROUDY_POSTED_PLAY_NTFY_TOPIC')

    def test_alert_reads_the_topic_it_is_given(self):
        import os, tempfile
        sent = []
        env = {'KEENROUDY_NTFY_TOPIC': '', 'KEENROUDY_POSTED_PLAY_NTFY_TOPIC': 'phone-topic'}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env), \
                patch.object(owner_alert.run, 'CONF', Path(tmp)):
            self.assertFalse(owner_alert.run.alert('t', 'general', send=sent.append))
            self.assertTrue(owner_alert.run.alert('t', 'course', send=sent.append,
                                                  topic_env=owner_alert.run.POSTED_PLAY_TOPIC))
        self.assertEqual([r.full_url.rsplit('/', 1)[-1] for r in sent], ['phone-topic'])

    def test_needs_two_non_empty_arguments(self):
        with patch.object(owner_alert.run, 'alert') as alert:
            self.assertEqual(owner_alert.main(['only one']), 2)
            self.assertEqual(owner_alert.main(['', 'x']), 2)
        alert.assert_not_called()


if __name__ == '__main__':
    unittest.main()
