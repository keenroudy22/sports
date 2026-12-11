import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import prop_spots
import pick_check
import why_facts

NOW = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
TIP = (NOW + timedelta(hours=9)).strftime('%Y-%m-%dT%H:%MZ')
TEAMS = [str(n) for n in range(1, 31)]


def games():
    """Thirty teams, ten rounds. Team 1 gives up the most rebounds to centers and team 30 the fewest."""
    out = []
    for turn in range(10):
        for i in range(0, 30, 2):
            home, away = TEAMS[i], TEAMS[(i + 1 + 2 * turn) % 30]
            out.append({'eventId': f'NBA-{turn}-{i}', 'league': 'NBA', 'season': 2027, 'seasonType': 2,
                        'kickoff': (NOW - timedelta(days=40 - turn)).strftime('%Y-%m-%dT%H:%MZ'),
                        'teams': {home: {'abbr': 'T' + home}, away: {'abbr': 'T' + away}},
                        'players': [{'id': 'c' + t, 'team': t, 'group': 'C',
                                     'stats': {'min': 30, 'reb': 40 - int(other), 'pts': 10 if turn < 5 else 20, 'ast': 5}}
                                    for t, other in ((home, away), (away, home))]})
    return out


def quote(who, team, book, stat, line, over, under, event='NBA-9'):
    return {'eventId': event, 'athleteId': who, 'name': who, 'team': team, 'teamAbbr': 'T' + team, 'book': book,
            'stat': stat, 'line': line, 'over': over, 'under': under, 'kickoff': TIP}


class PropSpots(unittest.TestCase):
    def setUp(self):
        self.games = why_facts.finals(games(), NOW)

    def test_the_side_follows_what_the_opponent_gives_up(self):
        sides = {t: (prop_spots.rebound_spot(self.games, 'c15', t) or {}).get('side') for t in ('1', '10', '15', '26', '30')}
        self.assertEqual(sides, {'1': 'over', '10': 'over', '15': None, '26': 'under', '30': 'under'})

    def test_it_takes_the_easier_number_and_skips_a_bad_price(self):
        rows = [quote('c15', '15', 'DraftKings', 'reb', 9.5, -110, -110), quote('c15', '15', 'FanDuel', 'reb', 8.5, -120, -110),
                quote('c15', '15', 'Other', 'reb', 7.5, -190, 150), quote('c1', '1', 'DraftKings', 'reb', 9.5, -110, -110)]
        found = {s['player']: s for s in prop_spots.board(rows, self.games, NOW) if s['stat'] == 'reb'}
        self.assertEqual((found['c15']['side'], found['c15']['line'], found['c15']['book']), ('over', 8.5, 'FanDuel'))
        self.assertIn('T1 gives up 39 rebounds a game to centers, 1st most of 30', found['c15']['why'])
        self.assertNotIn('c1', found)      # team 15 sits in the middle, so it says nothing about him

    def test_points_only_lists_the_under_on_a_hot_scorer(self):
        rows = [quote('c15', '15', 'DraftKings', 'pts', 15.5, -110, -110), quote('c16', '16', 'DraftKings', 'pts', 19.5, -110, -110)]
        found = prop_spots.board(rows, self.games, NOW)
        self.assertEqual([(s['player'], s['side']) for s in found], [('c15', 'under')])
        self.assertIn('hot scorer: last five average 20', prop_spots.text(found))

    def test_assists_list_the_over_only_on_a_line_well_under_his_average(self):
        rows = [quote('c15', '15', 'DraftKings', 'ast', 4.5, -120, -110), quote('c15', '15', 'FanDuel', 'ast', 3.5, -130, 100),
                quote('c16', '16', 'DraftKings', 'ast', 4.5, -115, -115)]
        found = [s for s in prop_spots.board(rows, self.games, NOW) if s['stat'] == 'ast']
        self.assertEqual([(s['player'], s['side'], s['line'], s['book']) for s in found], [('c15', 'over', 3.5, 'FanDuel')])
        self.assertIn('under his season average of 5.0 assists, 30 minutes', prop_spots.text(found))

    def test_it_names_the_games_with_no_spot(self):
        rows = [quote('c15', '15', 'DraftKings', 'reb', 8.5, -110, -110), quote('c1', '1', 'DraftKings', 'reb', 9.5, -110, -110),
                quote('c16', '16', 'DraftKings', 'reb', 9.5, -110, -110, event='NBA-8'),
                quote('c17', '17', 'DraftKings', 'reb', 9.5, -110, -110, event='NBA-8')]
        found = prop_spots.board(rows, self.games, NOW)
        self.assertEqual({s['player'] for s in found}, {'c15'})   # team 15 is mid-table, so c1 has no spot
        unspotted = prop_spots.quiet(rows, found, NOW)
        self.assertEqual([who for _, who in unspotted], ['T16 v T17'])
        self.assertIn('No spot in 1 NBA games: T16 v T17', prop_spots.text(found, unspotted))

    def test_a_game_that_has_started_is_gone(self):
        rows = [quote('c15', '15', 'FanDuel', 'reb', 8.5, -120, -110), quote('c1', '1', 'FanDuel', 'reb', 8.5, -120, -110)]
        self.assertEqual(prop_spots.board(rows, self.games, NOW + timedelta(hours=10)), [])
        self.assertIn('No NBA or college spots', prop_spots.text([]))

    def test_the_player_report_says_which_rebound_side_has_paid(self):
        found = pick_check.reasons('c15', {'team': '30', 'teamAbbr': 'T30'}, [{'stat': 'reb', 'line': 8.5}], [], NOW, games())
        self.assertTrue(any('REBOUND SPOT: the under' in s for s in found['reb']), found)

    def college(self):
        """Ten teams, and the one numbered 10 gives up the fewest rushing yards."""
        rows = [{'eventId': f'{turn}-{i}', 'league': 'CFB', 'season': 2026, 'seasonType': 2,
                 'kickoff': (NOW - timedelta(days=70 - 7 * turn)).strftime('%Y-%m-%dT%H:%MZ'),
                 'home': {'id': str(i), 'abbreviation': f'T{i}'}, 'away': {'id': str(i + 5), 'abbreviation': f'T{i + 5}'},
                 'players': [{'id': f'r{i}', 'name': f'Runner {i}', 'team': str(i), 'car': 15, 'rushYds': 200 - 15 * (i + 5)},
                             {'id': f'r{i + 5}', 'name': f'Runner {i + 5}', 'team': str(i + 5), 'car': 15, 'rushYds': 200 - 15 * i}]}
                for turn in range(5) for i in range(1, 6)]
        return why_facts.finals(rows, NOW)

    def test_college_lists_the_rushing_under_against_a_good_defense_only(self):
        games = self.college()
        self.assertIsNone(prop_spots.college_spot(games, '1', 'rushYds'))
        self.assertIsNone(prop_spots.college_spot(games, '10', 'recYds'))       # no matchup effect there, so never a spot
        self.assertEqual(prop_spots.college_spot(games, '10', 'rushYds')['rank'], 10)
        rung = lambda line, over, under: {'line': line, 'over': over, 'under': under}
        captures = {'CFB-1': {'kickoff': TIP, 'books': {
            'draftkings': {'markets': {'rushYds': {'Runner 5': rung(44.5, -110, -110), 'Runner 10': rung(60.5, -110, -110)}}},
            'fanduel': {'markets': {'rushYds': {'Runner 5 Jr.': rung(47.5, -110, -114)}, 'recYds': {'Runner 5': rung(20.5, -110, -110)}}}}},
            'NFL-1': {'kickoff': TIP, 'books': {'draftkings': {'markets': {'rushYds': {'Runner 5': rung(44.5, -110, -110)}}}}}}
        slate = {'CFB-1': {'home': {'id': '5', 'abbreviation': 'T5'}, 'away': {'id': '10', 'abbreviation': 'T10'}}}
        people = {('runner', '5'): 'r5', ('runner', '10'): 'r10'}
        found = prop_spots.college_board(captures, games, slate, people)
        self.assertEqual({(s['team'], s['side'], s['stat']) for s in found}, {('T5', 'under', 'rushYds')})
        self.assertIn('10th most of 10', prop_spots.text(found))


if __name__ == '__main__':
    unittest.main()
