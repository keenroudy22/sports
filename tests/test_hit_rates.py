import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import hit_rates

NOW = datetime(2026, 12, 21, 18, tzinfo=timezone.utc)
MAYE, DEVITO = {'name': 'Drake Maye', 'teamId': '17', 'pos': 'QB'}, {'name': 'Tommy DeVito', 'teamId': '17', 'pos': 'QB'}


def box(n, passer, yards, extra=()):
    players = [dict(passer, att=30), {'name': 'Hunter Henry', 'teamId': '17', 'recYds': yards, 'rec': 2}, *extra]
    return {'eventId': str(n), 'kickoff': f'2026-11-{n:02d}T18:00Z', 'home': {'id': '17', 'abbreviation': 'NE'},
            'away': {'id': '1', 'abbreviation': 'X'}, 'players': players}


class HitRatesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        relief = box(4, MAYE, 5, [dict(DEVITO, att=3)])
        rows = [box(1, MAYE, 0), box(2, MAYE, 0), box(3, MAYE, 0), relief, box(5, DEVITO, 25), box(6, DEVITO, 31), box(7, DEVITO, 40)]
        self.write('data/boxscores/nfl-2026.jsonl', rows)
        self.write('data/prop-odds/nfl-2026.jsonl', [{'gameId': 'NFL-9', 'retrievedAt': '2026-12-21T17:00:00Z', 'books': {'draftkings': {
            'markets': {'recYds': {'Hunter Henry': {'line': 34.5, 'over': -110, 'alternates': [{'line': 19.5, 'over': -240}, {'line': 14.5, 'over': -400}]}}}}}}])

    def write(self, name, rows):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(json.dumps(r) for r in rows))

    def test_counts_only_games_the_quarterback_led(self):
        log, count = hit_rates.logs(self.root, 'NFL', 'NE', ['Tommy DeVito'])
        self.assertEqual(count, 3)                    # his three relief attempts are not a start
        rows = hit_rates.rates(log, hit_rates.prices(self.root, 'NFL-9', NOW), 'NFL')
        self.assertEqual([(r['line'], r['hits'], r['games'], r['odds']) for r in rows], [(19.5, 3, 3, -240)])

    def test_whole_season_and_without(self):
        self.assertEqual(hit_rates.logs(self.root, 'NFL', 'NE')[1], 7)
        self.assertEqual(hit_rates.logs(self.root, 'NFL', 'NE', absent=['Drake Maye'])[1], 3)
        self.assertEqual(hit_rates.logs(self.root, 'NFL', 'KC')[1], 0)

    def test_nba_without_a_player_who_did_not_play(self):
        def game(n, star):
            return {'eventId': str(n), 'kickoff': f'2026-11-{n:02d}T18:00Z', 'seasonType': 2, 'teams': {'20': {'abbr': 'PHI'}, '1': {'abbr': 'X'}},
                    'players': [{'name': 'Joel Embiid', 'team': '20', 'stats': {'min': star}}, {'name': 'Tyrese Maxey', 'team': '20', 'stats': {'min': 36, 'ast': n}}]}
        self.write('data/sport-box/nba-2027.jsonl', [game(1, 30), game(2, 0), game(3, None)])
        log, count = hit_rates.logs(self.root, 'NBA', 'PHI', absent=['Joel Embiid'])
        self.assertEqual((count, [v['ast'] for v in log['tyrese maxey']['values']]), (2, [2, 3]))

    def test_an_old_price_is_no_price(self):
        self.assertEqual(hit_rates.prices(self.root, 'NFL-9', datetime(2026, 12, 21, 23, tzinfo=timezone.utc)), [])


if __name__ == '__main__':
    unittest.main()
