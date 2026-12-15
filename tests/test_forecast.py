import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores
import fakegames
import forecast
import test_projections

GAMES = test_projections.league(weeks=6)
NOW = forecast.features.when(GAMES[-1]['kickoff']) + timedelta(days=2)


def slate_game(event, kickoff, home='A', away='B'):
    return {'id': f'NFL-{event}', 'league': 'NFL', 'season': 2025, 'seasonType': 2, 'week': 7, 'state': 'pre',
            'timeValid': True, 'neutral': False, 'kickoff': fakegames.stamp(kickoff),
            'home': {'id': home, 'abbreviation': home}, 'away': {'id': away, 'abbreviation': away}}


class InjuryTests(unittest.TestCase):
    def test_only_fresh_out_ir_and_doubtful_entries_remove_a_player(self):
        def entry(pid, status, days_ago):
            return {'id': pid, 'status': status, 'reportedAt': fakegames.stamp(NOW - timedelta(days=days_ago))}
        context = {'leagues': {'NFL': {'teams': {'1': {'players': [
            entry('a', 'Out', 1), entry('b', 'Injured Reserve', 10), entry('c', 'Questionable', 1),
            entry('d', 'Doubtful', 2), entry('e', 'Out', 400), {'id': 'f', 'status': 'Out', 'reportedAt': 'garbage'}]}}}}}
        ruled, limited = forecast.injuries(context, 'NFL', NOW)['1']
        self.assertEqual(ruled, {'a': 'Out', 'b': 'Injured Reserve', 'd': 'Doubtful'})
        self.assertEqual(limited, {'c': 'Questionable'}, 'questionable is not removed, it is cut back')
        self.assertEqual(forecast.injuries({}, 'CFB', NOW), {})

    def test_a_current_successful_read_keeps_a_long_standing_out_listing(self):
        # Audit Dec 14: a player still listed Out today vanished because he was first listed weeks ago.
        def context(status, read_hours_ago):
            return {'leagues': {'NFL': {'status': status, 'checkedAt': fakegames.stamp(NOW - timedelta(hours=read_hours_ago)),
                                        'teams': {'1': {'players': [
                {'id': 'old', 'status': 'Out', 'reportedAt': fakegames.stamp(NOW - timedelta(days=25))},
                {'id': 'q', 'status': 'Questionable', 'reportedAt': fakegames.stamp(NOW - timedelta(days=25))},
                {'id': 'gone', 'status': 'Inactive', 'reportedAt': fakegames.stamp(NOW - timedelta(days=1))}]}}}}}
        ruled, limited = forecast.injuries(context('ok', 1), 'NFL', NOW)['1']
        self.assertEqual(ruled, {'old': 'Out', 'gone': 'Inactive'})
        self.assertEqual(limited, {}, 'an old questionable tag is not a current limit')
        for stale in (context('failed', 1), context('ok', 30)):
            self.assertEqual(forecast.injuries(stale, 'NFL', NOW)['1'][0], {'gone': 'Inactive'})

    def test_roster_reserve_status_fills_a_gap_in_the_injury_feed(self):
        depth = {'teams': {'1': {'positions': [{'key': 'rb', 'players': [
            {'id': 'price', 'name': 'Jadarian Price',
             'availability': {'status': 'Injured Reserve', 'unavailable': True}},
            {'id': 'active', 'name': 'Healthy Runner',
             'availability': {'status': 'Active', 'unavailable': False}},
        ]}]}}}
        ruled, limited = forecast.injuries({}, 'NFL', NOW, depth)['1']
        self.assertEqual(ruled, {'price': 'Injured Reserve'})
        self.assertEqual(limited, {})


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.slate = {'games': [slate_game(801, NOW + timedelta(days=2)),
                                slate_game(802, NOW + timedelta(minutes=30), 'C', 'D'),
                                slate_game(803, NOW + timedelta(days=10), 'C', 'A')]}

    def tearDown(self):
        self.dir.cleanup()

    def publish(self, games=GAMES, context=None, now=NOW):
        return forecast.publish(now, self.root, self.slate, context or {}, {'NFL': games}, {}, log=lambda *_: None)

    def lines(self):
        return boxscores.read_store(self.root / 'nfl-2025.jsonl')

    def test_games_inside_the_hour_or_beyond_eight_days_get_no_forecast(self):
        self.assertEqual(self.publish(), {'nfl-2025.jsonl': 1})
        self.assertEqual([line['gameId'] for line in self.lines()], ['NFL-801'])

    def test_a_snapshot_is_pregame_and_carries_its_inputs_and_uncertainty(self):
        self.publish()
        line = self.lines()[0]
        self.assertLess(forecast.features.when(line['publishedAt']), forecast.features.when(line['kickoff']))
        self.assertEqual(line['inputs']['games'], len(GAMES))
        self.assertEqual(line['inputs']['through'], GAMES[-1]['kickoff'])
        low, high = line['range80']['margin']
        self.assertAlmostEqual((low + high) / 2, line['margin'], delta=0.1)
        self.assertAlmostEqual(line['home']['points'] - line['away']['points'], line['margin'], delta=0.2)
        self.assertTrue(line['why'] and line['model'] == forecast.model_v2.VERSION)
        self.assertIn('A-w1', {p['id'] for p in line['players']['home']['players']})

    def test_an_unchanged_forecast_is_not_republished_and_a_changed_one_supersedes(self):
        self.publish()
        self.assertEqual(self.publish(now=NOW + timedelta(hours=3)), {})
        ruled_out = {'leagues': {'NFL': {'teams': {'A': {'players': [
            {'id': 'A-w1', 'status': 'Out', 'reportedAt': fakegames.stamp(NOW)}]}}}}}
        self.assertEqual(self.publish(context=ruled_out, now=NOW + timedelta(hours=4)), {'nfl-2025.jsonl': 1})
        first, second = self.lines()
        self.assertEqual(second['supersedes'], first['publishedAt'])
        self.assertEqual(second['inputs']['ruledOut']['home'], ['A-w1'])
        self.assertNotIn('A-w1', {p['id'] for p in second['players']['home']['players']})

    def test_a_questionable_player_keeps_a_smaller_share_and_is_marked(self):
        self.publish()
        questionable = {'leagues': {'NFL': {'teams': {'A': {'players': [
            {'id': 'A-w1', 'status': 'Questionable', 'reportedAt': fakegames.stamp(NOW)}]}}}}}
        self.assertEqual(self.publish(context=questionable, now=NOW + timedelta(hours=4)), {'nfl-2025.jsonl': 1})
        first, second = self.lines()
        self.assertEqual(second['inputs']['limited']['home'], ['A-w1'])
        before = next(p for p in first['players']['home']['players'] if p['id'] == 'A-w1')
        after = next(p for p in second['players']['home']['players'] if p['id'] == 'A-w1')
        self.assertTrue(after.get('limited'), 'the projection says the player is limited')
        if before.get('targets') and after.get('targets'):
            self.assertLess(after['targets'][0], before['targets'][0], 'a limited player projects for less volume')

    def test_small_moves_are_not_material_but_real_ones_are(self):
        self.publish()
        base = self.lines()[0]
        nudged = {**base, 'margin': base['margin'] + 0.3, 'total': base['total'] - 0.4}
        self.assertFalse(forecast.material(nudged, base))
        self.assertTrue(forecast.material({**base, 'margin': base['margin'] + 0.6}, base))
        self.assertTrue(forecast.material({**base, 'model': 'v9.9'}, base))
        self.assertTrue(forecast.material({**base, 'projectionModel': 'v9.9'}, base), 'a new projection version republishes')
        self.assertTrue(forecast.material({**base, 'kickoff': '2099-01-01T00:00Z'}, base), 'a moved kickoff republishes')

    def test_the_committed_forecast_store_is_append_only(self):
        self.assertEqual(boxscores.verify(forecast.STORE), [])


if __name__ == '__main__':
    unittest.main()


class LateSnapshotTests(PublishTests):
    def late(self, context=None, now=NOW):
        return forecast.publish(now, self.root, self.slate, context or {}, {'NFL': GAMES}, {}, log=lambda *_: None, late=True)

    def test_a_late_snapshot_covers_the_hour_and_needs_a_changed_injury_list(self):
        self.assertEqual(self.late(), {'nfl-2025.jsonl': 1}, 'the game 30 minutes out gets its first late snapshot')
        first = self.lines()[-1]
        self.assertEqual(first['gameId'], 'NFL-802')
        self.assertTrue(first.get('late'))
        self.assertEqual(self.late(now=NOW + timedelta(minutes=5)), {}, 'same injuries: rating drift earns no late line')
        out = {'leagues': {'NFL': {'teams': {'C': {'players': [
            {'id': 'C-w1', 'status': 'Out', 'reportedAt': fakegames.stamp(NOW)}]}}}}}
        self.assertEqual(self.late(context=out, now=NOW + timedelta(minutes=10)), {'nfl-2025.jsonl': 1})
        second = self.lines()[-1]
        self.assertTrue(second.get('late'))
        self.assertEqual(second['inputs']['ruledOut']['home'], ['C-w1'])
        self.assertEqual(second['supersedes'], first['publishedAt'])
        self.assertEqual(self.publish(), {'nfl-2025.jsonl': 1}, 'the regular publish still leaves the hour alone')
        self.assertEqual(self.lines()[-1]['gameId'], 'NFL-801')


class QuarterbackAdjustedPublishTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.games = test_projections.league(weeks=8)
        for game in self.games:
            for side in ('home', 'away'):
                team = game[side]['id']
                changed = team == 'A' and game['week'] >= 7
                if changed:
                    for player in game['players']:
                        if str(player.get('team')) == team and player.get('pos') == 'QB':
                            player['att'] = 0
                game['players'].append({'id': 'A2' if changed else f'{team}-qb', 'team': team, 'pos': 'QB', 'att': 30})
                if changed:
                    game[side]['score'] -= 10
                    game['teams'][team]['points'] -= 10
        self.now = forecast.features.when(self.games[-1]['kickoff']) + timedelta(days=2)
        self.slate = {'games': [slate_game(901, self.now + timedelta(days=2))]}

    def tearDown(self):
        self.dir.cleanup()

    def publish(self, context=None, now=None):
        return forecast.publish(now or self.now, self.root, self.slate, context or {},
                                {'NFL': self.games}, {}, log=lambda *_: None)

    def lines(self):
        return boxscores.read_store(self.root / 'nfl-2025.jsonl')

    def test_confirmed_usual_starting_quarterback_out_moves_the_team_score(self):
        self.publish()
        before = self.lines()[-1]
        usual = forecast.starters.usual_starter(self.games, 'A', self.now, forecast.starters.RECENT)
        self.assertEqual(usual, 'A2')
        context = {'leagues': {'NFL': {'teams': {'A': {'players': [
            {'id': usual, 'status': 'Out', 'reportedAt': fakegames.stamp(self.now)}]}}}}}
        self.assertEqual(self.publish(context=context, now=self.now + timedelta(hours=4)), {'nfl-2025.jsonl': 1})
        after = self.lines()[-1]
        self.assertTrue(after['inputs']['qbOut']['home'])
        self.assertFalse(after['inputs']['qbOut']['away'])
        self.assertIn('qbOut', after['inputs']['adjustments'])
        self.assertLess(after['home']['points'], before['home']['points'])
        self.assertLess(after['homeWinProb'], before['homeWinProb'])
        self.assertIn('starting-quarterback absence adjustment', after['why'])
