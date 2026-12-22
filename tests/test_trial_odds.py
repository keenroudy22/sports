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

    def __init__(self, prices=None, pages_per_lines=1, drop=()):
        self.calls = []
        self.prices = prices or {}
        self.pages_per_lines = pages_per_lines
        self.drop = set(drop)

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
        rows = [r for r in rows if (r['market_type'], r['selection_type'], r['sportsbook']) not in self.drop]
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

    def run_capture(self, feed, now=NOW, requests=40, clock=None):
        # The NHL and Premier League as they were; college basketball has its own tests (test_trial_cbb.py).
        leagues = {k: trial_odds.LEAGUES[k] for k in ('nhl', 'epl')}
        return trial_odds.capture(now, 'secret-key', feed, sleep=self.slept.append, root=self.root, log=lambda m: None,
                                  requests=requests, clock=clock or (lambda: now), leagues=leagues)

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
        key = trial_odds.quote_key({'gameId': NHL_GAME, 'book': 'fanduel', 'market': 'total_goals', 'side': 'under'})
        self.assertEqual(status['quotes'][key], {'start': z(START), 'line': 5.5, 'odds': -110, 'confirmedAt': z(NOW)})

    def test_a_quote_the_books_stop_listing_is_no_longer_current(self):
        """Fix 1: only quotes in a complete read are confirmed; a quote a complete read leaves out is marked missing."""
        self.run_capture(FakeFeed())
        later = NOW + timedelta(hours=1)
        self.run_capture(FakeFeed(drop={('moneyline', 'home', 'draftkings')}), now=later)
        status = trial_odds.load_status(self.root / 'nhl')
        gone = status['quotes'][trial_odds.quote_key({'gameId': NHL_GAME, 'book': 'draftkings', 'market': 'moneyline',
                                                       'side': 'home'})]
        self.assertEqual((gone['confirmedAt'], gone['missingAt']), (z(NOW), z(later)))
        kept = status['quotes'][trial_odds.quote_key({'gameId': NHL_GAME, 'book': 'draftkings', 'market': 'moneyline',
                                                       'side': 'away'})]
        self.assertEqual(kept['confirmedAt'], z(later))
        args = dict(league='nhl', game=NHL_GAME, market='moneyline', side='home', odds=-150, book='draftkings',
                    reason='Ottawa at home', facts=['f'])
        with self.assertRaises(trial_picks.Refused) as caught:
            trial_picks.add(self.root, later + timedelta(minutes=5), **args)
        self.assertIn('stopped listing', str(caught.exception))
        # A partial read (pages cut short) confirms nothing and marks nothing missing.
        partial = NOW + timedelta(hours=2)
        self.run_capture(FakeFeed(pages_per_lines=10), now=partial, requests=3)
        again = trial_odds.load_status(self.root / 'nhl')['quotes']
        self.assertEqual(again[trial_odds.quote_key({'gameId': NHL_GAME, 'book': 'draftkings', 'market': 'moneyline',
                                                      'side': 'away'})]['confirmedAt'], z(later))
        # Listed again in a complete read: current again.
        back = NOW + timedelta(hours=3)
        self.run_capture(FakeFeed(), now=back)
        pick = trial_picks.add(self.root, back + timedelta(minutes=5), **args)
        self.assertEqual(pick['odds'], -150)

    def test_each_response_is_stamped_when_it_arrives_and_post_start_reads_are_dropped(self):
        """Fix 2: a page fetched at or after a game's start is never stored as a pre-match price."""
        ticks = iter([NOW, NOW + timedelta(minutes=1), NOW + timedelta(minutes=2),
                      START, START + timedelta(minutes=1), START + timedelta(minutes=2)])
        clock = lambda: next(ticks)
        self.run_capture(FakeFeed(), clock=clock)
        nhl = self.stored('nhl')
        self.assertTrue(nhl)
        self.assertEqual({r['retrievedAt'] for r in nhl}, {z(NOW + timedelta(minutes=1))})   # the line page's arrival
        self.assertFalse(any(r.get('player') for r in nhl), 'props read at the start are not pre-match')
        epl = self.stored('epl')
        self.assertEqual({r['retrievedAt'] for r in epl if r.get('player')}, {z(START + timedelta(minutes=2))})
        status = trial_odds.load_status(self.root / 'nhl')
        self.assertFalse(any('player_shots_on_goal' in k for k in status['quotes']))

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

    def test_fractional_seconds_keep_a_non_utc_offset(self):
        """Fix 5: the fraction is cut to microseconds without eating the offset after it."""
        moment = trial_odds.parse_time('2026-12-18T19:00:00.123456789+01:00')
        self.assertEqual(moment, datetime(2026, 12, 18, 18, 0, 0, 123456, tzinfo=timezone.utc))
        self.assertEqual(trial_odds.parse_time('2026-12-18T13:00:00.5-05:00'),
                         datetime(2026, 12, 18, 18, 0, 0, 500000, tzinfo=timezone.utc))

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
        for league in ('nhl', 'epl'):
            self.confirm_from_rows(league)

    def tearDown(self):
        self.tmp.cleanup()

    def confirm_from_rows(self, league, **overrides):
        """status.json as complete reads before the start would leave it: each quote's last pre-start row confirmed."""
        rows = trial_odds.read_rows(self.root / league)
        latest = trial_odds.latest_quotes(rows, before=self.start - timedelta(seconds=1))
        status = trial_odds.load_status(self.root / league)
        book = status.setdefault('quotes', {})
        for row in latest.values():
            book[trial_odds.quote_key(row)] = {'start': row['start'], 'line': row.get('line'), 'odds': row['odds'],
                                               'confirmedAt': overrides.get(row['market'], row['retrievedAt'])}
        trial_odds.save_status(self.root / league, status)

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
        self.confirm_from_rows('nhl', moneyline=z(self.start - timedelta(hours=1)))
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
        # Fix 4: the did-not-play void is no action: not a push, not in the 50-play count or the ROI.
        self.assertEqual((nhl_all['win'], nhl_all['loss'], nhl_all['push'], nhl_all['void']), (3, 2, 0, 1))
        self.assertEqual(nhl_all['n'], 5)
        self.assertEqual(report['pending'], 0)
        text = trial_picks.format_report(report)
        self.assertIn('NHL all: 3-2-0', text)
        self.assertIn('void 1  [5 of 50 graded]', text)
        roi = round(nhl_all['units'] / 5 * 100, 1)
        self.assertIn(f'({roi:+.1f}%)', text)

    def test_props_wait_48_hours_and_unfinished_games_stay_pending(self):
        self.picks_written_directly([
            {'id': 'p-sog', 'market': 'player_shots_on_goal', 'side': 'over', 'line': 2.5, 'odds': -120,
             'book': 'draftkings', 'player': 'Tim Stützle'},
            {'id': 'p-ml', 'market': 'moneyline', 'side': 'home', 'odds': -150, 'book': 'draftkings'}])
        live = espn_event('401', self.start, 'Ottawa Senators', 'Chicago Blackhawks', 1, 0, state='STATUS_IN_PROGRESS', done=False)
        get = self.espn(live, live, {})
        self.assertEqual(trial_picks.grade(self.root, self.start + timedelta(hours=4), get=get, log=lambda m: None), [])
        final = espn_event('401', self.start, 'Ottawa Senators', 'Chicago Blackhawks', 2, 1, ([1, 1, 0], [0, 0, 1]))
        early = self.start + timedelta(hours=10)
        graded = trial_picks.grade(self.root, early, get=self.espn(final, final, {}), log=lambda m: None)
        self.assertEqual([g['pickId'] for g in graded], ['p-ml'])

    def test_postponed_game_voids_after_48_hours_and_a_reschedule_is_found_by_teams(self):
        """Fix 3: postponed and not played within 48 hours is void; played later inside the window is graded."""
        self.picks_written_directly([
            {'id': 'p-ml', 'market': 'moneyline', 'side': 'home', 'odds': -150, 'book': 'draftkings'}])
        postponed = espn_event('401', self.start, 'Ottawa Senators', 'Chicago Blackhawks', 0, 0,
                               state='STATUS_POSTPONED', done=False)
        replay = espn_event('402', self.start + timedelta(hours=30), 'Ottawa Senators', 'Chicago Blackhawks', 4, 2)

        def board(*events):
            return lambda url: {'events': list(events)}
        # Still inside the window with no replay yet: pending.
        self.assertEqual(trial_picks.grade(self.root, self.start + timedelta(hours=20), get=board(postponed),
                                           log=lambda m: None), [])
        # Replayed 30 hours later, a new ESPN event: graded from the replay.
        graded = trial_picks.grade(self.root, self.start + timedelta(hours=40), get=board(postponed, replay),
                                   log=lambda m: None)
        self.assertEqual([(g['result'], g['espnEventId']) for g in graded], [('win', '402')])

    def test_postponed_game_not_replayed_in_48_hours_is_void(self):
        self.picks_written_directly([
            {'id': 'p-ml', 'market': 'moneyline', 'side': 'home', 'odds': -150, 'book': 'draftkings'},
            {'id': 'p-tot', 'market': 'total_goals', 'side': 'under', 'line': 5.5, 'odds': -110, 'book': 'fanduel'}])
        postponed = espn_event('401', self.start, 'Ottawa Senators', 'Chicago Blackhawks', 0, 0,
                               state='STATUS_POSTPONED', done=False)
        too_late = espn_event('403', self.start + timedelta(hours=55), 'Ottawa Senators', 'Chicago Blackhawks', 4, 2)
        get = lambda url: {'events': [postponed, too_late]}
        self.assertEqual(trial_picks.grade(self.root, self.start + timedelta(hours=47), get=get, log=lambda m: None), [])
        graded = trial_picks.grade(self.root, self.start + timedelta(hours=60), get=get, log=lambda m: None)
        self.assertEqual({g['result'] for g in graded}, {'void'})
        self.assertTrue(all(g['units'] == 0 and 'postponed' in g['note'] for g in graded))
        report = trial_picks.report(self.root)['rows'][('nhl', 'all')]
        self.assertEqual((report['n'], report['void'], report['push']), (0, 2, 0))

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
