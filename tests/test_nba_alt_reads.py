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
import nba_alt_shop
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
        ids = json.loads((root / n.ALT_COVERAGE).read_text())['sharpEvents']
        self.assertEqual(ids, {'100': {'kickoff': g['kickoff'], 'sharpEventId': 'sharp-100'}})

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


class ReadAlternates(unittest.TestCase):
    def test_a_read_cut_short_drops_its_last_ladder_group(self):
        g = game()
        page = alts(g, LADDER[:2]) + [dict(r, market_type='player_rebounds') for r in alts(g, LADDER[2:])]
        feed = lambda path, key, **params: {'data': page, 'pagination': {'has_more': True, 'next_cursor': 'n'}}
        rows, order, finished, requests, error = n.read_alternates(
            feed, 'k', 'fanduel', {'sharp-100': '100'}, 1, float('inf'), lambda s: None)
        self.assertEqual((order, finished, requests, error), (['100'], False, 1, None))
        self.assertEqual({r['market_type'] for r in rows}, {'player_points'})    # rebounds may be cut mid-ladder
        done = lambda path, key, **params: {'data': page, 'pagination': {'has_more': False}}
        self.assertEqual(len(n.read_alternates(done, 'k', 'fanduel', {'sharp-100': '100'}, 1,
                                               float('inf'), lambda s: None)[0]), len(page))


class Shop(unittest.TestCase):
    """Owner, Dec 1: shop the line. FanDuel alternates on demand for the games a ticket needs."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.g = game()
        self.later = game('300', '2026-12-02T03:00:00Z', home=('9', 'Miami Heat', 'MIA'), away=('3', 'Utah Jazz', 'UTA'))
        boxscores.write_json(self.root / 'slate.json', {'retrievedAt': STAMP, 'games': [self.g, self.later]})
        (self.root / 'rosters').mkdir()
        for team, row in rosters(self.g, self.later).items():
            boxscores.write_json(self.root / 'rosters' / f'{team}.json', row)
        boxscores.write_json(self.root / n.ALT_COVERAGE, {'updatedAt': STAMP, 'events': {},
                             'sharpEvents': {'100': {'kickoff': self.g['kickoff'], 'sharpEventId': 'sharp-100'}}})
        main = {'kind': 'main', 'eventId': '100', 'athleteId': '123', 'stat': 'pts', 'book': 'FanDuel', 'line': 19.5,
                'over': -110, 'under': -110, 'season': 2027, 'sourceAt': STAMP, 'retrievedAt': STAMP}
        (self.root / 'player-quotes').mkdir()
        (self.root / 'player-quotes' / 'nba-2027-2026-12-01.jsonl').write_text(json.dumps(main) + '\n')
        self.calls = []

    def feed(self, path, key, **params):
        self.calls.append(params)
        rows = [dict(r, sportsbook='fanduel') for r in alts(self.g, LADDER)]
        return {'data': rows, 'pagination': {'has_more': False}}

    def test_reads_fanduel_by_event_and_stores_the_usable_rungs(self):
        waits = []
        result = n.shop(['NBA-100', '300', '999'], 'fanduel', ('pts', 'reb'), NOW, self.root, self.feed, waits.append, 'k')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual({k: self.calls[0][k] for k in ('market', 'sportsbook', 'is_main_line', 'event_id')},
                         {'market': 'player_points,player_rebounds', 'sportsbook': 'fanduel', 'is_main_line': 'false',
                          'event_id': 'sharp-100'})
        self.assertEqual(waits, [5.2])
        self.assertEqual((result['book'], result['alternates'], result['alternatesCaptured']), ('FanDuel', 3, 3))
        self.assertEqual(result['coverage'], {'complete': ['100'], 'held': ['300', '999']})
        self.assertIn('no SharpAPI id', result['held']['300'])
        self.assertIn('not an upcoming', result['held']['999'])
        ladder = n.alternates(self.root, NOW)[('100', '123', 'pts', 'FanDuel')]
        self.assertEqual([(r['line'], r['odds']) for r in ladder], [(14.5, -400), (16.5, -250), (22.5, 160)])
        self.assertEqual(boxscores.verify(self.root / 'alt-quotes'), [])

    def test_four_reads_at_most_and_a_missing_main_line_is_named(self):
        endless = lambda path, key, **params: (self.calls.append(params) or
                                               {'data': alts(self.g, LADDER), 'pagination': {'has_more': True,
                                                'next_cursor': str(len(self.calls))}})
        result = n.shop(['100'], 'draftkings', n.ALT_STATS, NOW, self.root, endless, lambda s: None, 'k')
        self.assertEqual(result['requests'], n.ALT_READS)
        self.assertEqual(result['coverage'], {'partial': ['100']})
        result = n.shop(['100'], 'draftkings', n.ALT_STATS, NOW, self.root,
                        lambda path, key, **params: {'data': alts(self.g, LADDER), 'pagination': {}}, lambda s: None, 'k')
        self.assertEqual(result['alternates'], 0)
        self.assertIn('no DraftKings main line', result['note'])

    def test_needs_a_key_a_known_book_and_supported_stats(self):
        self.assertEqual(n.shop(['100'], 'fanduel', n.ALT_STATS, NOW, self.root, self.feed, key='')['requests'], 0)
        with self.assertRaises(ValueError):
            n.shop(['100'], 'caesars', n.ALT_STATS, NOW, self.root, self.feed, key='k')
        with self.assertRaises(ValueError):
            n.shop(['100'], 'fanduel', ('fg3m',), NOW, self.root, self.feed, key='k')
        self.assertEqual(self.calls, [])

    def test_players_resolve_to_their_game(self):
        rows = [{'name': 'Kris Murray', 'athleteId': '7', 'eventId': 'NBA-100'},
                {'name': 'Two Games', 'athleteId': '8', 'eventId': 'NBA-100'},
                {'name': 'Two Games', 'athleteId': '8', 'eventId': 'NBA-200'}]
        self.assertEqual(nba_alt_shop.events_for(['kris murray', '7', 'Two Games', 'Nobody'], rows),
                         {'kris murray': '100', '7': '100', 'Two Games': None, 'Nobody': None})

    def test_the_command_reads_under_the_run_lock_and_commits_only_alternates(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'nba_alt_shop.py').read_text(encoding='utf-8')
        self.assertIn("with run.Lock(run.CONF / 'run.lock', wait=run.RUN_LOCK_WAIT):", source)
        self.assertIn("paths=('data/nba-capture/alt-quotes/',)", source)

    def test_a_capture_by_hand_holds_the_run_lock_and_saves_what_it_wrote(self):
        import nba_capture
        import run
        order = []

        class Lock:
            def __init__(self, path, wait=0): order.append(('lock', Path(path).name, wait))
            def __enter__(self): return self
            def __exit__(self, *exc): order.append('unlock')

        with patch.object(run, 'Lock', Lock), patch.object(run, 'sync', lambda: order.append('sync')), \
                patch.object(nba_capture, 'step', lambda: order.append('capture') or {'quotes': 5}), \
                patch.object(run, 'commit_log', lambda now, paths: order.append(paths) or {'committed': True}), \
                patch('builtins.print') as shown:
            nba_capture.main()
        self.assertEqual(order, [('lock', 'run.lock', run.RUN_LOCK_WAIT), 'sync', 'capture', ('data/nba-capture/',), 'unlock'])
        self.assertIn('"committed": true', shown.call_args[0][0])


class PickCheck(unittest.TestCase):
    def test_lists_the_alternate_overs(self):
        report = {'player': 'Real Player', 'team': 'DET', 'tip': '2026-12-02T00:00:00Z', 'minutes': [30, 31, 29],
                  'medianMinutes': 30, 'starts': 3, 'absent': [], 'lines': [],
                  'alternates': [{'stat': 'pts', 'readAt': '2026-12-01T13:31:00Z', 'rungs': [(14.5, -400), (16.5, -250)]}]}
        out = pick_check.text(report)
        self.assertIn('DraftKings alternate overs (use the line in a ticket leg):', out)
        self.assertIn('pts: o14.5 -400 · o16.5 -250 (read 8:31 AM ET)', out)
        self.assertIn('none stored for this game yet', pick_check.text(dict(report, alternates=[])))

    def test_warns_before_an_over_on_a_hot_scorer(self):
        line = {'stat': 'pts', 'book': 'DraftKings', 'line': 17.5, 'over': -109, 'under': -117, 'openedAt': 17.5,
                'last10': [32, 20, 10, 21, 19, 28, 20, 26, 17, 27], 'cleared': 'over 8 of 10', 'hold': None}
        report = {'player': 'Hot Guard', 'team': 'SA', 'tip': '2026-12-05T02:30:00Z', 'minutes': [36], 'medianMinutes': 36,
                  'starts': 1, 'absent': [], 'lines': [line], 'event': '1'}
        self.assertIn('HOT SCORER: his last five average 23.6 against 17.5', pick_check.text(report))
        for change in ({'line': 22.5}, {'stat': 'ast'}, {'last10': [30, 30]}):
            self.assertNotIn('HOT SCORER', pick_check.text({**report, 'lines': [{**line, **change}]}))

    def test_lists_both_books_and_how_to_read_fanduel(self):
        report = {'player': 'Kris Murray', 'team': 'POR', 'tip': '2026-12-02T03:00:00Z', 'minutes': [30, 31, 29],
                  'medianMinutes': 30, 'starts': 3, 'absent': [], 'lines': [], 'event': '401910080',
                  'alternates': [{'stat': 'reb', 'book': 'DraftKings', 'readAt': '2026-12-01T13:31:00Z',
                                  'rungs': [(5.5, -192)]}]}
        out = pick_check.text(report)
        self.assertIn('reb: o5.5 -192', out)
        self.assertIn('nba_alt_shop.py --events 401910080', out)
        report['alternates'].append({'stat': 'reb', 'book': 'FanDuel', 'readAt': '2026-12-01T20:01:00Z',
                                     'rungs': [(5.5, -182)]})
        out = pick_check.text(report)
        self.assertIn('FanDuel alternate overs (use the line in a ticket leg):', out)
        self.assertIn('reb: o5.5 -182 (read 3:01 PM ET)', out)
        self.assertIn('"book": "best"', out)

    def test_a_held_projection_never_hides_the_real_games(self):
        # Dec 2: Philadelphia's injury report was not filed, and the check printed "last 10 None" for a ticket leg.
        def box(number, points, season=2027, dnp=False):
            return {'eventId': f'NBA-{season}-{number}', 'kickoff': f'{season - 1}-11-{number:02d}T00:00Z',
                    'retrievedAt': f'{season - 1}-11-{number:02d}T04:00:00Z', 'season': season, 'seasonType': 2, 'league': 'NBA',
                    'players': [{'id': '9', 'dnp': dnp, 'team': '20', 'stats': {} if dnp else {'pts': points, 'min': 35}}]}
        boxes = [box(n, p) for n, p in enumerate([30, 24, 27, 27, 24, 17, 22, 30, 14, 17, 29], 1)]
        boxes += [box(12, 0, dnp=True), box(5, 50, season=2026)]
        now = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
        log = pick_check.game_log('9', now, boxes)
        self.assertEqual(log['pts'], [30, 24, 27, 27, 24, 17, 22, 30, 14, 17, 29])     # no DNP, no last season
        self.assertEqual(pick_check.cleared(log['pts'], 24.5), 'over 4 of 10, 5 of 11 season')
        report = {'player': 'Tyrese Maxey', 'team': 'PHI', 'tip': '2026-12-03T00:00:00Z', 'minutes': [29, 26, 38],
                  'medianMinutes': 29, 'starts': 3, 'absent': [], 'games': log,
                  'lines': [{'stat': 'pts', 'book': 'DraftKings', 'line': 27.5, 'over': -113, 'under': -113,
                             'openedAt': 27.5, 'last10': log['pts'][-10:], 'cleared': pick_check.cleared(log['pts'], 27.5),
                             'hold': 'Official team report not submitted or not found'}],
                  'alternates': [{'stat': 'pts', 'book': 'DraftKings', 'readAt': '2026-12-02T11:48:00Z',
                                  'rungs': [(24.5, -210)]}]}
        out = pick_check.text(report)
        self.assertIn('last 10 [24, 27, 27, 24, 17, 22, 30, 14, 17, 29] · over 2 of 10, 3 of 11 season · team not filed yet; not a hold unless the case depends on an unresolved teammate', out)
        self.assertIn('o24.5 -210 (needs 68%: over 4 of 10, 5 of 11 season, line is 105% of his average)', out)

    def test_the_cushion_is_the_line_against_his_own_average(self):
        # Dec 3: a 12+ points leg had cleared in 17 of 20 games, but 12 was 72% of the average behind it.
        self.assertEqual(pick_check.cushion([20, 12, 14, 20], 11.5), 'line is 73% of his average')
        self.assertEqual(pick_check.cushion([10, 10], 4.5), 'line is 50% of his average')
        self.assertEqual(pick_check.cushion([], 4.5), 'no average yet')
        self.assertEqual(pick_check.cushion([0, 0], .5), 'no average yet')


if __name__ == '__main__':
    unittest.main()
