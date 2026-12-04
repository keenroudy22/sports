import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import pick_check
import why_facts

NOW = datetime(2026, 12, 4, 20, 0, tzinfo=timezone.utc)
DAL, SA, UTA = '6', '24', '26'


def nba(number, days, home, away, players, kind=2):
    return {'eventId': f'NBA-{number}', 'league': 'NBA', 'season': 2027, 'seasonType': kind,
            'kickoff': (NOW - timedelta(days=days)).strftime('%Y-%m-%dT%H:%MZ'),
            'teams': {home: {'abbr': home}, away: {'abbr': away}},
            'players': [{'id': who, 'team': team, 'group': 'G', 'stats': {'min': minutes, 'ast': assists, 'reb': 2}}
                        for who, team, assists, minutes in players]}


def games():
    """Castle (1) passes more when Fox (2) sits. Dallas gives up the most assists."""
    out = []
    for i in range(8):
        fox = i % 2 == 0
        rival = DAL if i in (0, 7) else UTA
        team = [('1', SA, 4 if fox else 9, 30), ('3', SA, 8, 30), ('2', SA, 8 if fox else 0, 30 if fox else 0)]
        out.append(nba(i, 20 - i, SA, rival, team + [('5', rival, 5, 30)]))
        out.append(nba(50 + i, 20 - i, DAL, UTA, [('5', DAL, 3, 30), ('6', UTA, 30, 30)]))
    return out


class WhyFacts(unittest.TestCase):
    def setUp(self):
        self.games = why_facts.finals(games(), NOW)

    def test_it_says_what_happened_when_these_teams_met(self):
        self.assertEqual([v for _, v in why_facts.met(self.games, '1', DAL, 'ast')], [4, 9])

    def test_the_opponent_is_ranked_by_what_it_gives_up(self):
        given = why_facts.allowed(self.games, DAL, 'ast')
        self.assertEqual((given['rank'], given['of']), (1, 2))      # a team with a short schedule does not rank
        self.assertGreater(given['average'], 20)
        self.assertIsNone(why_facts.allowed(self.games, 'nobody', 'ast'))

    def test_a_teammate_sitting_is_compared_with_him_playing(self):
        split = why_facts.without(self.games, '1', '2', 'ast')
        self.assertEqual((split['sat'], split['satGames'], split['there'], split['thereGames']), (9, 4, 4, 4))
        self.assertIsNone(why_facts.without(self.games[:4], '1', '2', 'ast'))      # too few games to say anything

    def test_the_sentences_read_like_a_person_wrote_them(self):
        said = why_facts.lines(self.games, '1', DAL, 'ast', 5.5, 'DAL', [{'id': '2', 'name': "De'Aaron Fox"}], 5)
        self.assertIn('Already played DAL this season: 4, 9 assists', said)
        self.assertFalse(any(s.startswith('Somebody') for s in said))      # every game cleared it, so it says nothing
        self.assertIn("Without De'Aaron Fox: 9 assists in 4 games, against 4 in 4 with De'Aaron Fox", said)
        self.assertTrue(any(s.startswith('DAL gives up') and '1st most of 2' in s for s in said), said)
        self.assertEqual([why_facts.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 102, 111)],
                         ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '102nd', '111th'])

    def test_preseason_and_games_not_played_yet_are_left_out(self):
        extra = [nba(90, 60, SA, DAL, [('1', SA, 40, 30)], kind=1), nba(91, -1, SA, DAL, [('1', SA, 41, 30)])]
        self.assertEqual(len(why_facts.finals(games() + extra, NOW)), len(self.games))

    def test_football_share_shows_a_back_losing_the_job(self):
        rows = []
        for i in range(6):
            mine = 20 if i < 3 else 5
            rows.append({'eventId': str(i), 'league': 'NFL', 'season': 2026, 'seasonType': 2,
                         'kickoff': (NOW - timedelta(days=50 - 7 * i)).strftime('%Y-%m-%dT%H:%MZ'),
                         'home': {'id': '1', 'abbreviation': 'LAR'}, 'away': {'id': '2', 'abbreviation': 'KC'},
                         'players': [{'id': '7', 'team': '1', 'car': mine, 'rushYds': 4 * mine},
                                     {'id': '8', 'team': '1', 'car': 25 - mine, 'rushYds': 80}]})
        said = why_facts.lines(why_facts.finals(rows, NOW), '7', '2', 'rushYds', 45.5, 'KC')
        self.assertIn("His share of the team's carries: 20% over the last 3, 80% before that", said)

    def test_the_player_report_prints_them_for_tonight(self):
        lines = [{'stat': 'ast', 'line': 5.5}]
        absent = [{'id': '2', 'name': 'Fox', 'team': 'his team', 'rotation': True, 'status': 'Out'},
                  {'id': '3', 'name': 'Harper', 'team': 'his team', 'rotation': True, 'status': 'Day-To-Day'}]
        found = pick_check.reasons('1', {'team': DAL, 'teamAbbr': 'DAL'}, lines, absent, NOW, games())
        self.assertTrue(any('Without Fox' in s for s in found['ast']))
        self.assertFalse(any('Harper' in s for s in found['ast']))
        self.assertEqual(pick_check.reasons('1', {}, lines, absent, NOW, games()), {})


if __name__ == '__main__':
    unittest.main()
