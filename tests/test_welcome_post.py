import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post
import receipts
import social_style
import todays_menu
import welcome_post as welcome
import x_post

NOW = datetime(2026, 12, 2, 13, 0, tzinfo=timezone.utc)       # 8:00 AM Eastern
RUN = {'since': 'Nov 29', 'record': '18-5', 'units': 12.41}


class WelcomePost(unittest.TestCase):
    def post(self, now=NOW, running=RUN, log=None):
        with mock.patch.object(todays_menu, 'running', return_value=running):
            return welcome.post({}, {}, {}, log or {'posts': []}, now)

    def test_dated_record_and_invite_fit_x(self):
        post = self.post()
        self.assertIn('Straights since Nov 29: 18-5 (+12.41u)', post['text'])
        self.assertIn(welcome.INVITE, post['text'])
        self.assertLessEqual(x_post.tweet_length(post['text']), x_post.LIMIT)
        self.assertEqual(x_post.x_style(post['text']) + social_style.issues(post['text'], challenge=None), [])
        self.assertEqual(buffer_post.with_age_notice(post['text']), post['text'])
        self.assertEqual(post['due'], welcome.at(NOW.date(), welcome.DUE))
        losing = self.post(running=dict(RUN, record='118-125', units=-102.41))
        self.assertIn('118-125 (-102.41u)', losing['text'])
        self.assertLessEqual(x_post.tweet_length(losing['text']), x_post.LIMIT)

    def test_once_on_listed_days_after_the_recap(self):
        self.assertIsNone(self.post(now=NOW.replace(day=4)))
        self.assertIsNone(self.post(now=NOW.replace(hour=22)))
        self.assertIsNone(self.post(running=None))
        self.assertIsNone(self.post(log={'posts': [{'id': 'welcome:2026-12-02'}]}))
        self.assertTrue(receipts.waits_for_morning_results('welcome:2026-12-02', 'menu', NOW.date()))


if __name__ == '__main__':
    unittest.main()
