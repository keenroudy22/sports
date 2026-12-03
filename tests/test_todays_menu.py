import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import todays_menu as menu
import x_post
import social_style

MONDAY = date(2026, 11, 30)
NOW = datetime(2026, 11, 30, 14, 0, tzinfo=timezone.utc)      # 9 AM Eastern


def game(gid, league, hours, state='pre'):
    return gid, {'id': gid, 'league': league, 'state': state,
                 'kickoff': (NOW + timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%SZ')}


class TodaysMenu(unittest.TestCase):
    def games(self):
        return dict([game('NFL-1', 'NFL', 11), game('NBA-1', 'NBA', 10), game('NBA-2', 'NBA', 11),
                     game('NBA-3', 'NBA', 12, 'post')])

    def test_slate_line_names_standalone_games(self):
        today = menu.slate(self.games(), MONDAY)
        self.assertEqual(menu.slate_line(today, MONDAY), 'MNF and 2 NBA games')
        self.assertEqual(menu.slate_line({'NFL': [NOW] * 13, 'NBA': [NOW]}, date(2026, 12, 6)),
                         '13 NFL games and 1 NBA game')

    def test_text_carries_the_record_and_quotes_the_best_win(self):
        summary = {'win': 5, 'loss': 2, 'push': 0, 'void': 0, 'units': 2.4}
        body = menu.text(MONDAY, menu.slate(self.games(), MONDAY), summary, 'https://x.com/keenkooks/status/1')
        self.assertTrue(body.startswith("🍳 Today's Menu · Mon Nov 30"))
        self.assertIn('Yesterday: 5-2 on straights (+2.40u) ✅', body)
        self.assertIn("Yesterday's best 👇 https://x.com/keenkooks/status/1", body)
        self.assertTrue(body.endswith('\n\n21+ only'))
        self.assertEqual(x_post.x_style(body), [])
        self.assertEqual(social_style.issues(body), [])
        sweep = menu.text(MONDAY, {'NBA': [NOW]}, dict(summary, loss=0), None)
        self.assertIn('SWEEP 🔥', sweep)
        losing = menu.text(MONDAY, {'NBA': [NOW]}, dict(summary, win=1, loss=3, units=-2.1), None)
        self.assertIn('1-3 on straights (-2.10u)\n', losing)
        # Owner, Dec 2: the menu repeats the recap's running record, up or down.
        run = {'since': 'Nov 29', 'record': '15-3', 'units': 11.36}
        dated = menu.text(MONDAY, {'NBA': [NOW]}, summary, None, run)
        self.assertIn('(+2.40u) ✅\nSince Nov 29: 15-3 (+11.36u)\nOn the stove:', dated)
        self.assertEqual(social_style.issues(dated) + x_post.x_style(dated), [])
        self.assertIn('Since Nov 29: 9-12 (-4.10u)', menu.text(MONDAY, {'NBA': [NOW]}, summary, None,
                                                                dict(run, record='9-12', units=-4.1)))

    def test_post_once_a_day_only_with_games_and_before_the_first_start(self):
        with mock.patch.object(menu, 'yesterday', return_value=(None, None)):
            post = menu.post({}, {}, self.games(), {'posts': []}, NOW, nba_games={})
            self.assertEqual((post['key'], post['kind'], post['card']), ('menu:2026-11-30', 'menu', None))
            self.assertTrue(menu.at(MONDAY, menu.DUE) <= post['due'] < menu.at(MONDAY, menu.DUE) + timedelta(minutes=menu.SPREAD))
            self.assertIsNone(menu.post({}, {}, self.games(), {'posts': [{'id': 'menu:2026-11-30'}]}, NOW, nba_games={}))
            self.assertIsNone(menu.post({}, {}, {}, {'posts': []}, NOW, nba_games={}))
            late = NOW + timedelta(hours=6)          # 3 PM Eastern
            self.assertIsNone(menu.post({}, {}, self.games(), {'posts': []}, late, nba_games={}))
            self.assertIsNone(menu.post({}, {}, self.games(), {'posts': []}, NOW - timedelta(days=1), nba_games={}))

    def test_the_menu_ended_on_december_3(self):
        four = datetime(2026, 12, 4, 14, 0, tzinfo=timezone.utc)
        games = {'g': dict(next(iter(self.games().values())), kickoff='2026-12-05T01:00:00Z')}
        with mock.patch.object(menu, 'yesterday', return_value=({'win': 1, 'loss': 1, 'push': 0, 'units': 0.0}, None)), \
                mock.patch.object(menu, 'running', return_value=None):
            self.assertIsNone(menu.post({}, {}, games, {'posts': []}, four, nba_games={}))
            with mock.patch.object(menu, 'UNTIL', date(2026, 12, 5)):
                self.assertIsNotNone(menu.post({}, {}, games, {'posts': []}, four, nba_games={}))

    def test_menu_waits_for_the_morning_recap_and_skips_discord(self):
        import receipts
        self.assertTrue(receipts.waits_for_morning_results('menu:2026-11-30', 'buffer:menu', MONDAY))
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'buffer_post.py').read_text(encoding='utf-8')
        self.assertIn("'menu': 0", source)


if __name__ == '__main__':
    unittest.main()
