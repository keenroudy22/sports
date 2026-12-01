"""Prep List (owner, Dec 1): tonight's NBA role changes, not hit-rate streaks."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import prep_list
import x_post

NOW = datetime(2026, 12, 2, 16, 0, tzinfo=timezone.utc)          # 11 AM Eastern, Wednesday
KICK = '2026-12-03T00:30:00Z'                                     # 7:30 PM Eastern
DAY = NOW.date()


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%MZ')


def boxes(athlete, season_minutes, recent):
    out, start = [], datetime(2026, 11, 1, tzinfo=timezone.utc)
    for i, minutes in enumerate(season_minutes + recent):
        out.append({'kickoff': stamp(start + timedelta(days=2 * i)),
                    'players': [{'id': athlete, 'dnp': False, 'stats': {'min': minutes}}]})
    return out


def row(athlete, name, team, stat='pts', line=6.5, recent=(32, 29, 33), hold=None):
    return {'eventId': '9', 'team': team, 'athleteId': athlete, 'name': name, 'stat': stat, 'line': line,
            'book': 'DraftKings', 'kickoff': KICK, 'hold': hold, 'teamAbbr': 'MEM',
            'currentRole': {'minutes': list(recent)}}


GAMES = {'NBA-9': {'id': 'NBA-9', 'providerId': '9', 'kickoff': KICK,
                   'teams': {'home': {'id': '29', 'shortName': 'Grizzlies'}, 'away': {'id': '16', 'shortName': 'Timberwolves'}}}}
INJURIES = {'gameAvailability': {'9': {'rows': [
    {'athleteId': '100', 'name': 'Zach Edey', 'team': '29', 'status': 'Out'},
    {'athleteId': '200', 'name': 'Anthony Edwards', 'team': '16', 'status': 'Out'}]}}}


class PrepList(unittest.TestCase):
    def test_a_role_change_with_a_rotation_teammate_out_is_listed(self):
        rows = [row('1', 'Kris Murray', '29'), row('2', 'Bones Hyland', '16', line=13.5, recent=(17, 28, 24))]
        box = boxes('1', [12] * 8, [32, 29, 33]) + boxes('2', [14] * 8, [17, 28, 24])
        entries = prep_list.candidates(rows, INJURIES, {'100', '200'}, box, GAMES, NOW, DAY)
        self.assertEqual([e['name'] for e in entries], ['Kris Murray', 'Bones Hyland'])
        self.assertEqual(prep_list.line_text(entries[0]),
                         'Grizzlies w/o Edey: Kris Murray 32-29-33 min (12 avg) · 6.5 pts')
        body, shown = prep_list.text(entries, DAY)
        self.assertIn('who gets more run tonight', body)
        self.assertIn('Not a bet.', body)
        self.assertTrue(body.endswith('21+ only'))
        self.assertLessEqual(x_post.tweet_length(body), x_post.LIMIT)

    def test_no_absence_no_jump_or_his_own_listing_means_no_row(self):
        box = boxes('1', [30] * 8, [32, 29, 33])
        steady = prep_list.candidates([row('1', 'Kris Murray', '29')], INJURIES, {'100'}, box, GAMES, NOW, DAY)
        self.assertEqual(steady, [])                                        # 31 vs 30: no jump
        box = boxes('1', [12] * 8, [32, 29, 33])
        self.assertEqual(prep_list.candidates([row('1', 'Kris Murray', '29')], INJURIES, set(), box, GAMES, NOW, DAY), [])
        listed = {'gameAvailability': {'9': {'rows': INJURIES['gameAvailability']['9']['rows']
                                             + [{'athleteId': '1', 'name': 'Kris Murray', 'team': '29', 'status': 'Questionable'}]}}}
        self.assertEqual(prep_list.candidates([row('1', 'Kris Murray', '29')], listed, {'100'}, box, GAMES, NOW, DAY), [])
        held = row('1', 'Kris Murray', '29', hold='Availability: Out')
        self.assertEqual(prep_list.candidates([held], INJURIES, {'100'}, box, GAMES, NOW, DAY), [])

    def test_one_player_per_team_points_first_and_the_post_needs_two_rows(self):
        box = boxes('1', [12] * 8, [32, 29, 33])
        rows = [row('1', 'Kris Murray', '29', stat='reb', line=4.5), row('1', 'Kris Murray', '29', stat='pts')]
        entries = prep_list.candidates(rows, INJURIES, {'100'}, box, GAMES, NOW, DAY)
        self.assertEqual([(e['name'], e['stat']) for e in entries], [('Kris Murray', 'pts')])
        self.assertEqual(prep_list.text(entries, DAY), (None, []))

    def test_post_replaces_the_hit_rate_list_from_dec_2(self):
        rows = [row('1', 'Kris Murray', '29'), row('2', 'Bones Hyland', '16', line=13.5, recent=(17, 28, 24))]
        box = boxes('1', [12] * 8, [32, 29, 33]) + boxes('2', [14] * 8, [17, 28, 24])
        made = prep_list.post({'posts': []}, NOW, rows=rows, injuries=INJURIES, rotation={'100', '200'},
                              boxes=box, games=GAMES)
        self.assertEqual(made['key'], 'prep:NBA:2026-12-02')
        self.assertEqual(made['kind'], 'list')
        self.assertIsNone(prep_list.post({'posts': [{'id': made['key']}]}, NOW, rows=rows, injuries=INJURIES,
                                         rotation={'100', '200'}, boxes=box, games=GAMES))
        before = datetime(2026, 12, 1, 16, tzinfo=timezone.utc)
        self.assertIsNone(prep_list.post({'posts': []}, before, rows=rows, injuries=INJURIES,
                                         rotation={'100', '200'}, boxes=box, games=GAMES))


if __name__ == '__main__':
    unittest.main()
