import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import backstop
import receipts

NOW = datetime(2026, 11, 30, 20, 10, tzinfo=timezone.utc)   # 3:10 PM Eastern


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def game(gid, minutes, league='NFL'):
    return {'id': gid, 'league': league, 'state': 'pre', 'kickoff': stamp(NOW + timedelta(minutes=minutes)),
            'home': {'id': '1'}, 'away': {'id': '2'}}


class Windows(unittest.TestCase):
    def test_groups_nearby_starts_and_splits_later_ones(self):
        games = {g['id']: g for g in (game('a', 55), game('b', 75), game('c', 300), game('d', 60, 'NBA'))}
        windows = backstop.windows(games, NOW)
        self.assertEqual([w['games'] for w in windows], [['a', 'b'], ['c']])

    def test_due_only_between_sixty_and_thirty_minutes_before_the_first_start(self):
        window = backstop.windows({'a': game('a', 55)}, NOW)[0]
        self.assertTrue(backstop.due(window, NOW))
        self.assertFalse(backstop.due(window, NOW - timedelta(minutes=10)))
        self.assertFalse(backstop.due(window, NOW + timedelta(minutes=30)))

    def test_bigger_windows_need_more_plays(self):
        self.assertEqual(backstop.minimum({'games': list('abcdef')}), 3)
        self.assertEqual(backstop.minimum({'games': list('abc')}), 2)
        self.assertEqual(backstop.minimum({'games': list('ab')}), 1)

    def test_counts_public_and_queued_straights_but_not_tickets_or_withdrawals(self):
        window = {'games': ['a']}
        first = {'p1': {'gameIds': ['a']}, 't1': {'gameIds': ['a'], 'legs': [{}]}, 'p2': {'gameIds': ['z']}}
        queue = [{'id': 'q1', 'pick': {'gameIds': ['a']}}, {'id': 'q2', 'withdrawnAt': 'x', 'pick': {'gameIds': ['a']}}]
        self.assertEqual(backstop.straights_in(window, first, queue), 2)

    def test_not_effective_before_the_release(self):
        with tempfile.TemporaryDirectory() as conf:
            self.assertEqual(backstop.due_windows({'a': game('a', 55)}, backstop.EFFECTIVE - timedelta(minutes=1), conf), [])


class Ranking(unittest.TestCase):
    def setUp(self):
        self.game = game('g', 55)
        self.ctx = SimpleNamespace(
            games={'g': self.game}, names={'7': 'Test Player Jr.'}, player_team={'7': '1'},
            prop_odds={'g': {'retrievedAt': stamp(NOW - timedelta(minutes=20)), 'books': {
                'draftkings': {'markets': {'rec': {'Test Player': {'line': 4.5, 'over': -105, 'under': -115}}}},
                'fanduel': {'markets': {'rec': {'Test Player': {'line': 4.5, 'over': -130, 'under': 100}}}}}}})
        self.records = [{'league': 'NFL', 'season': 2026, 'kickoff': stamp(NOW - timedelta(days=7 * i)),
                         'players': [{'id': '7', 'rec': value}]} for i, value in enumerate((6, 5, 7, 3, 5, 6), 1)]

    def test_best_price_side_with_supporting_recent_games(self):
        rows = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW)
        self.assertEqual([(r['side'], r['book'], r['odds']) for r in rows], [('over', 'DraftKings', -105)])
        row = rows[0]
        self.assertEqual(row['player'], 'Test Player Jr.')
        self.assertEqual((row['hits'], len(row['values'])), (5, 6))

    def test_kalshi_joins_the_fair_price_when_it_quotes_the_line(self):
        plain = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW)[0]
        with patch.object(backstop, 'kalshi_over', return_value=0.60):
            blended = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW, {'g': {}})[0]
        self.assertIsNone(plain['kalshiOver'])
        self.assertEqual(blended['kalshiOver'], 0.60)
        self.assertGreater(blended['fair'], plain['fair'])
        self.assertAlmostEqual(blended['fair'], (2 * plain['fair'] + 0.60) / 3, places=6)

    def test_kalshi_failure_leaves_the_backstop_on_two_books(self):
        with patch('kalshi_capture.capture', side_effect=SystemExit('store changed')):
            self.assertEqual(backstop.kalshi_records(NOW, '/nonexistent', log=lambda *_: None), {})

    def test_listed_player_without_the_stat_counts_as_zero(self):
        self.records[0]['players'] = [{'id': '7', 'car': 4}]
        self.assertEqual(backstop.recent_values(self.records, '7', 'rec', NOW, 'NFL')[0], 0)

    def test_different_lines_are_skipped_but_one_sane_book_is_enough(self):
        books = self.ctx.prop_odds['g']['books']
        books['fanduel']['markets']['rec']['Test Player']['line'] = 5.5
        self.assertEqual(backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW), [])
        del books['fanduel']
        rows = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW)
        self.assertEqual([(r['book'], r['otherOdds']) for r in rows], [('DraftKings', None)])
        self.assertIn('DraftKings has the over at -105.', backstop.spec_for(rows[0], NOW)['review']['why'])

    def test_broken_quotes_are_screened(self):
        self.assertFalse(backstop.sane_pair({'over': 2000, 'under': -113}))
        self.assertFalse(backstop.sane_pair({'over': -110}))
        self.assertTrue(backstop.sane_pair({'over': -110, 'under': -110}))
        books = self.ctx.prop_odds['g']['books']
        books['draftkings']['markets']['rec']['Test Player'].update(over=2000, under=-5000)
        rows = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW)
        self.assertTrue(all(r['book'] == 'FanDuel' for r in rows))

    def test_books_far_apart_are_treated_as_broken(self):
        books = self.ctx.prop_odds['g']['books']
        books['draftkings']['markets']['rec']['Test Player'].update(over=-300, under=230)
        self.assertEqual(backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW), [])

    def test_unders_rank_ahead_of_overs(self):
        self.records = [{'league': 'NFL', 'season': 2026, 'kickoff': stamp(NOW - timedelta(days=7 * i)),
                         'players': [{'id': '7', 'rec': value}]} for i, value in enumerate((6, 3, 7, 3, 5, 2), 1)]
        rows = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW)
        self.assertEqual([r['side'] for r in rows], ['under', 'over'])

    def test_reason_states_only_stored_facts_in_first_person(self):
        row = backstop.candidates(self.ctx, {'games': ['g']}, self.records, NOW)[0]
        review = backstop.spec_for(row, NOW)['review']
        self.assertEqual(review['reviewer'], backstop.REVIEWER)
        self.assertTrue(review['automated'])
        self.assertIn('5+ catches in 5 of the last 6 games', review['why'])
        self.assertIn('DraftKings has the over at -105 while FanDuel charges -130', review['why'])
        self.assertIn("I'll take the better number", review['why'])
        self.assertIn('The worst of those 6 games was 3 catches', review['risk'])


class FillAndState(unittest.TestCase):
    def test_full_window_is_left_alone_and_handled_windows_do_not_repeat(self):
        with tempfile.TemporaryDirectory() as conf:
            window = backstop.windows({'a': game('a', 55)}, NOW)[0]
            ctx = SimpleNamespace(first={'p': {'gameIds': ['a']}})
            with patch('release_queue.load', return_value={'plays': []}):
                self.assertEqual(backstop.fill(window, ctx, [], {}, NOW, conf), ([], []))
            backstop._mark(conf, window)
            self.assertEqual(backstop.due_windows({'a': game('a', 55)}, NOW, conf), [])


class RulebookDec5(unittest.TestCase):
    def test_worker_never_forces_a_play_into_a_short_window(self):
        self.assertFalse(backstop.AUTO_ADMIT)
        with tempfile.TemporaryDirectory() as conf, \
                patch.object(backstop, 'fill', side_effect=AssertionError('forced a football play')), \
                patch.object(backstop, 'nba_fill', side_effect=AssertionError('forced an NBA play')), \
                patch.object(backstop, 'due_windows', side_effect=AssertionError('looked for short windows')):
            self.assertEqual(backstop.run_if_due(NOW, conf=conf, root=conf), [])


class NBAWindows(unittest.TestCase):
    def row(self, **extra):
        base = {'eventId': '9', 'athleteId': '7', 'name': 'Test Player', 'book': 'DraftKings', 'stat': 'pts',
                'line': 19.5, 'over': -110, 'under': -110, 'hold': None,
                'sourceAt': stamp(NOW - timedelta(hours=1)), 'currentRole': {'games': 6, 'medianMinutes': 30},
                'last10': {'values': [25, 15, 14, 16, 22, 12, 18]}}
        return dict(base, **extra)

    def test_groups_tonights_tips(self):
        slate = {'games': [{'id': 'NBA-1', 'status': 'scheduled', 'kickoff': stamp(NOW + timedelta(minutes=50))},
                           {'id': 'NBA-2', 'status': 'scheduled', 'kickoff': stamp(NOW + timedelta(minutes=80))},
                           {'id': 'NBA-3', 'status': 'final', 'kickoff': stamp(NOW + timedelta(minutes=50))}]}
        windows = backstop.nba_windows(NOW, slate)
        self.assertEqual([w['games'] for w in windows], [['NBA-1', 'NBA-2']])
        self.assertEqual(windows[0]['league'], 'NBA')

    def test_counts_published_picks_for_the_window(self):
        window = {'games': ['NBA-9']}
        ledger = [{'id': 'a', 'type': 'publish', 'eventId': 'NBA-9'}, {'id': 'a', 'type': 'settle', 'eventId': 'NBA-9'},
                  {'id': 'b', 'type': 'publish', 'eventId': 'NBA-8'}]
        self.assertEqual(backstop.nba_posted(window, ledger), 1)

    def test_candidates_keep_hard_holds_and_rank_unders_first(self):
        window = {'games': ['NBA-9']}
        rows = backstop.nba_candidates(window, NOW, rows=[self.row()])
        self.assertEqual([r['side'] for r in rows], ['under'])
        self.assertEqual(backstop.nba_candidates(window, NOW, rows=[self.row(hold='Availability: Out')]), [])
        self.assertEqual(len(backstop.nba_candidates(window, NOW, rows=[self.row(hold='Availability update needed')])), 1)
        self.assertEqual(backstop.nba_candidates(window, NOW, rows=[self.row(currentRole={'games': 2, 'medianMinutes': 30})]), [])
        self.assertEqual(backstop.nba_candidates(window, NOW, rows=[self.row(over=2000, under=-5000)]), [])

    def test_spec_is_an_automated_fact_only_review(self):
        row = backstop.nba_candidates({'games': ['NBA-9']}, NOW, rows=[self.row()])[0]
        spec = backstop.nba_spec(row, NOW)
        self.assertEqual(spec['review']['reviewer'], backstop.REVIEWER)
        self.assertTrue(spec['review']['automated'])
        self.assertIn('19 or fewer points in 5 of the last 6 games', spec['review']['why'])
        self.assertIn('DraftKings has the under at -110', spec['review']['why'])


class ClosingReference(unittest.TestCase):
    def kalshi_game(self, gid, minutes, league='NBA'):
        at = NOW + timedelta(minutes=minutes)
        return {'id': gid, 'league': league, 'at': at, 'pregame': True}

    def test_reads_once_inside_the_last_twenty_minutes_and_never_again(self):
        games = [self.kalshi_game('n1', 15), self.kalshi_game('n2', 20)]
        with tempfile.TemporaryDirectory() as conf, \
                patch('kalshi_capture.load_games', return_value=games), \
                patch('kalshi_capture.capture', return_value={'written': 2}) as capture:
            self.assertIsNotNone(backstop.capture_close_if_due(NOW, conf=conf, log=lambda *_: None))
            self.assertIsNone(backstop.capture_close_if_due(NOW + timedelta(minutes=2), conf=conf, log=lambda *_: None))
            self.assertEqual(capture.call_count, 1)
            self.assertTrue(str(capture.call_args.kwargs['root']).endswith('kalshi'))

    def test_waits_until_the_window_is_close(self):
        with tempfile.TemporaryDirectory() as conf, \
                patch('kalshi_capture.load_games', return_value=[self.kalshi_game('n1', 45)]), \
                patch('kalshi_capture.capture') as capture:
            self.assertIsNone(backstop.capture_close_if_due(NOW, conf=conf, log=lambda *_: None))
            capture.assert_not_called()


class RecapCutoff(unittest.TestCase):
    def test_a_missing_recap_stops_holding_plays_at_ten_eastern(self):
        ten = datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc)
        self.assertIsNone(receipts.prior_day_results_hold({}, {}, {}, {'posts': []}, ten))

    def test_the_recap_only_holds_plays_until_quarter_past_seven_from_december_20(self):
        self.assertEqual(receipts.results_first_cutoff(date(2026, 12, 19)), (10, 0))
        self.assertEqual(receipts.results_first_cutoff(date(2026, 12, 20)), (7, 15))
        cutoff = datetime(2026, 12, 20, 12, 15, tzinfo=timezone.utc)
        with patch.object(receipts, 'released_first', side_effect=AssertionError('still checking the recap')):
            self.assertIsNone(receipts.prior_day_results_hold({}, {}, {}, {'posts': []}, cutoff))
            with self.assertRaises(AssertionError):
                receipts.prior_day_results_hold({}, {}, {}, {'posts': []}, cutoff - timedelta(minutes=1))
            # The checklist still reports a stuck recap after it stops holding plays.
            with self.assertRaises(AssertionError):
                receipts.prior_day_results_hold({}, {}, {}, {'posts': []}, cutoff, cutoff=False)

    def test_every_scheduled_recap_is_due_before_the_cutoff(self):
        for offset in range(60):
            day = date(2026, 12, 20) + timedelta(days=offset)
            due = receipts.daily_morning(day).astimezone(receipts.gates.EASTERN)
            self.assertLess((due.hour, due.minute), receipts.results_first_cutoff(day))

    def test_worker_and_route_are_wired(self):
        root = Path(__file__).resolve().parents[1] / 'scripts'
        self.assertIn('backstop.run_if_due(now, log=log, alert=alert)', (root / 'run.py').read_text(encoding='utf-8'))
        import football_reviewed_props
        self.assertIn(backstop.REVIEWER, football_reviewed_props.REVIEWERS)


if __name__ == '__main__':
    unittest.main()
