import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import sport_box


class NBASummaryTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((Path(__file__).parent / 'fixtures/espn/nba-401859967-summary.json').read_text())

    def extract(self):
        return sport_box.extract(self.payload, '401859967', '2026-10-09T18:00:00Z')

    def test_real_final_keys_dnp_and_postseason_are_preserved(self):
        row = self.extract()
        self.assertEqual((row['season'], row['seasonType'], len(row['players'])), (2026, 3, 30))
        og = next(p for p in row['players'] if p['id'] == '3934719')
        self.assertEqual(og['stats']['pts'], 11)
        self.assertEqual((og['stats']['fgm'], og['stats']['fga'], og['stats']['fg3m']), (3, 11, 1))
        self.assertEqual(og['stats']['pra'], 19)
        self.assertEqual(og['stats']['min'], 33)
        self.assertEqual(og['group'], 'F')
        self.assertTrue(all(p['stats'] == {} for p in row['players'] if p['dnp']))

    def test_missing_stat_does_not_create_zero_or_combination(self):
        group = self.payload['boxscore']['players'][0]['statistics'][0]
        group['athletes'][0]['stats'][group['keys'].index('points')] = '--'
        stats = self.extract()['players'][0]['stats']
        self.assertNotIn('pts', stats); self.assertNotIn('pra', stats)

    def test_keys_drive_stats_even_after_column_reorder(self):
        group = self.payload['boxscore']['players'][0]['statistics'][0]
        group['keys'].reverse()
        for a in group['athletes']: a['stats'].reverse()
        self.assertEqual(self.extract()['players'][0]['stats']['pts'], 11)

    def test_minutes_seconds(self):
        group = self.payload['boxscore']['players'][0]['statistics'][0]
        group['athletes'][0]['stats'][0] = '33:30'
        self.assertEqual(self.extract()['players'][0]['stats']['min'], 33.5)

    def test_mismatched_event_league_unfinished_and_missing_columns_refused(self):
        original = copy.deepcopy(self.payload)
        for edit in ('event', 'league', 'unfinished', 'columns', 'duplicate'):
            self.payload = copy.deepcopy(original)
            if edit == 'event': self.payload['header']['id'] = '123'
            elif edit == 'league': self.payload['header']['league']['slug'] = 'nfl'
            elif edit == 'unfinished': self.payload['header']['competitions'][0]['status']['type']['completed'] = False
            elif edit == 'columns': self.payload['boxscore']['players'][0]['statistics'][0]['athletes'][0]['stats'].pop()
            else:
                group = self.payload['boxscore']['players'][0]['statistics'][0]
                group['athletes'].append(group['athletes'][0])
            with self.assertRaises(ValueError): self.extract()

    def test_preseason_is_flagged_never_reclassified(self):
        self.payload['header']['season'] = {'year': 2027, 'type': 1}
        self.assertEqual(self.extract()['seasonType'], 1)

    def test_college_box_uses_the_same_verified_stat_contract(self):
        self.payload['header']['league'] = {'id': '41', 'slug': 'mens-college-basketball'}
        row = sport_box.extract(self.payload, '401859967', '2026-10-09T18:00:00Z', 'CBB')
        self.assertEqual((row['league'], row['eventId']), ('CBB', 'CBB-401859967'))
        self.assertIn('/mens-college-basketball/summary?', row['source'])
        self.assertNotIn('quarterEvidence', row)
        self.assertEqual(row['players'][0]['stats']['pts'], 11)

    def test_college_box_rejects_an_nba_identity(self):
        with self.assertRaises(ValueError):
            sport_box.extract(self.payload, '401859967', '2026-10-09T18:00:00Z', 'CBB')

    def test_college_capture_covers_later_matchups_before_deepening_early_ones(self):
        now = datetime(2026, 11, 13, 15, tzinfo=timezone.utc)
        games = [
            {'id': str(i), 'season': 2027, 'status': 'scheduled', 'kickoff': '2026-11-14T00:00:00Z',
             'teams': {'away': {'id': str(i)}, 'home': {'id': str(100 + i)}}}
            for i in range(10)
        ]
        history = [
            {'eventId': f'{depth}{i}', 'season': 2027, 'away': {'id': str(i)}, 'home': {'id': str(100 + i)}}
            for depth in range(3) for i in range(10)
        ]
        history.insert(0, {**history[0], 'eventId': 'old', 'season': 2026})
        ordered = sport_box.cbb_capture_order(games, history, {'CBB-00': {}}, now)
        self.assertEqual(ordered[:9], [f'0{i}' for i in range(1, 10)])
        self.assertEqual(ordered[9], '10')
        self.assertNotIn('old', ordered)
        self.assertEqual(len(ordered), len(set(ordered)))

    def test_exact_final_refresh_reads_only_the_published_event(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            calls = []
            def fetch(url):
                calls.append(url)
                return self.payload
            result = sport_box.refresh_events(
                ['NBA-401859967', 'NBA-401859967'], root=root, fetch=fetch,
                now=datetime(2026, 10, 9, 20, tzinfo=timezone.utc))
            self.assertEqual((result['captured'], result['requests'], result['events']),
                             (1, 1, ['NBA-401859967']))
            self.assertEqual(len(calls), 1)
            self.assertEqual(sport_box.refresh_events(
                ['NBA-401859967'], root=root, fetch=fetch,
                now=datetime(2026, 10, 9, 21, tzinfo=timezone.utc))['requests'], 0)


if __name__ == '__main__': unittest.main()


class NBACaptureOrderTests(unittest.TestCase):
    def test_confirmed_ungraded_game_and_missing_finals_precede_rechecks(self):
        final_ids = ['41', '42', '41']
        history = [{'eventId': '43'}, {'eventId': '44'}, {'eventId': '42'}]
        saved = {'NBA-41': {}, 'NBA-44': {}}
        plays = [{'eventId': 'NBA-41'}, {'eventId': 'NBA-43'}, {'eventId': 'NBA-80'},
                 {'eventId': 'NBA-42', 'result': 'win'}]
        self.assertEqual(sport_box.nba_capture_order(final_ids, history, saved, plays),
                         ['43', '42', '41', '44'])

    def test_the_48_hour_read_of_a_played_game_is_due_at_its_cutoff_and_goes_first(self):
        from datetime import timedelta
        kickoff = '2026-12-13T00:30:00Z'
        start = datetime(2026, 12, 13, 0, 30, tzinfo=timezone.utc)
        saved = {'kickoff': kickoff, 'retrievedAt': '2026-12-13T03:30:00Z'}
        self.assertFalse(sport_box.recheck_due(saved, start + timedelta(hours=30)), 'no 24-hour recheck under the rule')
        self.assertTrue(sport_box.recheck_due(saved, start + timedelta(hours=51)))
        self.assertFalse(sport_box.recheck_due(dict(saved, retrievedAt='2026-12-15T04:00:00Z'), start + timedelta(hours=60)))
        old = {'kickoff': '2026-12-01T00:30:00Z', 'retrievedAt': '2026-12-01T03:30:00Z'}
        self.assertTrue(sport_box.recheck_due(old, datetime(2026, 12, 2, 4, tzinfo=timezone.utc)))
        self.assertTrue(sport_box.recheck_due(saved, start + timedelta(hours=30), league='CBB'))
        order = sport_box.nba_capture_order(
            ['50', '51', '52'], [], {'NBA-50': {'kickoff': '2026-11-01T00:30:00Z', 'retrievedAt': '2026-11-01T03:00:00Z'},
                                     'NBA-51': saved}, [{'eventId': 'NBA-52'}], start + timedelta(hours=52))
        self.assertEqual(order, ['52', '51', '50'])

