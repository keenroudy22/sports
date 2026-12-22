"""Private college basketball (CBB) player-prop trial: capped capture, grading, research helper. No network."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import trial_cbb_check
import trial_odds
import trial_picks

NOW = datetime.now(timezone.utc).replace(microsecond=0)
CBB = trial_odds.LEAGUES['cbb']


def z(moment):
    return trial_odds.stamp(moment)


def cbb_games(count, first=NOW + timedelta(hours=1)):
    return [{'id': f'ncaab_game_{i:02d}', 'home_team': f'Home {i}', 'away_team': f'Away {i}',
             'start_time': z(first + timedelta(minutes=20 * i))} for i in range(count)]


class CbbFeed:
    """SharpAPI /events and /odds for NHL (optional) and ncaab; counts every request."""

    def __init__(self, cbb=(), nhl=(), empty=()):
        self.cbb, self.nhl, self.empty = list(cbb), list(nhl), set(empty)
        self.calls = []

    def __call__(self, path, key, **params):
        self.calls.append((path, dict(params)))
        league = params['league']
        if path == '/events':
            return {'data': self.cbb if league == 'ncaab' else self.nhl if league == 'nhl' else []}
        gid = params.get('event_id')
        if league == 'nhl':
            rows = [] if gid else [{'event_id': g['id'], 'sportsbook': 'fanduel', 'market_type': 'moneyline',
                                    'selection_type': 'home', 'odds_american': -120, 'is_live': False,
                                    'is_main_line': True} for g in self.nhl]
            return {'data': rows, 'pagination': {'has_more': False}}
        assert gid, 'college basketball reads no league-wide game lines'
        if gid in self.empty:
            return {'data': [], 'pagination': {'has_more': False}}
        rows = []
        for book in ('draftkings', 'fanduel', 'caesars'):
            for side, odds in (('over', -115), ('under', -105)):
                rows.append({'event_id': gid, 'sportsbook': book, 'market_type': 'player_points', 'selection_type': side,
                             'odds_american': odds, 'line': 14.5, 'player_name': 'Sam Guard', 'is_live': False,
                             'is_main_line': True, 'selection': side})
        rows.append({'event_id': gid, 'sportsbook': 'draftkings', 'market_type': 'player_points_+_rebounds_+_assists',
                     'selection_type': 'over', 'odds_american': -110, 'line': 24.5, 'player_name': 'Sam Guard',
                     'is_live': False, 'is_main_line': True})
        rows.append({'event_id': gid, 'sportsbook': 'draftkings', 'market_type': 'player_points', 'selection_type': 'over',
                     'odds_american': 250, 'line': 19.5, 'player_name': 'Sam Guard', 'is_live': False,
                     'is_main_line': False})
        return {'data': rows, 'pagination': {'has_more': False}}


class CbbCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.logs = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_capture(self, feed, now=NOW, requests=40, leagues=None):
        leagues = leagues or {'cbb': CBB}
        return trial_odds.capture(now, 'secret-key', feed, sleep=lambda s: None, root=self.root, log=self.logs.append,
                                  requests=requests, leagues=leagues, clock=lambda: now)

    def prop_games(self, feed):
        return [p['event_id'] for path, p in feed.calls if path == '/odds']

    def test_league_code_markets_and_cap(self):
        self.assertEqual(CBB['code'], 'ncaab')
        self.assertEqual(CBB['lines'], ())
        for market in ('player_points', 'player_rebounds', 'player_assists', 'player_made_threes',
                       'player_points_+_rebounds_+_assists'):
            self.assertIn(market, CBB['props'])
            self.assertIn(market, trial_picks.MARKETS['cbb'])
        self.assertLessEqual(1 + CBB['propGames'] * trial_odds.PROP_PAGES, trial_odds.RUN_REQUESTS)
        self.assertEqual(trial_odds.RUN_REQUESTS, 40, 'the per-run request budget is unchanged')

    def test_capture_reads_props_for_at_most_the_cap_soonest_first_and_rotates(self):
        games = cbb_games(12) + [{'id': 'ncaab_far', 'home_team': 'A', 'away_team': 'B',
                                  'start_time': z(NOW + timedelta(hours=30))}]
        feed = CbbFeed(games)
        self.run_capture(feed)
        first = self.prop_games(feed)
        self.assertEqual(first, [f'ncaab_game_{i:02d}' for i in range(8)], 'soonest eight, one page each')
        self.assertEqual(len(feed.calls), 1 + 8)
        self.assertFalse(any('market' in p and 'event_id' not in p for path, p in feed.calls if path == '/odds'))
        rows = trial_odds.read_rows(self.root / 'cbb')
        self.assertEqual({r['book'] for r in rows}, {'draftkings', 'fanduel'})
        self.assertFalse(any(r['line'] == 19.5 for r in rows), 'alternates are not stored')
        self.assertIn(('player_points_+_rebounds_+_assists', 'over'), {(r['market'], r['side']) for r in rows})
        self.assertFalse(any(r['gameId'] == 'ncaab_far' for r in rows), 'outside the 18-hour window')
        self.assertNotIn('secret-key', json.dumps(rows))
        # The next run reaches the four games not read yet before rereading the oldest.
        feed2 = CbbFeed(games)
        self.run_capture(feed2, now=NOW + timedelta(minutes=30))
        second = self.prop_games(feed2)
        self.assertEqual(second[:4], [f'ncaab_game_{i:02d}' for i in range(8, 12)])
        self.assertEqual(len(second), 8)
        status = trial_odds.load_status(self.root / 'cbb')
        self.assertEqual(set(status['propReads']), {g['id'] for g in games[:12]})
        key = trial_odds.quote_key({'gameId': 'ncaab_game_00', 'book': 'fanduel', 'market': 'player_points',
                                    'side': 'over', 'player': 'Sam Guard'})
        self.assertEqual(status['quotes'][key]['line'], 14.5)

    def test_games_without_props_rotate_to_the_back(self):
        games = cbb_games(3)
        feed = CbbFeed(games, empty={'ncaab_game_00'})
        self.run_capture(feed, leagues={'cbb': dict(CBB, propGames=1)})
        self.assertEqual(self.prop_games(feed), ['ncaab_game_00'])
        self.assertTrue(any('no player props listed yet' in m for m in self.logs))
        feed = CbbFeed(games)
        self.run_capture(feed, now=NOW + timedelta(minutes=5), leagues={'cbb': dict(CBB, propGames=1)})
        self.assertEqual(self.prop_games(feed), ['ncaab_game_01'])

    def test_college_basketball_never_takes_requests_from_the_nhl(self):
        nhl = [{'id': f'nhl_{i}', 'home_team': 'H', 'away_team': 'A', 'start_time': z(NOW + timedelta(hours=2 + i))}
               for i in range(5)]
        leagues = {'nhl': trial_odds.LEAGUES['nhl'], 'cbb': CBB}
        feed = CbbFeed(cbb_games(12), nhl=nhl)
        self.run_capture(feed, requests=7, leagues=leagues)
        # NHL: event list, one line page, five games of props = 7; college basketball gets nothing this run.
        self.assertEqual(len(feed.calls), 7)
        self.assertFalse(any(p['league'] == 'ncaab' for _, p in feed.calls))
        feed = CbbFeed(cbb_games(12), nhl=nhl)
        self.run_capture(feed, requests=40, leagues=leagues)
        leagues_in_order = [p['league'] for _, p in feed.calls]
        self.assertEqual(leagues_in_order[:7], ['nhl'] * 7, 'NHL first, all of it')
        self.assertEqual(leagues_in_order.count('ncaab'), 1 + 8)
        self.assertLessEqual(len(feed.calls), trial_odds.RUN_REQUESTS)

    def test_a_captured_cbb_prop_can_be_picked(self):
        feed = CbbFeed(cbb_games(1))
        self.run_capture(feed)
        pick = trial_picks.add(self.root, NOW + timedelta(minutes=1), 'cbb', 'ncaab_game_00', 'player_points', 'under',
                               -105, 'fanduel', 'Scored 14 or fewer in 7 of his last 10', ['Opponent allows 61 a game'],
                               line=14.5, player='Sam Guard')
        self.assertEqual((pick['league'], pick['line'], pick['odds']), ('cbb', 14.5, -105))
        with self.assertRaises(trial_picks.Refused):
            trial_picks.add(self.root, NOW + timedelta(minutes=1), 'cbb', 'ncaab_game_00', 'player_points', 'over',
                            -105, 'fanduel', 'r', ['f'], line=14.5, player='Sam Guard')     # not the stored price


def summary(eid, start, home, away, players, final=True):
    """An ESPN mens-college-basketball summary in the shape scripts/sport_box.py reads."""
    keys = ['minutes', 'points', 'fieldGoalsMade-fieldGoalsAttempted',
            'threePointFieldGoalsMade-threePointFieldGoalsAttempted', 'rebounds', 'assists']
    teams = {}
    for team, name, (mins, pts, threes, reb, ast), dnp in players:
        stats = [] if dnp else [str(mins), str(pts), '5-10', f'{threes}-6', str(reb), str(ast)]
        teams.setdefault(team, []).append({'athlete': {'id': str(abs(hash(name)) % 10 ** 7 + 1), 'displayName': name},
                                           'starter': not dnp, 'didNotPlay': dnp, 'stats': stats})
    status = {'completed': final, 'state': 'post' if final else 'in', 'name': 'STATUS_FINAL' if final else 'STATUS_IN_PROGRESS'}
    return {'header': {'id': eid, 'league': {'id': '41', 'slug': 'mens-college-basketball'},
                       'season': {'year': 2027, 'type': 2},
                       'competitions': [{'date': z(start), 'status': {'type': status}, 'competitors': [
                           {'homeAway': 'home', 'score': '70', 'team': {'id': home, 'abbreviation': 'H'}},
                           {'homeAway': 'away', 'score': '60', 'team': {'id': away, 'abbreviation': 'A'}}]}]},
            'boxscore': {'players': [{'team': {'id': t}, 'statistics': [{'keys': keys, 'athletes': rows}]}
                                     for t, rows in teams.items()]}}


def scoreboard_event(eid, start, home, away):
    return {'id': eid, 'date': z(start), 'status': {'type': {'name': 'STATUS_FINAL', 'completed': True}},
            'competitions': [{'competitors': [
                {'homeAway': 'home', 'team': {'displayName': home}, 'score': '70'},
                {'homeAway': 'away', 'team': {'displayName': away}, 'score': '60'}]}]}


class CbbGradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.start = NOW - timedelta(hours=50)
        self.game = 'ncaab_kent_state_akron'
        folder = self.root / 'cbb'
        folder.mkdir()
        rows = [self.quote('player_points', 'over', 14.5, -115, 10), self.quote('player_points', 'over', 14.5, -130, 1)]
        (folder / '2026-12-01.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        picks = [
            ('c-pts', 'player_points', 'over', 14.5, -115, 'Sam Guard'),
            ('c-pra', 'player_points_+_rebounds_+_assists', 'under', 24.5, -110, 'Sam Guard'),
            ('c-3s', 'player_made_threes', 'over', 1.5, 120, 'Sam Guard'),
            ('c-dnp', 'player_rebounds', 'over', 5.5, -110, 'Hurt Forward'),
            ('c-gone', 'player_assists', 'over', 3.5, -110, 'Nobody Here'),
        ]
        for pid, market, side, line, odds, player in picks:
            trial_picks.append_jsonl(self.root / 'picks.jsonl', {
                'id': pid, 'addedAt': z(self.start - timedelta(hours=8)), 'league': 'cbb', 'gameId': self.game,
                'start': z(self.start), 'home': 'Kent State Golden Flashes', 'away': 'Akron Zips', 'market': market,
                'side': side, 'player': player, 'line': line, 'odds': odds, 'book': 'draftkings', 'stake': 1,
                'reason': 'r', 'facts': ['f']})
        self.urls = []

    def tearDown(self):
        self.tmp.cleanup()

    def quote(self, market, side, line, odds, hours_before):
        return {'retrievedAt': z(self.start - timedelta(hours=hours_before)), 'league': 'cbb', 'gameId': self.game,
                'start': z(self.start), 'home': 'Kent State Golden Flashes', 'away': 'Akron Zips', 'book': 'draftkings',
                'market': market, 'side': side, 'player': 'Sam Guard', 'line': line, 'odds': odds}

    def get(self, final=True):
        events = [scoreboard_event('900', self.start, 'Kent State Golden Flashes', 'Akron Zips'),
                  scoreboard_event('901', self.start, 'Kennesaw State Owls', 'Akron Zips')]
        box = summary('900', self.start, '309', '2006', [
            ('309', 'Sam Guard', (31, 18, 2, 4, 3), False),
            ('309', 'Hurt Forward', (0, 0, 0, 0, 0), True),
            ('2006', 'Other Guy', (20, 6, 0, 2, 1), False)], final=final)

        def get(url):
            self.urls.append(url)
            if 'scoreboard' in url:
                return {'events': events}
            self.assertIn('event=900', url)
            return box
        return get

    def test_props_wait_48_hours_then_grade_with_dnp_void_and_close(self):
        self.assertEqual(trial_picks.grade(self.root, self.start + timedelta(hours=10), get=self.get(), log=lambda m: None), [])
        graded = {g['pickId']: g for g in trial_picks.grade(self.root, NOW, get=self.get(), log=lambda m: None)}
        self.assertTrue(all('mens-college-basketball/scoreboard' in u and 'groups=50' in u
                            for u in self.urls if 'scoreboard' in u), 'every Division I game, not only featured')
        self.assertEqual((graded['c-pts']['result'], graded['c-pts']['statValue']), ('win', 18.0))
        self.assertEqual(graded['c-pts']['espnEventId'], '900', 'Kent State is not Kennesaw State')
        self.assertEqual((graded['c-pra']['result'], graded['c-pra']['statValue']), ('loss', 25.0))
        self.assertEqual(graded['c-3s']['result'], 'win')
        self.assertAlmostEqual(graded['c-3s']['units'], 1.2)
        self.assertEqual((graded['c-dnp']['result'], graded['c-dnp']['units'], graded['c-dnp']['note']),
                         ('void', 0.0, 'did not play'))
        self.assertEqual((graded['c-gone']['result'], graded['c-gone']['note']), ('void', 'not listed in the box score'))
        # The close is the last capture before the tip: -130, so our -115 beat it.
        self.assertEqual((graded['c-pts']['closeOdds'], graded['c-pts']['clv']), (-130, 'beat'))
        rows = trial_picks.report(self.root)['rows'][('cbb', 'all')]
        self.assertEqual((rows['win'], rows['loss'], rows['void'], rows['n']), (2, 1, 2, 3))
        self.assertIn('CBB all: 2-1-0', trial_picks.format_report(trial_picks.report(self.root)))

    def test_a_box_espn_has_not_finalized_stays_pending(self):
        self.assertEqual(trial_picks.grade(self.root, NOW, get=self.get(final=False), log=lambda m: None), [])

    def test_team_names_match_the_right_school(self):
        names = {'309': 'Kent State', '338': 'Kennesaw State', '127': 'Michigan State', '130': 'Michigan'}
        self.assertEqual(trial_cbb_check.team_for('Kent State Golden Flashes', names), '309')
        self.assertEqual(trial_cbb_check.team_for('Kennesaw State Owls', names), '338')
        self.assertEqual(trial_cbb_check.team_for('Michigan State Spartans', names), '127')
        self.assertEqual(trial_cbb_check.team_for('Michigan Wolverines', names), '130')
        self.assertEqual(trial_picks.team_score('Kent State Golden Flashes', 'Kennesaw State Owls'), 0)


def box(eid, kickoff, home, away, rows):
    players = [{'id': pid, 'name': name, 'team': team, 'dnp': dnp,
                'stats': {} if dnp else dict(zip(('min', 'pts', 'reb', 'ast', 'fg3m'), stats))}
               for pid, name, team, stats, dnp in rows]
    return {'eventId': f'CBB-{eid}', 'kickoff': z(kickoff), 'league': 'CBB', 'season': 2027,
            'teams': {home: {'home': True}, away: {'home': False}}, 'players': players}


def final(eid, kickoff, home, away, hs, as_):
    return {'eventId': eid, 'id': f'CBB-{eid}', 'kickoff': z(kickoff), 'league': 'CBB', 'season': 2027, 'state': 'post',
            'home': {'id': home, 'school': {'1': 'Kent State', '2': 'Akron', '3': 'Ohio'}[home]},
            'away': {'id': away, 'school': {'1': 'Kent State', '2': 'Akron', '3': 'Ohio'}[away]},
            'homeScore': hs, 'awayScore': as_}


class CbbCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.trials, self.boxes, self.finals = base / 'trials', base / 'box', base / 'hoops'
        for folder in (self.trials / 'cbb', self.boxes, self.finals):
            folder.mkdir(parents=True)
        boxes, finals = [], []
        # Kent State (1) plays Ohio (3) six times and Akron (2) once; Sam Guard scores 10..20, sits once.
        for i in range(7):
            when = NOW - timedelta(days=20 - i * 2)
            opp = '2' if i == 0 else '3'
            dnp = i == 3
            boxes.append(box(100 + i, when, '1', opp, [
                ('11', 'Sam Guard', '1', (30, 10 + 2 * i, 4, 3, 1), dnp),
                ('99', 'Ohio Big', opp, (25, 8, 12, 1, 0), False)]))
            finals.append(final(100 + i, when, '1', opp, 70, 60 + i))
        # Akron gives up a lot: six more Akron games against Ohio.
        for i in range(6):
            when = NOW - timedelta(days=30 - i)
            finals.append(final(200 + i, when, '3', '2', 90, 50))
            boxes.append(box(200 + i, when, '3', '2', [('99', 'Ohio Big', '3', (25, 8, 15, 1, 0), False)]))
        # A game after now never counts.
        boxes.append(box(300, NOW + timedelta(days=1), '1', '3', [('11', 'Sam Guard', '1', (40, 50, 9, 9, 9), False)]))
        (self.boxes / 'cbb-2027.jsonl').write_text(''.join(json.dumps(b) + '\n' for b in boxes))
        (self.finals / 'cbb-2027.jsonl').write_text(''.join(json.dumps(f) + '\n' for f in finals))
        quote = {'retrievedAt': z(NOW - timedelta(hours=1)), 'league': 'cbb', 'gameId': 'ncaab_g', 'start': z(NOW + timedelta(hours=3)),
                 'home': 'Kent State Golden Flashes', 'away': 'Akron Zips', 'book': 'fanduel', 'market': 'player_points',
                 'side': 'over', 'player': 'Sam Guard', 'line': 15.5, 'odds': -110}
        (self.trials / 'cbb' / '2026-12-01.jsonl').write_text(json.dumps(quote) + '\n' + json.dumps(dict(quote, side='under', odds=-120)) + '\n')
        self.out = []
        self.requests = []

    def tearDown(self):
        self.tmp.cleanup()

    def gamelog(self):
        """ESPN's athlete game log: one more game the stored boxes do not have (vs Akron, 30 points)."""
        when = NOW - timedelta(days=1)
        return {'names': ['minutes', 'threePointFieldGoalsMade-threePointFieldGoalsAttempted', 'totalRebounds', 'assists', 'points'],
                'events': {'555': {'id': '555', 'gameDate': z(when), 'opponent': {'id': '2', 'displayName': 'Akron'}}},
                'seasonTypes': [{'displayName': '2026-27 Season', 'categories': [
                    {'type': 'event', 'splitType': '2', 'events': [{'eventId': '555', 'stats': ['33', '4-7', '5', '2', '30']}]}]}]}

    def run_check(self, **kw):
        def get(url):
            self.requests.append(url)
            self.assertTrue(url.startswith('https://site.web.api.espn.com/') and url.endswith('/athletes/11/gamelog'))
            return self.gamelog()
        args = dict(game='ncaab_g', offline=False, get=get, box_dir=self.boxes, finals_dir=self.finals, log=self.out.append)
        args.update(kw)
        return trial_cbb_check.check(self.trials, NOW, 'Sam Guard', **args)

    def test_offline_uses_stored_boxes_only(self):
        report = self.run_check(offline=True)
        self.assertEqual(self.requests, [])
        self.assertEqual(report['athleteId'], '11')
        points = [g['pts'] for g in report['games']]
        self.assertEqual(points, [22, 20, 18, 14, 12, 10], 'newest first, the sat-out game and future game left out')
        line = report['lines'][('player_points', 15.5)]['last']
        self.assertEqual((line['n'], line['over'], line['under'], line['median']), (6, 3, 3, 16.0))
        self.assertTrue(any('played 6 of his team\'s last 7 games (dnp 1)' in m for m in self.out))
        self.assertTrue(any('fanduel over -110/under -120' in m for m in self.out))
        opp = report['opponent']
        self.assertEqual(opp['id'], '2')
        self.assertEqual((opp['pts'], opp['ptsRank'], opp['ptsOf']), (87.1, 1, 3))
        self.assertEqual(opp['reb'], 13.4)
        self.assertTrue(any('opponent Akron allows 87.1 points a game (1st most of 3' in m for m in self.out))

    def test_one_game_log_request_fills_games_the_boxes_miss(self):
        report = self.run_check(count=3)
        self.assertEqual(len(self.requests), 1)
        self.assertEqual([g['pts'] for g in report['games']], [30.0, 22, 20])
        self.assertEqual(report['lines'][('player_points', 15.5)]['season']['n'], 7)
        self.assertTrue(any('vs them' in m and '30 pts' in m for m in self.out))

    def test_a_failed_request_falls_back_and_a_given_line_is_checked(self):
        def broken(url):
            raise OSError('down')
        report = self.run_check(get=broken, game=None, market='player_rebounds', line=3.5, opponent='Ohio Bobcats')
        self.assertEqual(report['lines'][('player_rebounds', 3.5)]['last']['over'], 6)
        self.assertEqual(report['opponent']['id'], '3')
        self.assertTrue(any('stored boxes only' in m for m in self.out))

    def test_check_through_trial_picks_prints_to_stdout_only(self):
        args = Namespace(player='Nobody Real', game=None, market='player_steals', line=None, opponent=None, games=10,
                         offline=True)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(trial_cbb_check.main(self.trials, NOW, args), 1)
        self.assertIn('not a cbb trial market', out.getvalue())


if __name__ == '__main__':
    unittest.main()


class ReviewFixes(unittest.TestCase):
    def test_a_different_school_with_a_longer_name_is_not_a_match(self):
        import trial_picks
        self.assertEqual(trial_picks.team_score('Michigan State', 'Michigan'), 0)
        self.assertEqual(trial_picks.team_score('Kent State', 'Kennesaw State'), 0)
        self.assertGreater(trial_picks.team_score('Michigan Wolverines', 'Michigan'), 0)
        self.assertEqual(trial_picks.team_score('Michigan State Spartans', 'Michigan Wolverines'), 0)
        self.assertEqual(trial_picks.team_score('St. Louis Blues', 'Saint Louis Blues'), 2)
        self.assertEqual(trial_picks.team_score('Michigan St', 'Michigan'), 0)
        self.assertEqual(trial_picks.team_score('Michigan St', 'Michigan State'), 2)

    def test_two_players_with_one_name_stay_pending(self):
        import trial_picks
        pick = {'player': 'Jordan Smith', 'line': 10.5, 'side': 'over'}
        self.assertEqual(trial_picks.prop_result(pick, ['points'], {'Jordan Smith': {'_ambiguous': True}}), (None, None))

    def test_names_that_normalize_alike_stay_pending(self):
        import trial_picks
        pick = {'player': 'Jordan Smith Jr.', 'line': 10.5, 'side': 'over'}
        players = {'Jordan Smith Jr.': {'points': 20.0}, 'Jordan Smith Jr': {'points': 2.0}}
        self.assertEqual(trial_picks.prop_result(pick, ['points'], players), (None, None))
