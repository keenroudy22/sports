import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import football_pick_check as check

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
stamp = lambda when: when.strftime('%Y-%m-%dT%H:%MZ')


def game(number, days, rushers, against='2'):
    players = [{'id': key, 'name': name, 'team': '1', 'car': car, 'rushYds': yards, 'att': 0}
               for key, name, car, yards in rushers]
    players.append({'id': '9', 'name': 'Quarter Back', 'team': '1', 'car': 8, 'rushYds': 30, 'att': 30})
    return {'eventId': str(number), 'kickoff': stamp(NOW - timedelta(days=days)), 'league': 'NFL', 'extractor': 1,
            'hash': str(number), 'home': {'id': '1', 'abbreviation': 'LAR'}, 'away': {'id': against, 'abbreviation': 'KC'},
            'players': players}


class FootballPickCheck(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for folder in ('data/boxscores', 'data/prop-odds', 'site/data'):
            (self.root / folder).mkdir(parents=True)
        backs = [(21, 16, 90, 4, 20), (14, 15, 80, 6, 30), (7, 4, 16, 18, 95), (3, 5, 14, 17, 107)]
        rows = [game(i, days, [('7', 'Kyren Williams', a, b), ('8', 'Blake Corum Jr.', c, d)], '2' if i else '5')
                for i, (days, a, b, c, d) in enumerate(backs)]
        (self.root / 'data/boxscores/nfl-2026.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        def quote(read, odds, kick):
            return {'gameId': 'NFL-10', 'kickoff': stamp(kick), 'retrievedAt': stamp(read), 'books': {'draftkings': {
                'markets': {'rushYds': {'Kyren Williams': {'line': 45.5, 'over': -110, 'under': -110, 'alternates': [
                    {'line': 24.5, 'over': odds}, {'line': 4.5, 'over': -5000}]}}}}}}
        self.quotes = [quote(NOW - timedelta(hours=5), -300, NOW + timedelta(hours=9)),
                       quote(NOW - timedelta(hours=1), -366, NOW + timedelta(hours=9)),
                       quote(NOW - timedelta(days=7), -200, NOW - timedelta(days=6))]
        (self.root / 'data/prop-odds/nfl-2026.jsonl').write_text(''.join(json.dumps(q) + '\n' for q in self.quotes))
        (self.root / 'site/data/slate.json').write_text(json.dumps({'games': [
            {'id': 'NFL-10', 'home': {'id': '1', 'abbreviation': 'LAR'}, 'away': {'id': '2', 'abbreviation': 'KC'}}]}))

    def test_a_back_who_lost_the_job_is_flagged_even_at_a_low_number(self):
        report = check.check('Kyren Williams', NOW, self.root)
        self.assertEqual(report['carryShare'], 20)      # 9 of the backs' last 44; the quarterback's runs do not count
        self.assertIn('rushing overs off every ticket', report['warnings'][0])
        self.assertIsNone(next(iter(check.check('Blake Corum', NOW, self.root)['warnings']), None))

    def test_it_reads_the_newest_price_for_the_next_game_only(self):
        report = check.check('7', NOW, self.root)
        self.assertEqual([(r['line'], r['over']) for r in report['rungs']], [(45.5, -110), (24.5, -366), (4.5, -5000)])
        words = check.text(report, self.root)
        self.assertIn('o24.5 -366 (needs 79%, won 2 of 4) · line is 50% of his average', words)
        self.assertNotIn('o4.5', words)
        self.assertIn('already played KC this season: [80, 16, 14]', words)

    def test_a_number_finds_its_own_player_and_never_one_the_box_score_left_unnamed(self):
        path = self.root / 'data/boxscores/nfl-2026.jsonl'
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        for row in rows:
            row['players'].insert(0, {'id': '55', 'team': '1', 'car': 1})
        rows[-1]['players'][1].pop('name')                  # his own last box score has no name either
        path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        self.assertEqual(check.check('7', NOW, self.root)['player'], 'Kyren Williams')
        self.assertIsNone(check.check('4040', NOW, self.root))

    def blanked(self, played, team='1'):
        path = self.root / 'data/boxscores/nfl-2026.jsonl'
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[2]['players'] = [p for p in rows[2]['players'] if p['id'] != '7']
        if team != '1':
            rows[2]['home']['id'] = team
        path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        return check.check('Kyren Williams', NOW, self.root, played=played)

    def test_a_game_he_played_without_a_stat_is_a_zero_not_a_missing_game(self):
        report = self.blanked(lambda league, athlete, season: {'0', '1', '2', '3'} if athlete == '7' else set())
        self.assertEqual([g['stats'].get('rushYds') or 0 for g in report['games']], [90, 80, 0, 14])
        words = check.text(report, self.root)
        self.assertIn('Played without a single stat on', words)
        self.assertIn('won 2 of 4', words)

    def test_a_game_he_missed_stays_out(self):
        report = self.blanked(lambda *a: {'0', '1', '3'})
        self.assertEqual(len(report['games']), 3)
        self.assertNotIn('without a single stat', check.text(report, self.root))

    def test_a_game_for_another_team_is_not_guessed(self):
        self.assertEqual(len(self.blanked(lambda *a: {'0', '1', '2', '3'}, team='77')['games']), 3)

    def test_an_unreadable_list_of_games_is_said_out_loud(self):
        self.assertIn('Could not check for games', check.text(self.blanked(lambda *a: None), self.root))

    def test_a_game_he_was_scratched_from_is_not_played(self):
        events = [{'eventId': '1'}, {'eventId': '2', 'didNotPlay': True}, {'eventId': '3', 'didNotDress': True}]
        real, check.boxscores.fetch_json = check.boxscores.fetch_json, lambda url, attempts=1: {
            'seasonTypes': [{'categories': [{'events': events}, {}]}]}
        self.addCleanup(setattr, check.boxscores, 'fetch_json', real)
        self.assertEqual(check.played_events('nfl', '7', 2026), {'1'})
        check.boxscores.fetch_json = lambda url, attempts=1: {'seasonTypes': []}
        self.assertIsNone(check.played_events('nfl', '7', 2026))

    def test_a_zero_after_a_trade_counts_for_the_new_team(self):
        side = lambda number, home, players: {'eventId': number, 'kickoff': stamp(NOW - timedelta(days=30 - int(number))),
                                              'home': {'id': home, 'abbreviation': 'A'}, 'away': {'id': '9', 'abbreviation': 'B'},
                                              'players': players}
        me = lambda team: [{'id': '7', 'name': 'Kyren Williams', 'team': team, 'recYds': 40}]
        games = [side('1', '1', me('1')), side('2', '3', []), side('3', '3', me('3'))]
        self.assertEqual([g['blank'] for g in check.log(games, '7', {'1', '2', '3'})], [False, True, False])

    def test_an_unknown_name_says_nothing(self):
        self.assertIsNone(check.check('Nobody Atall', NOW, self.root))


if __name__ == '__main__':
    unittest.main()
