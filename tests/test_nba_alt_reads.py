"""DraftKings NBA alternate reads (owner, Dec 1: "yes add the nba alt reads")."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import boxscores
import nba_player_props as n
import nba_quarters
import pick_check

NOW = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)
STAMP = boxscores.stamp(NOW)


def game(event='100', kickoff='2026-12-02T00:00:00Z', home=('8', 'Detroit Pistons', 'DET'),
         away=('2', 'Boston Celtics', 'BOS')):
    teams = {'home': dict(zip(('id', 'name', 'abbreviation'), home)),
             'away': dict(zip(('id', 'name', 'abbreviation'), away))}
    return {'providerId': event, 'season': 2027, 'status': 'scheduled', 'seasonType': 'regular-season',
            'kickoff': kickoff, 'teams': teams}


def rosters(*games):
    out = {}
    for g in games:
        for t in g['teams'].values():
            out[t['id']] = {'team': t['id'], 'season': 2027, 'retrievedAt': STAMP, 'players': []}
    out['8']['players'] = [{'id': '123', 'name': 'Real Player', 'active': True}]
    return out


def feed_row(g, **fields):
    base = {'league': 'nba', 'is_live': False, 'is_active': True, 'is_player_prop': True,
            'sportsbook': 'draftkings', 'market_type': 'player_points', 'timestamp': STAMP,
            'event_start_time': g['kickoff'], 'home_team': g['teams']['home']['name'],
            'away_team': g['teams']['away']['name'], 'player_name': 'Real Player',
            'event_id': f"sharp-{g['providerId']}"}
    base.update(fields)
    return base


def mains(g, line=19.5, over=-110, under=-110):
    return [feed_row(g, is_main_line=True, line=line, selection_type='over', selection='Over', odds_american=over),
            feed_row(g, is_main_line=True, line=line, selection_type='under', selection='Under', odds_american=under)]


def alts(g, rungs):
    return [feed_row(g, is_main_line=False, is_alternate_line=True, line=line, selection_type='over',
                     selection='Over', odds_american=odds) for line, odds in rungs]


LADDER = ((4.5, -150), (14.5, -400), (16.5, -250), (22.5, 160), (24.5, 400))


class FoldAlternates(unittest.TestCase):
    def setUp(self):
        self.g = game()
        self.rosters = rosters(self.g)
        self.anchor = {('100', '123', 'pts', 'DraftKings'): {'line': 19.5, 'over': -110}}

    def test_keeps_usable_rungs_on_the_main_ladder(self):
        kept, ignored = n.fold_alternates(alts(self.g, LADDER), [self.g], self.rosters, NOW, self.anchor)
        # 24.5 at +400 is a long shot; 4.5 at -150 is longer than 14.5 at -400, so it is another ladder
        # (a quarter line filed under the full game) and ends the walk down.
        self.assertEqual([(r['line'], r['odds']) for r in kept], [(14.5, -400), (16.5, -250), (22.5, 160)])
        self.assertEqual(ignored, {'price': 1, 'off-ladder': 1})
        first = kept[0]
        self.assertEqual((first['eventId'], first['athleteId'], first['stat'], first['book'], first['side'], first['kind']),
                         ('100', '123', 'pts', 'DraftKings', 'over', 'alternate'))
        self.assertEqual((first['mainLine'], first['mainOver'], first['retrievedAt']), (19.5, -110, STAMP))

    def test_needs_a_main_line_identity_and_one_price_per_rung(self):
        rows = alts(self.g, ((14.5, -400),))
        self.assertEqual(n.fold_alternates(rows, [self.g], self.rosters, NOW, {})[1], {'no-main-line': 1})
        unknown = [dict(r, player_name='Somebody Else') for r in rows]
        self.assertEqual(n.fold_alternates(unknown, [self.g], self.rosters, NOW, self.anchor)[0], [])
        twice = rows + alts(self.g, ((14.5, -380),))
        self.assertEqual(n.fold_alternates(twice, [self.g], self.rosters, NOW, self.anchor),
                         ([], {'conflicting': 1}))

    def test_only_full_game_alternate_overs_count(self):
        for field, value in [('is_main_line', True), ('is_alternate_line', None), ('selection_type', 'under'),
                             ('market_type', 'player_made_threes'), ('period', 'Q1'), ('is_live', True),
                             ('timestamp', '2026-12-01T12:00:00Z'), ('line', 14.0)]:
            row = dict(alts(self.g, ((14.5, -400),))[0], **{field: value})
            if field == 'is_alternate_line':
                row['is_main_line'] = True
            self.assertEqual(n.fold_alternates([row], [self.g], self.rosters, NOW, self.anchor)[0], [], field)


class Rotation(unittest.TestCase):
    def test_least_recently_read_games_first_then_tip_order(self):
        a, b, c = game('1', '2026-12-02T00:00:00Z'), game('2', '2026-12-02T01:00:00Z'), game('3', '2026-12-02T03:00:00Z')
        late = game('4', '2026-12-02T16:00:00Z')          # outside the 18-hour window
        events = {g['providerId']: f"sharp-{g['providerId']}" for g in (a, b, c, late)}
        seen = {'1': {'completeAt': '2026-12-01T13:30:00Z'}, '2': {'completeAt': None}}
        with patch.object(n, 'ALT_BATCH', 2):
            self.assertEqual([g['providerId'] for g in n.alt_batch([a, b, c, late], events, seen, NOW)], ['2', '3'])
        self.assertEqual([g['providerId'] for g in n.alt_batch([a, b, c, late], events, seen, NOW)], ['1', '2', '3'])
        self.assertEqual(n.alt_batch([a, b], {'1': 'x'}, {}, NOW), [a])

    def test_coverage_reads_event_order(self):
        batch = [game('1'), game('2'), game('3')]
        self.assertEqual(n.alt_coverage(batch, ['1', '2'], False),
                         {'1': 'complete', '2': 'partial', '3': 'not-reached'})
        self.assertEqual(n.alt_coverage(batch, ['1', '2'], True),
                         {'1': 'complete', '2': 'complete', '3': 'empty'})

    def test_sharp_event_ids_come_from_matched_main_rows_only(self):
        g = game()
        rows = mains(g) + [dict(mains(g)[0], event_id='other')]
        self.assertEqual(n.sharp_events(mains(g), [g], NOW), {'100': 'sharp-100'})
        self.assertEqual(n.sharp_events(rows, [g], NOW), {})          # two ids for one game: no guess
        self.assertEqual(n.sharp_events([dict(r, home_team='Other') for r in mains(g)], [g], NOW), {})


class Capture(unittest.TestCase):
    def run_capture(self, games, feed, coverage=None):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        boxscores.write_json(root / 'slate.json', {'retrievedAt': STAMP, 'games': games})
        (root / 'rosters').mkdir()
        for team, row in rosters(*games).items():
            boxscores.write_json(root / 'rosters' / f'{team}.json', row)
        if coverage:
            boxscores.write_json(root / n.ALT_COVERAGE, coverage)
        waits = []
        with patch.object(n, 'record_forward', return_value=0), patch.object(n, 'grade', return_value=0):
            result = n.capture(NOW, root, fetch=feed, sleep=waits.append, key='fixture')
        return root, result, waits

    def test_alternates_are_asked_for_by_event_and_stored(self):
        g = game()
        calls = []

        def feed(path, key, **params):
            calls.append(params)
            if params.get('is_main_line') == 'false':
                return {'data': alts(g, LADDER), 'pagination': {'has_more': False}}
            if params['market'] == nba_quarters.REQUEST_MARKET:
                return {'data': [], 'pagination': {'has_more': False}}
            return {'data': [dict(r, sportsbook=params['sportsbook']) for r in mains(g)], 'pagination': {'has_more': False}}

        root, result, waits = self.run_capture([g], feed)
        asked = [c for c in calls if c.get('is_main_line') == 'false']
        self.assertEqual(len(asked), 1)
        self.assertEqual({k: asked[0][k] for k in ('market', 'sportsbook', 'is_live', 'event_id', 'limit')},
                         {'market': n.PRIMARY_MARKETS, 'sportsbook': 'draftkings', 'is_live': 'false',
                          'event_id': 'sharp-100', 'limit': 200})
        self.assertEqual(result['alternateRequests'], 1)
        self.assertEqual((result['alternates'], result['alternatesCaptured']), (3, 3))
        self.assertEqual(result['alternateCoverage'], {'complete': ['100']})
        self.assertEqual(waits, [5.2] * result['requests'])
        self.assertEqual(boxscores.verify(root / 'alt-quotes'), [])
        ladder = n.alternates(root, NOW)[('100', '123', 'pts', 'DraftKings')]
        self.assertEqual([(r['line'], r['odds']) for r in ladder], [(14.5, -400), (16.5, -250), (22.5, 160)])
        saved = json.loads((root / n.ALT_COVERAGE).read_text())['events']['100']
        self.assertEqual((saved['lastStatus'], saved['completeAt'], saved['sharpEventId']), ('complete', STAMP, 'sharp-100'))

    def test_sixteen_reads_at_most_and_a_cut_game_stays_first_in_line(self):
        g1, g2 = game('100'), game('200', '2026-12-02T02:30:00Z', home=('9', 'Miami Heat', 'MIA'),
                                     away=('3', 'Utah Jazz', 'UTA'))
        calls = []

        def feed(path, key, **params):
            calls.append(params)
            more = {'has_more': True, 'next_cursor': str(len(calls))}
            if params.get('is_main_line') == 'false':
                return {'data': alts(g1, LADDER), 'pagination': more}
            return {'data': [dict(r, sportsbook=params['sportsbook']) for r in mains(g1) + mains(g2)],
                    'pagination': more}

        old = {'updatedAt': STAMP, 'events': {'999': {'kickoff': '2026-11-30T00:00:00Z', 'completeAt': STAMP}}}
        root, result, waits = self.run_capture([g1, g2], feed, old)
        self.assertEqual(result['requests'], n.READ_CEILING)
        self.assertEqual(n.READ_CEILING, 16)
        self.assertEqual(waits, [5.2] * 16)
        self.assertEqual(result['alternateRequests'], 4)
        asked = [c for c in calls if c.get('is_main_line') == 'false']
        self.assertEqual(asked[0]['event_id'], 'sharp-100,sharp-200')
        self.assertEqual([c['cursor'] for c in asked], [None, '13', '14', '15'])
        self.assertEqual(result['alternateCoverage'], {'partial': ['100'], 'not-reached': ['200']})
        saved = json.loads((root / n.ALT_COVERAGE).read_text())['events']
        self.assertEqual(sorted(saved), ['100', '200'])              # started games drop out
        self.assertIsNone(saved['100']['completeAt'])

    def test_unused_main_reads_do_not_become_extra_alternate_reads(self):
        g = game()

        def feed(path, key, **params):
            if params.get('is_main_line') == 'false':
                return {'data': alts(g, LADDER), 'pagination': {'has_more': True, 'next_cursor': f"c{len(params)}{params.get('cursor')}"}}
            return {'data': [dict(r, sportsbook=params['sportsbook']) for r in mains(g)], 'pagination': {'has_more': False}}

        root, result, waits = self.run_capture([g], feed)
        self.assertEqual(result['alternateRequests'], n.ALT_READS)
        self.assertLess(result['requests'], n.READ_CEILING)
        self.assertEqual(result['alternateCoverage'], {'partial': ['100']})

    def test_no_event_ids_means_no_extra_reads(self):
        g = game()

        def feed(path, key, **params):
            return {'data': [dict(r, sportsbook=params['sportsbook'], event_id=None) for r in mains(g)],
                    'pagination': {'has_more': True, 'next_cursor': 'x'}}

        root, result, waits = self.run_capture([g], feed)
        self.assertEqual((result['requests'], result['alternateRequests']), (10, 0))   # mains and quarters only
        self.assertFalse((root / n.ALT_COVERAGE).exists())


class PickCheck(unittest.TestCase):
    def test_lists_the_alternate_overs(self):
        report = {'player': 'Real Player', 'team': 'DET', 'tip': '2026-12-02T00:00:00Z', 'minutes': [30, 31, 29],
                  'medianMinutes': 30, 'starts': 3, 'absent': [], 'lines': [],
                  'alternates': [{'stat': 'pts', 'readAt': '2026-12-01T13:31:00Z', 'rungs': [(14.5, -400), (16.5, -250)]}]}
        out = pick_check.text(report)
        self.assertIn('DraftKings alternate overs (use the line in a ticket leg):', out)
        self.assertIn('pts: o14.5 -400 · o16.5 -250 (read 8:31 AM ET)', out)
        self.assertIn('none stored for this game yet', pick_check.text(dict(report, alternates=[])))


if __name__ == '__main__':
    unittest.main()
