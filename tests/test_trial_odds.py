"""Private NHL / Premier League paper trial: capture, add, grade, close. No network; dates relative to now."""
import json
import plistlib
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import trial_odds
import trial_picks

NOW = datetime.now(timezone.utc).replace(microsecond=0)
START = NOW + timedelta(hours=6)
NHL_GAME = f"nhl_blackhawks_senators_{START:%Y-%m-%d}_b2"
EPL_GAME = f"england_-_premier_league_brentford_newcastleunited_{START:%Y-%m-%d}_b2"
FAR_GAME = 'nhl_far_away_game'


def z(moment):
    return trial_odds.stamp(moment)


def feed_row(event, market, side, odds, line=None, book='draftkings', player=None, main=True, selection=None):
    return {'event_id': event, 'sportsbook': book, 'market_type': market, 'selection_type': side, 'odds_american': odds,
            'line': line, 'player_name': player, 'is_live': False, 'is_main_line': main, 'selection': selection or side}


class FakeFeed:
    """Answers /events and /odds like SharpAPI; counts every request."""

    def __init__(self, prices=None, pages_per_lines=1):
        self.calls = []
        self.prices = prices or {}
        self.pages_per_lines = pages_per_lines

    def __call__(self, path, key, **params):
        self.calls.append((path, params))
        if path == '/events':
            if params['league'] == 'nhl':
                return {'data': [
                    {'id': NHL_GAME, 'home_team': 'Ottawa Senators', 'away_team': 'Chicago Blackhawks', 'start_time': z(START)},
                    {'id': FAR_GAME, 'home_team': 'A', 'away_team': 'B', 'start_time': z(NOW + timedelta(days=3))}]}
            return {'data': [{'id': EPL_GAME, 'home_team': 'Brentford', 'away_team': 'Newcastle United',
                              'start_time': z(START + timedelta(hours=1))}]}
        total = self.prices.get('total', -110)
        if params.get('event_id'):
            if params['league'] == 'nhl':
                rows = [feed_row(NHL_GAME, 'player_shots_on_goal', 'over', -120, 2.5, player='Tim Stutzle'),
                        feed_row(NHL_GAME, 'player_shots_on_goal', 'under', -105, 2.5, player='Tim Stutzle')]
            else:
                rows = [feed_row(EPL_GAME, 'player_shots_on_target', 'over', 130, 0.5, player='Igor Thiago')]
            return {'data': rows, 'pagination': {'has_more': False}}
        if params['league'] == 'nhl':
            rows = [feed_row(NHL_GAME, 'total_goals', 'over', -110, 5.5, book='fanduel'),
                    feed_row(NHL_GAME, 'total_goals', 'under', total, 5.5, book='fanduel'),
                    feed_row(NHL_GAME, 'moneyline', 'home', -150), feed_row(NHL_GAME, 'moneyline', 'away', 125),
                    feed_row(NHL_GAME, 'total_goals', 'under', 200, 4.5, main=False),
                    feed_row(NHL_GAME, '1st_period_total_goals', 'over', -120, 1.5),
                    feed_row(FAR_GAME, 'moneyline', 'home', -200),
                    feed_row(NHL_GAME, 'moneyline', 'home', -150, book='caesars')]
        else:
            rows = [feed_row(EPL_GAME, 'moneyline', 'draw', 260), feed_row(EPL_GAME, 'asian_handicap', 'home', -105, -0.25)]
        cursor = params.get('cursor') or 0
        more = cursor + 1 < self.pages_per_lines
        return {'data': rows if not cursor else [], 'pagination': {'has_more': more, 'next_cursor': cursor + 1 if more else None}}


class TrialCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.slept = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_capture(self, feed, now=NOW, requests=40):
        return trial_odds.capture(now, 'secret-key', feed, sleep=self.slept.append, root=self.root, log=lambda m: None,
                                  requests=requests)

    def stored(self, league):
        return trial_odds.read_rows(self.root / league)

    def test_capture_keeps_main_full_game_lines_at_the_two_books_inside_the_window(self):
        written = self.run_capture(FakeFeed())
        nhl = self.stored('nhl')
        markets = {(r['book'], r['market'], r['side'], r.get('player')) for r in nhl}
        self.assertIn(('fanduel', 'total_goals', 'under', None), markets)
        self.assertIn(('draftkings', 'player_shots_on_goal', 'over', 'Tim Stutzle'), markets)
        self.assertFalse(any(r['gameId'] == FAR_GAME for r in nhl), 'a game three days out is outside 36 hours')
        self.assertFalse(any(r['market'].startswith('1st_') for r in nhl))
        self.assertFalse(any(r['book'] == 'caesars' for r in nhl))
        self.assertFalse(any(r['line'] == 4.5 for r in nhl), 'alternates are not captured')
        self.assertTrue(all(r['retrievedAt'] == z(NOW) for r in nhl))
        self.assertEqual(written, len(nhl) + len(self.stored('epl')))
        self.assertEqual(len(self.stored('epl')), 3)
        self.assertNotIn('secret-key', json.dumps(nhl))
        status = json.loads((self.root / 'nhl' / 'status.json').read_text())
        self.assertEqual(status['reads'][NHL_GAME]['lines'], [z(NOW)])

    def test_capture_appends_only_when_a_number_changes(self):
        self.run_capture(FakeFeed())
        first = len(self.stored('nhl'))
        self.assertEqual(self.run_capture(FakeFeed(), now=NOW + timedelta(minutes=30)), 0)
        self.assertEqual(len(self.stored('nhl')), first)
        self.run_capture(FakeFeed({'total': -125}), now=NOW + timedelta(hours=1))
        rows = self.stored('nhl')
        self.assertEqual(len(rows), first + 1)
        self.assertEqual((rows[-1]['market'], rows[-1]['side'], rows[-1]['odds']), ('total_goals', 'under', -125))
        self.assertEqual(rows[-1]['retrievedAt'], z(NOW + timedelta(hours=1)))

    def test_request_budget_and_pacing(self):
        feed = FakeFeed(pages_per_lines=10)
        self.run_capture(feed, requests=5)
        self.assertEqual(len(feed.calls), 5)
        self.assertEqual(len(self.slept), 4)
        self.assertTrue(all(gap >= 5 for gap in self.slept), 'twelve a minute at most')
        feed = FakeFeed()
        self.slept.clear()
        self.run_capture(feed)
        self.assertLessEqual(len(feed.calls), trial_odds.RUN_REQUESTS)
        # two event lists, one page of lines per league, one page of props per game in the window
        self.assertEqual(len(feed.calls), 6)

    def test_store_must_be_private_and_outside_the_repository(self):
        with self.assertRaises(SystemExit):
            trial_odds.trials_dir({'KEENROUDY_TRIALS_DIR': str(ROOT / 'data' / 'trials')})
        with self.assertRaises(SystemExit):
            trial_odds.trials_dir({'KEENROUDY_TRIALS_DIR': str(ROOT / 'site')})
        self.assertEqual(trial_odds.trials_dir({'KEENROUDY_TRIALS_DIR': str(self.root)}), self.root.resolve())
        default = trial_odds.trials_dir({})
        self.assertEqual(default, (Path.home() / '.config' / 'keenroudy' / 'trials').resolve())

    def test_feed_timestamps_without_seconds_parse(self):
        self.assertEqual(trial_odds.parse_time('2026-12-18T18:00Z'), datetime(2026, 12, 18, 18, tzinfo=timezone.utc))
        self.assertEqual(trial_odds.parse_time('2026-12-18T16:34:01.988129702Z').second, 1)

    def test_launchd_job_runs_through_the_wrapper_at_free_minutes(self):
        with (ROOT / 'deployment/mac/com.keenroudy.sports.trial.plist').open('rb') as handle:
            job = plistlib.load(handle)
        self.assertEqual(job['ProgramArguments'][1:], ['/Users/keen/.config/keenroudy/run.sh', 'py', 'scripts/trial_odds.py', '--cron'])
        taken = set()
        for path in (ROOT / 'deployment/mac').glob('com.keenroudy.sports.*.plist'):
            if path.name.endswith('trial.plist'):
                continue
            with path.open('rb') as handle:
                other = plistlib.load(handle)
            slots = other.get('StartCalendarInterval') or []
            for slot in slots if isinstance(slots, list) else [slots]:
                taken.add(slot.get('Minute'))
        slots = job['StartCalendarInterval']
        self.assertEqual(len(slots), 5)
        self.assertFalse({s['Minute'] for s in slots} & taken)
        self.assertEqual(sum(1 for s in slots if 2 <= s['Hour'] < 5), 1, 'one overnight grade pass')


def espn_event(eid, start, home, away, hs, as_, periods=None, state='STATUS_FINAL', done=True):
    lines = periods or ([], [])
    return {'id': eid, 'date': z(start), 'status': {'type': {'name': state, 'completed': done}},
            'competitions': [{'competitors': [
                {'homeAway': 'home', 'team': {'displayName': home}, 'score': str(hs), 'linescores': [{'value': v} for v in lines[0]]},
                {'homeAway': 'away', 'team': {'displayName': away}, 'score': str(as_), 'linescores': [{'value': v} for v in lines[1]]}]}]}


class TrialPicksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        # Captured two days ago for a game that started a day and a half ago.
        self.start = NOW - timedelta(hours=50)
        self.write_quotes([
            self.quote(NHL_GAME, 'fanduel', 'total_goals', 'under', 5.5, -110, self.start - timedelta(hours=10)),
            self.quote(NHL_GAME, 'fanduel', 'total_goals', 'under', 5.5, -125, self.start - timedelta(hours=1)),
            self.quote(NHL_GAME, 'draftkings', 'moneyline', 'home', None, -150, self.start - timedelta(hours=10)),
            self.quote(NHL_GAME, 'draftkings', 'moneyline_3-way', 'draw', None, 340, self.start - timedelta(hours=10)),
            self.quote(NHL_GAME, 'draftkings', 'puck_line', 'away', 1.5, -220, self.start - timedelta(hours=10)),
            self.quote(NHL_GAME, 'draftkings', 'player_shots_on_goal', 'over', 2.5, -120, self.start - timedelta(hours=10),
                       player='Tim Stützle'),
            self.quote(NHL_GAME, 'draftkings', 'player_shots_on_goal', 'over', 3.5, 105, self.start - timedelta(hours=2),
                       player='Tim Stützle'),
            self.quote(NHL_GAME, 'draftkings', 'player_points', 'over', 0.5, -140, self.start - timedelta(hours=10),
                       player='Scratched Guy'),
            # A capture after the start is not the close.
            self.quote(NHL_GAME, 'fanduel', 'total_goals', 'under', 5.5, -300, self.start + timedelta(minutes=30)),
        ], 'nhl')
        self.write_quotes([
            self.quote(EPL_GAME, 'draftkings', 'asian_handicap', 'home', -0.25, -105, self.start - timedelta(hours=10),
                       home='Brentford', away='Newcastle United'),
            self.quote(EPL_GAME, 'fanduel', 'both_teams_to_score', 'yes', None, -140, self.start - timedelta(hours=10),
                       home='Brentford', away='Newcastle United'),
            self.quote(EPL_GAME, 'draftkings', 'player_shots_on_target', 'over', 0.5, 130, self.start - timedelta(hours=10),
                       player='Igor Thiago', home='Brentford', away='Newcastle United'),
        ], 'epl')

    def tearDown(self):
        self.tmp.cleanup()

    def quote(self, game, book, market, side, line, odds, at, player=None, home='Ottawa Senators', away='Chicago Blackhawks'):
        return {'retrievedAt': z(at), 'league': 'epl' if game == EPL_GAME else 'nhl', 'gameId': game, 'start': z(self.start),
                'home': home, 'away': away, 'book': book, 'market': market, 'side': side, 'selection': side,
                'player': player, 'line': line, 'odds': odds}

    def write_quotes(self, rows, league):
        folder = self.root / league
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / f'{self.start - timedelta(days=1):%Y-%m-%d}.jsonl').open('a') as handle:
            for row in rows:
                handle.write(json.dumps(row) + '\n')

    def add(self, when, **kw):
        args = dict(league='nhl', game=NHL_GAME, market='total_goals', side='under', odds=-110, book='fanduel',
                    reason='Both goalies stop 92 percent', facts=['Ottawa allows 2.6 goals a game'], line=5.5)
        args.update(kw)
        return trial_picks.add(self.root, when, args.pop('league'), args.pop('game'), args.pop('market'), args.pop('side'),
                               args.pop('odds'), args.pop('book'), args.pop('reason'), args.pop('facts'), **args)

    def test_add_refuses_a_price_that_is_not_the_stored_capture(self):
        early = self.start - timedelta(hours=5)
        with self.assertRaises(trial_picks.Refused):
            self.add(early, odds=-105)                         # never captured
        with self.assertRaises(trial_picks.Refused):
            self.add(early, book='draftkings')                 # no draftkings total stored
        with self.assertRaises(trial_picks.Refused):
            self.add(early, line=6.5)
        with self.assertRaises(trial_picks.Refused):
            self.add(early, facts=[])
        with self.assertRaises(trial_picks.Refused):
            self.add(early, reason='x' * 151)
        with self.assertRaises(trial_picks.Refused):
            self.add(self.start + timedelta(minutes=1))       # after the start

    def test_add_takes_the_latest_stored_price_only(self):
        when = self.start - timedelta(minutes=30)
        with self.assertRaises(trial_picks.Refused):
            self.add(when)                                     # -110 was replaced by -125
        pick = self.add(when, odds=-125)
        self.assertEqual((pick['odds'], pick['line'], pick['book']), (-125, 5.5, 'fanduel'))
        stored = trial_picks.read_jsonl(self.root / 'picks.jsonl')
        self.assertEqual([p['id'] for p in stored], [pick['id']])
        with self.assertRaises(trial_picks.Refused):
            self.add(when, odds=-125)                          # the same pick twice

    def test_add_refuses_a_stale_quote(self):
        with self.assertRaises(trial_picks.Refused) as caught:
            self.add(self.start - timedelta(minutes=5), market='moneyline', side='home', line=None, odds=-150,
                     book='draftkings')                        # read ten hours before the start, never again
        self.assertIn('capture again', str(caught.exception))
        status = {'reads': {NHL_GAME: {'start': z(self.start), 'lines': [z(self.start - timedelta(hours=1))]}}}
        (self.root / 'nhl' / 'status.json').write_text(json.dumps(status))
        pick = self.add(self.start - timedelta(minutes=5), market='moneyline', side='home', line=None, odds=-150,
                        book='draftkings')
        self.assertEqual(pick['odds'], -150)

    def test_add_refuses_a_prop_line_that_has_moved(self):
        with self.assertRaises(trial_picks.Refused):
            self.add(self.start - timedelta(hours=1), market='player_shots_on_goal', side='over', line=2.5, odds=-120,
                     book='draftkings', player='Tim Stützle')     # the 2.5 line moved to 3.5

    def picks_written_directly(self, picks):
        for pick in picks:
            base = {'id': pick['id'], 'addedAt': z(self.start - timedelta(hours=8)), 'league': 'nhl', 'gameId': NHL_GAME,
                    'start': z(self.start), 'home': 'Ottawa Senators', 'away': 'Chicago Blackhawks', 'stake': 1,
                    'player': None, 'line': None, 'reason': 'r', 'facts': ['f']}
            base.update(pick)
            trial_picks.append_jsonl(self.root / 'picks.jsonl', base)

    def espn(self, nhl_event, epl_event, summaries):
        def get(url):
            if 'scoreboard' in url:
                return {'events': [nhl_event] if 'hockey' in url else [epl_event]}
            return summaries[url.rsplit('=', 1)[1]]
        return get

    def test_grading_results_units_and_closing_line(self):
        self.picks_written_directly([
            {'id': 'p-under', 'market': 'total_goals', 'side': 'under', 'line': 5.5, 'odds': -110, 'book': 'fanduel'},
            {'id': 'p-ml', 'market': 'moneyline', 'side': 'home', 'odds': -150, 'book': 'draftkings'},
            {'id': 'p-reg', 'market': 'moneyline_3-way', 'side': 'draw', 'odds': 340, 'book': 'draftkings'},
            {'id': 'p-pl', 'market': 'puck_line', 'side': 'away', 'line': 1.5, 'odds': -220, 'book': 'draftkings'},
            {'id': 'p-sog', 'market': 'player_shots_on_goal', 'side': 'over', 'line': 2.5, 'odds': -120,
             'book': 'draftkings', 'player': 'Tim Stützle'},
            {'id': 'p-dnp', 'market': 'player_points', 'side': 'over', 'line': 0.5, 'odds': -140,
             'book': 'draftkings', 'player': 'Scratched Guy'},
            {'id': 'e-ah', 'league': 'epl', 'gameId': EPL_GAME, 'home': 'Brentford', 'away': 'Newcastle United',
             'market': 'asian_handicap', 'side': 'home', 'line': -0.25, 'odds': -105, 'book': 'draftkings'},
            {'id': 'e-btts', 'league': 'epl', 'gameId': EPL_GAME, 'home': 'Brentford', 'away': 'Newcastle United',
             'market': 'both_teams_to_score', 'side': 'yes', 'odds': -140, 'book': 'fanduel'},
            {'id': 'e-sot', 'league': 'epl', 'gameId': EPL_GAME, 'home': 'Brentford', 'away': 'Newcastle United',
             'market': 'player_shots_on_target', 'side': 'over', 'line': 0.5, 'odds': 130, 'book': 'draftkings',
             'player': 'Igor Thiago'},
        ])
        # Ottawa 3, Chicago 4 in a shootout: 3-3 after regulation, seven goals with the shootout winner.
        nhl = espn_event('401', self.start + timedelta(minutes=7), 'Ottawa Senators', 'Chicago Blackhawks', 3, 4,
                         ([1, 1, 1, 0, 0], [2, 0, 1, 0, 1]))
        epl = espn_event('501', self.start, 'Brentford', 'Newcastle United', 1, 1, state='STATUS_FULL_TIME')
        summaries = {
            '401': {'boxscore': {'players': [{'statistics': [
                {'name': 'forwards', 'keys': ['goals', 'assists', 'shotsTotal'],
                 'athletes': [{'athlete': {'displayName': 'Tim Stutzle'}, 'stats': ['1', '0', '4']}]}]}]}},
            '501': {'rosters': [{'roster': [
                {'starter': True, 'athlete': {'displayName': 'Igor Thiago'},
                 'stats': [{'name': 'shotsOnTarget', 'value': 0.0}, {'name': 'totalShots', 'value': 3.0}]},
                {'starter': False, 'subbedIn': False, 'athlete': {'displayName': 'Bench Guy'}, 'stats': []}]}]},
        }
        graded = trial_picks.grade(self.root, NOW, get=self.espn(nhl, epl, summaries), log=lambda m: None)
        by = {g['pickId']: g for g in graded}
        self.assertEqual(by['p-under']['result'], 'loss')            # 7 goals, shootout winner counts
        self.assertEqual(by['p-under']['units'], -1.0)
        self.assertEqual(by['p-ml']['result'], 'loss')
        self.assertEqual(by['p-reg']['result'], 'win')               # tied after regulation
        self.assertAlmostEqual(by['p-reg']['units'], 3.4)
        self.assertEqual(by['p-pl']['result'], 'win')
        self.assertEqual(by['p-sog']['result'], 'win')               # accents match: Stützle / Stutzle
        self.assertEqual(by['p-sog']['statValue'], 4.0)
        self.assertEqual(by['p-dnp']['result'], 'void')
        self.assertEqual(by['p-dnp']['units'], 0.0)
        self.assertEqual(by['e-ah']['result'], 'half_loss')          # -0.25 on a draw
        self.assertEqual(by['e-ah']['units'], -0.5)
        self.assertEqual(by['e-btts']['result'], 'win')
        self.assertAlmostEqual(by['e-btts']['units'], 100 / 140, places=4)
        self.assertEqual(by['e-sot']['result'], 'loss')
        # Closing: the last capture before the start, never the one after.
        self.assertEqual((by['p-under']['closeOdds'], by['p-under']['clv']), (-125, 'beat'))
        self.assertGreater(by['p-under']['clvPoints'], 0)
        self.assertEqual(by['p-sog']['clv'], 'beat')                 # over 2.5 when it closed 3.5
        self.assertEqual(by['p-ml']['clv'], 'even')
        # Graded once: a second pass writes nothing.
        self.assertEqual(trial_picks.grade(self.root, NOW, get=self.espn(nhl, epl, summaries), log=lambda m: None), [])
        report = trial_picks.report(self.root)
        nhl_all = report['rows'][('nhl', 'all')]
        self.assertEqual((nhl_all['win'], nhl_all['loss'], nhl_all['push']), (3, 2, 1))
        self.assertEqual(report['pending'], 0)
        self.assertIn('NHL all: 3-2-1', trial_picks.format_report(report))

    def test_props_wait_48_hours_and_unfinished_games_stay_pending(self):
        self.picks_written_directly([
            {'id': 'p-sog', 'market': 'player_shots_on_goal', 'side': 'over', 'line': 2.5, 'odds': -120,
             'book': 'draftkings', 'player': 'Tim Stützle'},
            {'id': 'p-ml', 'market': 'moneyline', 'side': 'home', 'odds': -150, 'book': 'draftkings'}])
        live = espn_event('401', self.start, 'Ottawa Senators', 'Chicago Blackhawks', 1, 0, state='STATUS_IN_PROGRESS', done=False)
        get = self.espn(live, live, {})
        self.assertEqual(trial_picks.grade(self.root, NOW, get=get, log=lambda m: None), [])
        final = espn_event('401', self.start, 'Ottawa Senators', 'Chicago Blackhawks', 2, 1, ([1, 1, 0], [0, 0, 1]))
        early = self.start + timedelta(hours=10)
        graded = trial_picks.grade(self.root, early, get=self.espn(final, final, {}), log=lambda m: None)
        self.assertEqual([g['pickId'] for g in graded], ['p-ml'])

    def test_quarter_and_whole_lines(self):
        margin = lambda m: (lambda ln: m + ln)
        self.assertEqual(trial_picks.line_result(-0.25, margin(1)), 'win')
        self.assertEqual(trial_picks.line_result(-0.75, margin(1)), 'half_win')
        self.assertEqual(trial_picks.line_result(0.25, margin(0)), 'half_win')
        self.assertEqual(trial_picks.line_result(-1.0, margin(1)), 'push')
        self.assertEqual(trial_picks.line_result(-1.5, margin(1)), 'loss')

    def test_team_names_match_espn(self):
        pick = {'start': z(NOW), 'home': 'Brighton', 'away': 'Wolves'}
        events = [espn_event('1', NOW, 'Manchester City', 'Manchester United', 0, 0),
                  espn_event('2', NOW + timedelta(hours=2), 'Brighton & Hove Albion', 'Wolverhampton Wanderers', 0, 0)]
        event, swapped = trial_picks.match_event(pick, events)
        self.assertEqual((event['id'], swapped), ('2', False))
        derby = {'start': z(NOW), 'home': 'Manchester United', 'away': 'Manchester City'}
        event, swapped = trial_picks.match_event(derby, events[:1])
        self.assertTrue(swapped)


if __name__ == '__main__':
    unittest.main()
