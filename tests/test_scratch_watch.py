import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run
import scratch_watch as sw

NOW = datetime(2026, 12, 21, 18, 40, tzinfo=timezone.utc)
FEED = b'''<rss><channel><title>News</title><item><title>Jalen Buckley: Ruled out versus Texas State</title></item>
<item><title>Tyler Herro: Won't play Monday</title></item><item><title>Ausar Thompson: Threatens triple-double in loss</title></item></channel></rss>'''


def post(key, text, hours=1, kind='buffer:play'):
    return {'id': key, 'kind': kind, 'queuedText': text, 'discord': {'sentAt': (NOW - timedelta(hours=hours)).isoformat()}}


def fetch(url):
    return FEED if url.endswith('CFB') else b'<rss/>' if 'rotowire' in url else json.dumps(
        {'injuries': [{'injuries': [{'athlete': {'displayName': 'Wendell Carter Jr.'}, 'status': 'Out'},
                                    {'athlete': {'displayName': 'Luka Dončić'}, 'status': 'Day-To-Day'}]}]}).encode()


class ScratchWatchTests(unittest.TestCase):
    def run_check(self, posts, state=None, works=True):
        sent = []
        state = sw.check(NOW, posts, state or {}, fetch=fetch, send=lambda t, b: sent.append(t) or works, log=lambda *_: None)
        return sent, state

    def test_a_posted_player_ruled_out_alerts_once(self):
        posts = [post('a', 'Best Bet: Jalen Buckley under 92.5 rush yds')]
        sent, state = self.run_check(posts)
        self.assertEqual(sent, ['Jalen Buckley: Ruled out versus Texas State'])
        self.assertEqual(self.run_check(posts, state)[0], [])

    def test_an_alert_that_did_not_send_is_tried_again(self):
        posts = [post('a', 'Jalen Buckley under 92.5')]
        _, state = self.run_check(posts, works=False)
        self.assertEqual(len(self.run_check(posts, state)[0]), 1)

    def test_ticket_legs_and_name_suffixes_match(self):
        self.assertEqual(self.run_check([post('t', 'Lotto\n\nWendell Carter 7+ reb\nLuka Doncic 6+ ast')])[0], ['Wendell Carter Jr.: Out'])

    def test_good_news_old_posts_and_recaps_stay_quiet(self):
        self.assertEqual(self.run_check([post('a', 'Ausar Thompson over 5.5 assists'), post('b', 'Jalen Buckley under 92.5', hours=30),
                                         post('c', 'Jalen Buckley under 92.5', kind='buffer:receipt')])[0], [])

    def test_a_player_named_only_in_the_reason_stays_quiet(self):
        self.assertEqual(self.run_check([post('a', "NBA Picks\nJosh Giddey OVER 6.5 rebounds (-110)\n\nI'm on Giddey, 3 boards up with Tyler Herro out.", 1),
                                         ])[0], [])

    def test_a_ticket_leg_with_only_the_last_name_matches(self):
        self.assertEqual(self.run_check([post('t', 'Lotto\nThompson 18+ points')])[0], [])
        self.assertEqual(self.run_check([post('t', 'Lotto\nBuckley 40+ rush yds')])[0], ['Jalen Buckley: Ruled out versus Texas State'])
        self.assertEqual(self.run_check([post('t', 'Lotto\nTom Buckley 40+ rush yds')])[0], [])

    def test_one_dead_feed_does_not_stop_the_rest(self):
        def broken(url):
            if 'espn' in url:
                raise OSError
            return fetch(url)
        self.assertEqual([n for n, _ in sw.gather(broken, log=lambda *_: None)], ['Jalen Buckley', 'Tyler Herro'])

    def test_the_stored_update_reads_and_the_desk_may_commit_it(self):
        self.assertIn('ruled out', sw.updates()['CFB-2026-W1-buckley-under-92-5-rushyds-fd'])
        self.assertTrue(run.allowed(sw.STORE))


if __name__ == '__main__':
    unittest.main()
