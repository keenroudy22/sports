"""Displayed projections meet the book's line halfway (owner, Dec 30: new reports must move them)."""
import copy
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import live_line

NOW = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)
instant = lambda text: datetime.fromisoformat(text)


class LiveLine(unittest.TestCase):
    def test_a_football_score_meets_the_line_and_the_stored_row_is_untouched(self):
        row = {'margin': 5.5, 'total': 46.1, 'home': {'points': 25.8}, 'away': {'points': 20.3}, 'homeWinProb': .632,
               'sd': {'margin': 16.0}, 'range80': {'margin': [-15.0, 26.0], 'total': [30.0, 62.0]}}
        before = copy.deepcopy(row)
        out = live_line.snapshot(row, -14.5, 50.5)
        self.assertEqual((out['margin'], out['total'], out['home']['points'], out['away']['points']), (10.0, 48.3, 29.1, 19.1))
        self.assertGreater(out['homeWinProb'], .7)
        self.assertEqual(out['range80']['margin'], [-10.5, 30.5])
        self.assertEqual(row, before)
        self.assertIs(live_line.snapshot(row, None, None), row, 'no line, our own number')

    def test_an_away_favorite_and_the_side_of_the_line_never_flips(self):
        self.assertEqual(live_line.halfway(-4.1, 60, 10.0, None), (-7.05, 60))
        for own in (-12, -3, 0, 4, 20):
            shown = live_line.halfway(own, 0, -6.5, None)[0]
            self.assertEqual(own > 6.5, shown > 6.5)

    def test_basketball_moves_score_and_chance_together(self):
        game = {'id': 'NBA-1', 'projection': {'home': 116.7, 'away': 105.3, 'margin': 11.4, 'total': 222.0, 'winProb': .8},
                'spreadQuote': {'homeLine': -2.5}, 'totalQuote': {'line': 219.0}}
        live_line.hoops(game)
        self.assertAlmostEqual(game['projection']['margin'], 6.95, delta=.06)
        self.assertEqual(game['projection']['total'], 220.5)
        self.assertTrue(.6 < game['projection']['winProb'] < .8)
        bare = {'id': 'CBB-1', 'projection': {'margin': 3, 'total': 140}}
        live_line.hoops(bare)
        self.assertEqual(bare['projection'], {'margin': 3, 'total': 140})

    def test_the_last_pregame_line_is_kept_after_kickoff(self):
        tip = (NOW + timedelta(hours=1)).isoformat()
        game = {'id': 'CFB-1', 'kickoff': tip, 'state': 'pre', 'market': {'spread': -14.5, 'total': 50.5}}
        market = lambda g: g.get('market')
        saved = live_line.football_lines([game], {}, NOW, instant, market)
        later = live_line.football_lines([{**game, 'state': 'in', 'market': {'spread': -3, 'total': 70}}], saved,
                                         NOW + timedelta(hours=2), instant, market)
        self.assertEqual(later['CFB-1']['homeLine'], -14.5)
        moved = {**game, 'kickoff': (NOW + timedelta(days=1)).isoformat(), 'market': None}
        self.assertEqual(live_line.football_lines([moved], saved, NOW, instant, market), {}, 'a moved game starts over')


if __name__ == '__main__':
    unittest.main()
