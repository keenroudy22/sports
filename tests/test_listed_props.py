import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import listed_props


def quote(line, over=-114, under=None, alternates=()):
    return {'line': line, 'over': over, 'under': under, 'alternates': [{'line': n, 'over': o} for n, o in alternates]}


class ListedPropsTests(unittest.TestCase):
    def setUp(self):
        self.game = {'id': 'CFB-1', 'league': 'CFB', 'state': 'pre', 'kickoff': '2026-12-05T01:00Z',
                     'home': {'id': '254'}, 'away': {'id': '2641'}}
        self.players = [['1', 'Noah Bennee', 'TE', '254', 'UTAH'], ['2', 'Jackson Bennee', 'S', '254', 'UTAH'],
                        ['3', 'Thomas Castellanos', 'QB', '2641', 'TTU'], ['4', 'Terrance Carter Jr.', 'TE', '2641', 'TTU'],
                        ['5', 'Away Player', 'RB', '99', 'ELSE']]

    def rows(self, draftkings=None, fanduel=None, have=()):
        record = {'retrievedAt': '2026-12-04T13:30:00Z', 'books': {'draftkings': {'markets': draftkings or {}},
                                                                 'fanduel': {'markets': fanduel or {}}}}
        return listed_props.rows(self.game, record, self.players, have)

    def test_a_player_our_forecast_missed_is_listed_with_the_real_price(self):
        row, = self.rows({'rec': {'Noah Bennee': quote(1.5, -203)}}, {'rec': {'Noah Bennee': quote(1.5, -205, 152)}})
        self.assertEqual((row['athleteId'], row['line'], row['book'], row['pair']), ('1', 1.5, 'FanDuel', {'over': -205, 'under': 152}))
        self.assertEqual((row['state'], row['observedAt'], row['listedOnly']), ('open', '2026-12-04T13:30:00Z', True))
        self.assertNotIn('grade', row)

    def test_a_nickname_matches_one_player_and_a_shared_name_matches_nobody(self):
        self.assertEqual([r['player'] for r in self.rows({'passYds': {'Tommy Castellanos': quote(229.5)}})], ['Thomas Castellanos'])
        self.players.append(['6', 'Tyler Castellanos', 'WR', '2641', 'TTU'])
        self.assertEqual(self.rows({'passYds': {'Tommy Castellanos': quote(229.5)}}), [])
        self.assertEqual(len(self.rows({'passYds': {'Thomas Castellanos': quote(229.5)}})), 1)

    def test_combined_markets_other_teams_and_lines_already_shown_are_left_out(self):
        self.assertEqual(self.rows({'recYds': {'Noah Bennee (UTAH) + Terrance Carter (TTU)': quote(99.5),
                                              'Away Player': quote(20.5)}}), [])
        self.assertEqual(self.rows({'rec': {'Noah Bennee': quote(1.5)}}, have={('1', 'rec')}), [])

    def test_a_one_sided_ladder_shows_the_rung_priced_like_a_main_line(self):
        ladder = quote(59.5, 250, alternates=[(9.5, -1740), (29.5, -170), (34.5, -112), (39.5, 110)])
        row, = self.rows({'recYds': {'Terrance Carter': ladder}})
        self.assertEqual((row['line'], row['odds']), (34.5, -112))
        self.assertNotIn('pair', row)
        row, = self.rows({'att': {'Tommy Castellanos': quote(25.5, -136, alternates=[(27.5, 115)])}})
        self.assertEqual(row['line'], 25.5)

    def test_a_started_game_or_a_missing_capture_lists_nothing(self):
        self.assertEqual(listed_props.rows(self.game, None, self.players), [])
        self.game['state'] = 'in'
        self.assertEqual(self.rows({'rec': {'Noah Bennee': quote(1.5)}}), [])


if __name__ == '__main__':
    unittest.main()
