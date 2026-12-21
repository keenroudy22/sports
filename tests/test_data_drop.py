"""10 for 10: ten straight games, a price we really have, nobody ruled out (owner, Dec 21)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post
import data_drop
import ticket_kit
import x_post

NOW = datetime(2026, 12, 21, 15, 0, tzinfo=timezone.utc)


def quote(who, line=9.5, **extra):
    return {'athleteId': who, 'name': f'Player {who}', 'stat': 'reb', 'line': line, 'side': 'over', 'odds': -300, 'book': 'DraftKings',
            'eventId': '1', 'kickoff': '2026-12-22T00:30:00Z', 'retrievedAt': '2026-12-21T14:00:00Z', 'teamAbbr': 'NY', **extra}


class DataDrop(unittest.TestCase):
    def store(self, quotes, rebounds, listed=()):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name in ('sport-box', 'nba-capture/alt-quotes'):
            (root / 'data' / name).mkdir(parents=True)
        boxes = [{'eventId': f'NBA-{n}', 'kickoff': f'2026-11-{n + 1:02d}T00:00Z', 'seasonType': 2,
                  'players': [{'id': who, 'stats': {'min': 30, 'reb': values[n]}} for who, values in rebounds.items()
                              if n < len(values)]} for n in range(max(map(len, rebounds.values())))]
        (root / 'data/sport-box/nba-2027.jsonl').write_text('\n'.join(map(json.dumps, boxes)))
        (root / 'data/nba-capture/alt-quotes/nba-2027-2026-12-21.jsonl').write_text('\n'.join(map(json.dumps, quotes)))
        (root / 'data/nba-capture/injuries-current.json').write_text(json.dumps({'retrievedAt': '2026-12-21T13:41:00Z', 'gameAvailability': {'1': {'rows': [
            {'athleteId': who, 'status': status} for who, status in listed]}}}))
        return root

    def names(self, quotes, rebounds, **extra):
        return [r['player'] for r in data_drop.nba(self.store(quotes, rebounds, **extra), NOW)]

    def test_only_ten_straight_games_over_the_line_count(self):
        games = {'1': [3] + [12] * 10, '2': [12] * 9 + [9], '3': [12] * 9}
        self.assertEqual(self.names([quote('1'), quote('2'), quote('3')], games), ['Player 1'])
        row = data_drop.nba(self.store([quote('1')], games), NOW)[0]
        self.assertEqual((row['hits'], row['games']), (10, 11))

    def test_old_prices_started_games_and_players_on_the_injury_report_stay_off(self):
        games = {str(n): [12] * 10 for n in range(1, 5)}
        quotes = [quote('1', retrievedAt='2026-12-21T09:00:00Z'), quote('2', kickoff='2026-12-21T14:30:00Z'), quote('3'), quote('4')]
        self.assertEqual(self.names(quotes, games, listed=[('3', 'Questionable'), ('4', 'Available')]), ['Player 4'])

    def test_a_line_the_newest_read_dropped_is_off_the_board(self):
        quotes = [quote('1', 8.5, retrievedAt='2026-12-21T13:00:00Z'), quote('1', 9.5)]
        found = data_drop.nba(self.store(quotes, {'1': [12] * 10}), NOW)
        self.assertEqual([r['line'] for r in found], [9.5])
        gone = [quote('1', retrievedAt='2026-12-21T13:00:00Z'), quote('2')]
        self.assertEqual(self.names(gone, {'1': [12] * 10, '2': [12] * 10}), ['Player 2'])

    def test_a_game_missing_from_the_official_report_is_left_out(self):
        root = self.store([quote('1')], {'1': [12] * 10})
        (root / 'data/nba-capture/injuries-current.json').write_text(json.dumps({'retrievedAt': '2026-12-21T13:41:00Z', 'rows': []}))
        self.assertEqual(data_drop.nba(root, NOW), [])

    def test_it_stops_when_the_injury_report_is_old(self):
        root = self.store([quote('1')], {'1': [12] * 10})
        (root / 'data/nba-capture/injuries-current.json').write_text(json.dumps({'retrievedAt': '2026-12-20T13:00:00Z'}))
        with self.assertRaises(SystemExit):
            data_drop.nba(root, NOW)

    def test_football_skips_a_player_on_the_injury_report(self):
        root = self.store([quote('1')], {'1': [12] * 10})
        (root / 'data/boxscores').mkdir()
        boxes = [{'eventId': f'NFL-{n}', 'kickoff': f'2026-10-{n + 1:02d}T00:00Z', 'players': [{'id': '7', 'name': 'A. Back', 'rushYds': 50}],
                  'firstQuarter': {'7': {'rushYds': 12}}} for n in range(10)]
        (root / 'data/boxscores/nfl-2026.jsonl').write_text('\n'.join(map(json.dumps, boxes)))
        row = {'market_type': '1st_quarter_player_rushing_yards', 'player_name': 'A Back', 'selection_type': 'over', 'line': 9.5,
               'odds_american': -150, 'sportsbook': 'draftkings', 'event_start_time': '2026-12-22T01:15Z', 'timestamp': '2026-12-21T14:57:16.97Z'}
        quotes = [row, dict(row, market_type='player_rushing_yards', line=49.5)]
        self.assertEqual([r['quarter'] for r in data_drop.nfl(root, NOW, quotes, lambda who: None)], [True, False])
        self.assertEqual(data_drop.nfl(root, NOW, quotes, lambda who: 'Questionable'), [])

    def rows(self, count=6):
        return [{'player': f'Shai Gilgeous-Alexander {n}', 'athleteId': str(n), 'stat': 'reb', 'line': 9.5, 'odds': -300 - n, 'book': 'DraftKings',
                 'hits': 20 + (n == 0), 'games': 21, 'league': 'NBA', 'quarter': False} for n in range(count)]

    def test_one_line_a_player_season_perfect_first_and_no_player_from_todays_plays(self):
        rows = self.rows(4)
        rows += [dict(rows[1], line=7.5, odds=-450), dict(rows[2], player='Too Short', odds=-900)]
        picked = data_drop.pick_rows(rows, {rows[3]['player']})
        self.assertEqual([r['player'][-1] for r in picked], ['0', '1', '2'])
        self.assertEqual(picked[1]['line'], 9.5)

    def test_the_words_fit_x_and_the_card_passes_the_house_check(self):
        words = data_drop.text(self.rows(8), 'NBA')
        self.assertLessEqual(x_post.tweet_length(buffer_post.with_age_notice(words)), 280)
        self.assertEqual(x_post.x_style(words), [])
        self.assertIn('(21 for 21)', words)
        self.assertIn('#NBA', words)
        for count in (3, 8):
            self.assertEqual(ticket_kit.qa(data_drop.card(self.rows(count), NOW, {}), 'data drop'), [])
        with self.assertRaises(ValueError):
            data_drop.card(self.rows(2), NOW, {})


if __name__ == '__main__':
    unittest.main()
