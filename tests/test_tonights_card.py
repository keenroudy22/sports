import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import receipts
import social_style
import todays_menu
import tonights_card as tonight
import x_post

NOW = datetime(2026, 12, 2, 22, 30, tzinfo=timezone.utc)      # 5:30 PM Eastern
RUN = {'since': 'Nov 29', 'record': '15-3', 'units': 11.36}


def play(number, name, hours=2, **extra):
    begins = (NOW + timedelta(hours=hours, minutes=number)).strftime('%Y-%m-%dT%H:%M:%SZ')
    return {'id': f'NBA-reviewed-{number}', 'marketType': 'player', 'player': name, 'direction': 'over', 'line': 4.5,
            'stat': 'ast', 'book': 'DraftKings', 'odds': -110, 'riskUnits': 1, 'kickoff': begins,
            'dailySelection': f'{name} OVER 4.5 assists', 'posted': True, **extra}


def sent(*rows, **extra):
    return {'posts': [{'id': row['id'], 'kind': 'buffer:nba-trial', 'nbaPick': True,
                       'sentAt': '2026-12-02T17:30:00Z'} for row in rows] + list(extra.get('more', []))}


class TonightsCard(unittest.TestCase):
    def post(self, rows, now=NOW, log=None):
        with mock.patch.object(receipts, 'nba_daily_rows', return_value=rows), \
                mock.patch.object(receipts, 'cbb_daily_rows', return_value=[]), \
                mock.patch.object(receipts, 'released_first', return_value={}), \
                mock.patch.object(todays_menu, 'running', return_value=RUN):
            return tonight.post({}, {}, {}, log or sent(*rows), now)

    def test_lists_the_posted_straights_at_their_prices_with_the_running_record(self):
        rows = [play(2, 'Cam Spencer'), play(1, 'Kelly Oubre Jr.', odds=102), play(3, 'Ace Bailey', book='FanDuel')]
        post = self.post(rows)
        self.assertEqual(post['text'], "Tonight's card 🍳 Wed Dec 2\n\nKelly Oubre Jr. over 4.5 assists (+102 DK)\n"
                                       "Cam Spencer over 4.5 assists (-110 DK)\nAce Bailey over 4.5 assists (-110 FD)\n\n"
                                       "Since Nov 29: 15-3 (+11.36u)\n\n21+ only")
        self.assertEqual((post['key'], post['kind'], post['card']), ('tonight:2026-12-02', 'menu', None))
        self.assertEqual(post['due'], tonight.at(NOW.date(), tonight.DUE))
        self.assertEqual(post['stale'], NOW + timedelta(hours=2, minutes=1) - tonight.LEAD)
        self.assertEqual(receipts.guard(post) + social_style.issues(post['text']), [])
        self.assertTrue(receipts.waits_for_morning_results(post['key'], 'buffer:menu', NOW.date()))

    def test_only_delivered_open_unstarted_plays_count_and_three_are_needed(self):
        good = [play(1, 'Cam Spencer'), play(2, 'Ace Bailey'), play(3, 'Jalen Green')]
        started = play(4, 'Early Tip', hours=-1)
        graded = play(5, 'Done Already', result='win')
        pulled = play(6, 'Pulled Play', entryNote='out')
        private = play(7, 'Private Play')
        body = self.post(good + [started, graded, pulled, private], log=sent(*good, started, graded, pulled))['text']
        for name in ('Early Tip', 'Done Already', 'Pulled Play', 'Private Play'):
            self.assertNotIn(name, body)
        self.assertIsNone(self.post(good[:2]))

    def test_waits_for_five_and_posts_once(self):
        rows = [play(n, f'Player {n}') for n in (1, 2, 3)]
        self.assertIsNone(self.post(rows, now=NOW - timedelta(hours=1)))            # 4:30 PM
        self.assertIsNone(self.post(rows, now=NOW + timedelta(hours=1, minutes=52)))   # games about to start
        self.assertIsNone(self.post(rows, log=sent(*rows, more=[{'id': 'tonight:2026-12-02'}])))
        self.assertIsNotNone(self.post(rows, log=sent(*rows, more=[
            {'id': 'tonight:2026-12-02', 'cancelledAt': '2026-12-02T22:00:00Z'}])))

    def test_a_long_card_shortens_words_and_never_drops_a_play(self):
        for name, shown in (('Cam Spencer', 'over 4.5 assists (-110)'), ('Kelly Oubre Jr.', 'over 4.5 ast (-110)'),
                            ('Kentavious Caldwell', 'o4.5 ast (-110)')):
            body = self.post([play(n, f'{name} {n}') for n in range(1, 6)])['text']
            self.assertLessEqual(x_post.tweet_length(body), x_post.LIMIT)
            self.assertTrue(body.startswith("Tonight's card 🍳 Wed Dec 2 · DraftKings\n\n"))
            for n in range(1, 6):
                self.assertIn(f'{name} {n} {shown}', body)
        self.assertIsNone(self.post([play(n, f'Shai Gilgeous-Alexander {n}') for n in range(1, 10)]))


if __name__ == '__main__':
    unittest.main()
