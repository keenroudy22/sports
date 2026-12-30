"""Bowl lineup checks (owner, Dec 18): no college postseason projection is shown or used before a roster check."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bowl_check
import bowl_checks
import build_site
import research_posts
import research_views
import run

EASTERN = run.EASTERN
# Today at noon Eastern, so every fixture stays current and on one Eastern day.
NOW = datetime.now(EASTERN).replace(hour=12, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
SOURCE = 'https://example.com/bowl-opt-outs'


def iso(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def game(game_id='CFB-900', season_type=3, league='CFB', **extra):
    return {'id': game_id, 'league': league, 'season': NOW.year, 'seasonType': season_type, 'week': 1,
            'state': 'pre', 'completed': False, 'kickoff': iso(NOW + timedelta(hours=4)),
            'home': {'id': '2226', 'abbreviation': 'FAU', 'name': 'Florida Atlantic Owls'},
            'away': {'id': '41', 'abbreviation': 'CONN', 'name': 'UConn Huskies'}, **extra}


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = self.root / 'bowl-checks'
        self.slate = self.root / 'slate.json'
        self.games = [game(), game('CFB-901', season_type=2), game('NFL-902', league='NFL'),
                      game('CFB-903', completed=True, state='post')]
        self.slate.write_text(json.dumps({'games': self.games}))

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = bowl_check.main(['--slate', str(self.slate), *argv], now=NOW, store=self.store)
        return code, out.getvalue(), err.getvalue()

    def rows(self):
        path = self.store / f'{NOW.year}.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_add_refuses_missing_source_unknown_game_and_non_postseason_games(self):
        cases = [
            (['add', '--game', 'CFB-900', '--status', 'clear', '--note', 'Both rosters intact'], 'source'),
            (['add', '--game', 'CFB-900', '--status', 'clear', '--note', 'Both rosters intact',
              '--source', 'http://example.com/plain'], 'https'),
            (['add', '--game', 'CFB-999', '--status', 'clear', '--note', 'x', '--source', SOURCE], 'unknown game'),
            (['add', '--game', 'CFB-901', '--status', 'clear', '--note', 'x', '--source', SOURCE], 'postseason'),
            (['add', '--game', 'NFL-902', '--status', 'clear', '--note', 'x', '--source', SOURCE], 'postseason'),
            (['add', '--game', 'CFB-903', '--status', 'clear', '--note', 'x', '--source', SOURCE], 'final'),
            (['add', '--game', 'CFB-900', '--status', 'changed', '--note', '   ', '--source', SOURCE], 'note'),
            (['add', '--game', 'CFB-900', '--status', 'changed', '--note', 'x' * 201, '--source', SOURCE], 'longer'),
        ]
        for argv, reason in cases:
            code, _, err = self.cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn(reason, err, argv)
        self.assertEqual(self.rows(), [], 'a refused check writes nothing')
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bowl_check.main(['--slate', str(self.slate), 'add', '--game', 'CFB-900', '--status', 'maybe',
                             '--note', 'x', '--source', SOURCE], now=NOW, store=self.store)

    def test_add_appends_and_the_newest_check_wins(self):
        code, out, _ = self.cli('add', '--game', 'CFB-900', '--status', 'changed',
                                '--note', 'FAU starting QB and two DL opted out', '--source', SOURCE)
        self.assertEqual(code, 0)
        self.assertIn('changed check for CFB-900', out)
        first = (self.store / f'{NOW.year}.jsonl').read_text()
        later = NOW + timedelta(minutes=30)
        out = io.StringIO()
        with redirect_stdout(out):
            bowl_check.main(['--slate', str(self.slate), 'add', '--game', 'CFB-900', '--status', 'clear',
                             '--note', 'Backup QB has started four games', '--source', SOURCE,
                             '--source', 'https://example.com/depth'], now=later, store=self.store)
        text = (self.store / f'{NOW.year}.jsonl').read_text()
        self.assertTrue(text.startswith(first), 'append-only: the first row is untouched')
        rows = self.rows()
        self.assertEqual([r['status'] for r in rows], ['changed', 'clear'])
        self.assertEqual(rows[0], {'gameId': 'CFB-900', 'checkedAt': iso(NOW), 'status': 'changed',
                                   'note': 'FAU starting QB and two DL opted out', 'sources': [SOURCE]})
        latest = bowl_checks.load(self.store)['CFB-900']
        self.assertEqual((latest['status'], len(latest['sources'])), ('clear', 2))
        code, out, _ = self.cli('list')
        self.assertEqual(code, 0)
        self.assertIn('CLEAR', out)
        self.assertIn('Backup QB has started four games', out)
        self.assertNotIn('CFB-901', out, 'only postseason college games are listed')

    def test_a_later_appended_row_wins_even_with_an_earlier_timestamp(self):
        bowl_check.main(['--slate', str(self.slate), 'add', '--game', 'CFB-900', '--status', 'clear',
                         '--note', 'No absences', '--source', SOURCE], now=NOW, store=self.store)
        with redirect_stdout(io.StringIO()):
            bowl_check.main(['--slate', str(self.slate), 'add', '--game', 'CFB-900', '--status', 'changed',
                             '--note', 'Correction: QB opted out', '--source', SOURCE],
                            now=NOW - timedelta(minutes=5), store=self.store)
        self.assertEqual(bowl_checks.load(self.store)['CFB-900']['status'], 'changed')

    def test_adjustment_needs_changed_status_a_bounded_number_a_note_and_a_source(self):
        base = ['add', '--game', 'CFB-900', '--note', 'ALA: 4 draft opt-outs, RB Crowell, 2 OL out, OC fired']
        for argv, reason in [
            (base + ['--status', 'clear', '--home-points', '-7', '--source', SOURCE], 'status changed'),
            (base + ['--status', 'changed', '--home-points', '-40', '--source', SOURCE], 'between'),
            (base + ['--status', 'changed', '--home-points', '-7'], 'source'),
            (['add', '--game', 'CFB-900', '--status', 'changed', '--note', ' ', '--home-points', '-7',
              '--source', SOURCE], 'note'),
        ]:
            code, _, err = self.cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn(reason, err, argv)
        self.assertEqual(self.rows(), [])
        code, _, _ = self.cli(*base, '--status', 'changed', '--home-points', '-7', '--total-points', '-3.5',
                              '--source', SOURCE)
        self.assertEqual(code, 0)
        self.assertEqual((self.rows()[0]['homePoints'], self.rows()[0]['totalPoints']), (-7.0, -3.5))
        block = bowl_checks.state(self.games[0], bowl_checks.load(self.store))
        self.assertEqual((block['held'], block['adjusted'], block['title']), (False, True, 'Adjusted for bowl absences'))
        code, out, _ = self.cli('list')
        self.assertIn('ADJUSTED', out)
        self.assertIn('home -7, total -3.5', out)

    def test_list_shows_pending_and_malformed_rows_are_ignored(self):
        self.store.mkdir()
        (self.store / f'{NOW.year}.jsonl').write_text(
            'not json\n' + json.dumps({'gameId': 'CFB-900', 'status': 'clear', 'note': 'no source',
                                       'checkedAt': iso(NOW), 'sources': []}) + '\n')
        self.assertEqual(bowl_checks.load(self.store), {})
        code, out, _ = self.cli('list')
        self.assertEqual(code, 0)
        self.assertIn('PENDING', out)
        self.assertIn('CONN at FAU', out)


class States(unittest.TestCase):
    def check(self, status, note='FAU starting QB and two DL opted out'):
        return {'CFB-900': {'gameId': 'CFB-900', 'status': status, 'note': note, 'checkedAt': iso(NOW),
                            'sources': [SOURCE]}}

    def test_three_states_and_other_games(self):
        pending = bowl_checks.state(game(), {})
        self.assertEqual((pending['status'], pending['held'], pending['title']),
                         ('pending', True, 'Bowl lineup check pending'))
        changed = bowl_checks.state(game(), self.check('changed'))
        self.assertEqual((changed['status'], changed['held'], changed['title'], changed['note']),
                         ('changed', True, 'Lineup changed: projection on hold', 'FAU starting QB and two DL opted out'))
        clear = bowl_checks.state(game(), self.check('clear', 'No starters out'))
        self.assertEqual((clear['status'], clear['held'], clear['note']), ('clear', False, 'No starters out'))
        adjusted = bowl_checks.state(game(), {'CFB-900': {**self.check('changed')['CFB-900'], 'homePoints': -7}})
        self.assertEqual((adjusted['held'], adjusted['adjusted'], adjusted['adjustment']),
                         (False, True, {'homePoints': -7.0, 'totalPoints': 0.0}))
        self.assertFalse(changed['adjusted'], 'changed with no adjustment stays on hold')
        self.assertIsNone(bowl_checks.state(game(season_type=2), {}), 'regular season is not gated')

    def test_adjusted_snapshot_moves_scores_and_chance_without_touching_the_stored_row(self):
        snapshot = {'margin': 2.9, 'total': 63.3, 'home': {'points': 33.1}, 'away': {'points': 30.2},
                    'homeWinProb': 0.578, 'sd': {'margin': 14.6, 'total': 16.0},
                    'range80': {'margin': [-15.8, 21.6], 'total': [42.8, 83.8]}}
        stored = json.dumps(snapshot, sort_keys=True)
        block = {'adjustment': {'homePoints': -7.0, 'totalPoints': -3.0}, 'note': 'FAU QB out', 'checkedAt': iso(NOW)}
        out = bowl_checks.adjust_snapshot(snapshot, block)
        self.assertEqual(json.dumps(snapshot, sort_keys=True), stored, 'the stored snapshot is untouched')
        self.assertEqual((out['margin'], out['total'], out['home']['points'], out['away']['points']),
                         (-4.1, 60.3, 28.1, 32.2))
        self.assertAlmostEqual(out['homeWinProb'], bowl_checks.win_prob(-4.1, 14.6), places=3)
        self.assertLess(out['homeWinProb'], 0.5)
        self.assertAlmostEqual(bowl_checks.win_prob(2.9, 14.6), 0.578, places=2, msg='same conversion as the model')
        self.assertEqual(out['range80'], {'margin': [-22.8, 14.6], 'total': [39.8, 80.8]})
        self.assertEqual(bowl_checks.adjust_snapshot(snapshot, {'adjustment': None}), snapshot)
        halfway = bowl_checks.adjust_snapshot(snapshot, {'adjustment': {'homePoints': -7.0, 'totalPoints': -3.0,
                                                                        'homeLine': 10.0, 'bookTotal': 50.3}})
        self.assertEqual((halfway['margin'], halfway['total']), (-7.05, 55.3), 'halfway between -4.1 and the book, away by 10')
        self.assertEqual(json.dumps(snapshot, sort_keys=True), stored)

    def test_a_changed_check_saves_the_line_it_saw(self):
        market = {'market': {'spread': -14.5, 'total': 50.5}}
        row = bowl_checks.new_row({**game(), **market}, 'changed', 'QB out', ['https://example.com/a'], NOW, 8.0, -4.0)
        self.assertEqual((row['homeLine'], row['bookTotal']), (-14.5, 50.5))
        self.assertEqual(bowl_checks.adjustment(row)['homeLine'], -14.5)
        self.assertNotIn('homeLine', bowl_checks.new_row(game(), 'changed', 'QB out', ['https://example.com/a'], NOW, 8.0))
        self.assertNotIn('homeLine', bowl_checks.new_row({**game(), **market}, 'clear', 'All in', ['https://example.com/a'], NOW))
        self.assertTrue(bowl_checks.row_problems({**row, 'homeLine': 'x'}))
        self.assertIsNone(bowl_checks.state(game(league='NFL'), {}), 'NFL is not gated')


class Build(unittest.TestCase):
    def card(self):
        return {'id': 'CFB-900', 'league': 'CFB', 'seasonType': 3, 'state': 'pre', 'completed': False, 'fcs': False,
                'kickoff': iso(NOW + timedelta(hours=4)),
                'home': {'name': 'Florida Atlantic Owls'}, 'away': {'name': 'UConn Huskies'},
                'market': {'homeML': 110, 'awayML': -130, 'spread': 2.5, 'book': 'DraftKings',
                           'retrievedAt': iso(NOW - timedelta(minutes=20))},
                'v2': {'home': 33.1, 'away': 30.2, 'margin': 2.9, 'total': 63.3, 'winProb': 0.578, 'sparse': False,
                       'publishedAt': iso(NOW - timedelta(hours=2))},
                'lean': {'spread': 5.4, 'side': 'home'}, 'value': {'spread': {}}, 'marketRead': {'ourGap': {}},
                'whyDiffer': {'text': 'x'}}

    def test_unchecked_card_loses_winner_chance_lean_and_upset_watch(self):
        card = self.card()
        self.assertIsNotNone(research_views.upset_watch(card, NOW), 'the fixture would be an upset call')
        build_site.hold_card(card)
        for key in ('v2', 'lean', 'value', 'marketRead', 'upsetWatch', 'whyDiffer'):
            self.assertIsNone(card[key], key)
        self.assertIsNone(research_views.upset_watch(card, NOW))

    def test_an_adjusted_projection_drives_the_card_and_can_remove_an_upset_call(self):
        snapshot = {'margin': 2.9, 'total': 63.3, 'home': {'points': 33.1}, 'away': {'points': 30.2},
                    'homeWinProb': 0.578, 'sd': {'margin': 14.6, 'total': 16.0}, 'sparse': False,
                    'range80': {'margin': [-15.8, 21.6], 'total': [42.8, 83.8]}, 'model': 'v2.0',
                    'publishedAt': iso(NOW - timedelta(hours=2))}
        block = {'adjustment': {'homePoints': -7.0, 'totalPoints': 0.0}, 'note': 'FAU QB out', 'checkedAt': iso(NOW)}
        card = {**self.card(), 'v2': build_site.v2_summary(bowl_checks.adjust_snapshot(snapshot, block))}
        self.assertEqual((card['v2']['home'], card['v2']['away'], card['v2']['adjusted']), (29.6, 33.7, True))
        self.assertIsNone(research_views.upset_watch(card, NOW), 'FAU is no longer the projected winner')

    def test_board_rows_lose_their_grade_until_cleared(self):
        row = {'gameId': 'CFB-900', 'state': 'open', 'grade': {'edge': 6}, 'gradeNote': None}
        build_site.hold_lineup(row, game(), {})
        self.assertIsNone(row['grade'])
        self.assertIn('Bowl lineup check pending', row['gradeNote'])
        clear = {'CFB-900': {'gameId': 'CFB-900', 'status': 'clear', 'note': 'ok', 'checkedAt': iso(NOW),
                             'sources': [SOURCE]}}
        row = {'gameId': 'CFB-900', 'state': 'open', 'grade': {'edge': 6}, 'gradeNote': None}
        build_site.hold_lineup(row, game(), clear)
        self.assertEqual(row['grade'], {'edge': 6})
        adjusted = {'CFB-900': {**clear['CFB-900'], 'status': 'changed', 'homePoints': -7}}
        side = {'gameId': 'CFB-900', 'state': 'open', 'gameMarket': True, 'grade': {'edge': 6}}
        prop = {'gameId': 'CFB-900', 'state': 'open', 'athleteId': '9', 'grade': {'edge': 6}}
        build_site.hold_lineup(side, game(), adjusted)
        build_site.hold_lineup(prop, game(), adjusted)
        self.assertEqual(side['grade'], {'edge': 6}, 'a game line is graded from the adjusted margin')
        self.assertIsNone(prop['grade'], 'player projections wait: they do not know who opted out')
        self.assertIn('player projections on hold', prop['gradeNote'])
        row = {'gameId': 'CFB-901', 'state': 'open', 'grade': {'edge': 6}}
        build_site.hold_lineup(row, game('CFB-901', season_type=2), {})
        self.assertEqual(row['grade'], {'edge': 6}, 'regular season untouched')


class Selection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Path(self.tmp.name) / 'bowl-checks'
        self.patch = mock.patch.object(bowl_checks, 'STORE', self.store)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def add(self, status):
        bowl_checks.append({'gameId': 'CFB-900', 'status': status, 'note': 'checked', 'checkedAt': iso(NOW),
                            'sources': [SOURCE]}, NOW.year)

    def test_desk_candidates_skip_postseason_games_without_a_clear_check(self):
        games = {'CFB-900': game(), 'CFB-901': game('CFB-901', season_type=2)}
        prop = lambda gid: {'gameId': gid, 'state': 'open', 'athleteId': '77' + gid[-1], 'position': 'QB',
                            'stat': 'passYds', 'direction': 'under', 'line': 230.5, 'odds': -110,
                            'book': 'DraftKings', 'grade': {'raw': .58, 'edge': 4}, 'id': 'p-' + gid}
        lines = [prop('CFB-900'), prop('CFB-901')]
        self.assertEqual([c['gameIds'] for c in run.candidates(lines, games, NOW)], [['CFB-901']])
        self.add('changed')
        self.assertEqual([c['gameIds'] for c in run.candidates(lines, games, NOW)], [['CFB-901']])
        self.add('clear')
        self.assertEqual(sorted(c['gameIds'][0] for c in run.candidates(lines, games, NOW)), ['CFB-900', 'CFB-901'])

    def test_an_adjusted_game_line_can_be_selected(self):
        bowl_checks.append({'gameId': 'CFB-900', 'status': 'changed', 'note': 'FAU QB out', 'checkedAt': iso(NOW),
                            'sources': [SOURCE], 'homePoints': -7}, NOW.year)
        side = {'gameId': 'CFB-900', 'state': 'open', 'gameMarket': True, 'market': 'point spread', 'side': 'away',
                'line': -2.5, 'book': 'DraftKings', 'odds': -110, 'grade': {'tier': 'strong', 'edge': 6.0}}
        with mock.patch.object(run, 'AUTO_GAME_LINES', True):
            self.assertEqual(len(run.candidates([side], {'CFB-900': game()}, NOW)), 1)
        self.assertEqual([g['id'] for g in research_posts.slate_games({'games': [game()]}, NOW)], ['CFB-900'])

    def test_research_posts_and_upset_watch_skip_unchecked_bowls(self):
        watch = {'side': 'home', 'team': 'Florida Atlantic Owls', 'odds': 110, 'opponentOdds': -130,
                 'modelChance': .578, 'marketChanceNoVig': .45, 'observedAt': iso(NOW - timedelta(minutes=10)),
                 'book': 'DraftKings', 'projectedFor': 33.1, 'projectedAgainst': 30.2}
        regular = {**game('CFB-901', season_type=2), 'upsetWatch': watch}
        data = {'games': [{**game(), 'upsetWatch': watch}, regular]}
        self.assertEqual([g['id'] for g in research_posts.slate_games(data, NOW)], ['CFB-901'])
        self.assertEqual([g['id'] for g in research_posts.next_slate_games(data, NOW)], ['CFB-901'])
        self.assertEqual([g['id'] for g in research_posts.slate_games(
            {'games': [{**game(), 'bowlCheck': {'status': 'pending', 'held': True}}]}, NOW, checks={})], [])
        self.add('clear')
        self.assertEqual(sorted(g['id'] for g in research_posts.slate_games(data, NOW)), ['CFB-900', 'CFB-901'])


class Whitelist(unittest.TestCase):
    def test_a_desk_run_commits_operator_checks(self):
        self.assertTrue(run.allowed(f'data/bowl-checks/{NOW.year}.jsonl'))
        self.assertTrue(run.allowed('data/bowl-checks/'))


if __name__ == '__main__':
    unittest.main()
