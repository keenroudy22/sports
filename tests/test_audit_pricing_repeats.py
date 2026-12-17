"""Audit Dec 14 (pricing and player repeats): stale stored quotes, repeated players, stingy-defense overs and
alternates revived from an older capture. In memory only; no network."""
import inspect
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import football_reviewed_props as reviewed
import gates
import pick_check
import run
import stored_ticket

NOW = datetime(2026, 12, 14, 16, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def straight(key, athlete='7', market='rec', **extra):
    return dict({'id': key, 'athleteId': athlete, 'market': market, 'direction': 'over', 'line': 4.5,
                 'gameIds': ['NFL-1'], 'lane': 'best_bet', 'status': 'active',
                 'publishedAt': stamp(NOW - timedelta(hours=1))}, **extra)


def ctx_with(rows, **extra):
    return SimpleNamespace(now=NOW, first=dict(rows), latest={}, risk_external={}, **extra)


class StoredQuoteTime(unittest.TestCase):
    """#2: a reviewed prop's quote time is the capture's own read, and a read past the hold is refused."""

    def test_quote_time_is_the_capture_read_not_the_clock(self):
        old = stamp(NOW - timedelta(hours=28))
        ctx = SimpleNamespace(prop_odds={'NFL-1': {'retrievedAt': old}})
        self.assertEqual(run.quote_time({'athleteId': '7', '_row': {'id': 'reviewed-x'}}, ctx, 'NFL-1', NOW), old)
        board = {'athleteId': '7', '_row': {'observedAt': '2026-12-14T15:30:00Z'}}
        self.assertEqual(run.quote_time(board, ctx, 'NFL-1', NOW), '2026-12-14T15:30:00Z')
        self.assertIsNone(run.quote_time({'athleteId': '7'}, SimpleNamespace(prop_odds={'NFL-1': {'retrievedAt': 'x'}}),
                                         'NFL-1', NOW))

    def test_reviewed_build_refuses_a_capture_older_than_the_hold(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': stamp(NOW + timedelta(hours=5)),
                'home': {'id': '1'}, 'away': {'id': '2'}}
        ctx = SimpleNamespace(now=NOW, games={'NFL-1': game}, names={'7': 'Player Seven'}, player_team={'7': '1'})
        spec = {'gameId': 'NFL-1', 'athleteId': '7', 'player': 'Player Seven', 'market': 'rec', 'line': 4.5,
                'direction': 'over', 'book': 'FanDuel',
                'review': {'reviewer': 'kookn-desk', 'why': 'Seven targets a game over his last four games.',
                           'risk': 'A run-heavy script could cut his targets.', 'role': 'Starting slot receiver.',
                           'sources': []}}

        def priced(read):
            def fake(candidate, ctx_, now, book):
                candidate.update(book=book, line=4.5, odds=-120, quotedAt=read)
                return candidate
            return fake

        with patch.object(reviewed, '_position', return_value='WR'), \
                patch.object(reviewed, '_price_at', side_effect=priced(stamp(NOW - timedelta(hours=28)))):
            pick, held = reviewed.build(spec, ctx, NOW, [], {})
        self.assertIsNone(pick)
        self.assertIn('more than 6 hours ago', held)          # owner, Dec 16: six hours, as stored tickets
        def plus(candidate, ctx_, now, book):      # a later refusal shows the age check let it through
            candidate.update(book=book, line=4.5, odds=120, quotedAt=stamp(NOW - timedelta(hours=5)))
            return candidate
        with patch.object(reviewed, '_position', return_value='WR'), \
                patch.object(reviewed, '_price_at', side_effect=plus), \
                patch.object(reviewed, 'switch_to_better', return_value=None):
            _, held = reviewed.build(spec, ctx, NOW, [], {})
        self.assertIn('Plus-money', held, 'a five-hour-old capture is still current')


class PlayerUsedToday(unittest.TestCase):
    """#3: queued, closed-but-public and ticket rows all use the player; a withdrawn row does not."""

    def test_queued_straight_blocks_another_market_for_that_player(self):
        queued = straight('q', market='rec', _pendingRelease=True)
        ctx = ctx_with({'q': queued})
        self.assertFalse(gates.player_overlap(straight('new', market='recYds'), ctx).ok)
        self.assertTrue(gates.player_overlap(straight('new', athlete='8', market='recYds'), ctx).ok)

    def test_closed_public_straight_still_counts(self):
        closed = straight('c', status='settled', result='loss')
        self.assertFalse(gates.player_overlap(straight('new', market='recYds'), ctx_with({'c': closed})).ok)
        pulled = straight('p', status='expired', entryNote='Pulled before posting: news. Stays in the record.')
        self.assertFalse(gates.player_overlap(straight('new', market='recYds'), ctx_with({'p': pulled})).ok)

    def test_ticket_leg_counts_and_withdrawn_rows_do_not(self):
        ticket = {'id': 't', 'parlayType': 'longshot', 'publishedAt': stamp(NOW - timedelta(hours=2)),
                  'legs': [{'gameId': 'NFL-1', 'athleteId': '7', 'market': 'rec', 'line': 2.5}]}
        self.assertFalse(gates.player_overlap(straight('new'), ctx_with({'t': ticket})).ok)
        self.assertFalse(gates.player_overlap({'id': 'dd', 'legs': [{'gameId': 'NFL-1', 'athleteId': '7'}]},
                                              ctx_with({'s': straight('s')})).ok)
        self.assertTrue(gates.player_overlap(straight('new'), ctx_with({'t': dict(ticket, status='withdrawn')})).ok)
        self.assertTrue(gates.player_overlap(straight('new'), ctx_with({'t': dict(ticket, historicalImport=True)})).ok)
        future = dict(ticket, publishedAt=stamp(NOW + timedelta(hours=1)))
        self.assertTrue(gates.player_overlap(straight('new'), ctx_with({'t': future})).ok)

    def test_external_tickets_count(self):
        ctx = ctx_with({}, )
        ctx.risk_external = {'nba-t': {'id': 'nba-t', 'publishedAt': stamp(NOW - timedelta(hours=1)),
                                       'legs': [{'gameId': 'NFL-1', 'athleteId': '7'}]}}
        self.assertFalse(gates.player_overlap(straight('new'), ctx).ok)


class SameRunSecondMarket(unittest.TestCase):
    """#5: a player admitted earlier in the same pass blocks his other markets before they are added."""

    def test_in_run_admission_blocks_the_second_market(self):
        ctx = ctx_with({})
        first = straight('rec-play', market='rec')
        ctx.first[first['id']] = dict(first, league='NFL', publishedAt=stamp(NOW), kind='props')
        self.assertFalse(gates.player_overlap(straight('yds-play', market='recYds'), ctx).ok)

    def test_final_selection_rechecks_player_exposure(self):
        source = inspect.getsource(run._run)
        best = source.split('for league, candidate in sorted(best_pool', 1)[1].split('hot_days.add(day)', 1)[0]
        self.assertIn('gates.player_overlap(candidate, ctx)', best)
        gut = source.split('for league, candidate, best_refusal in sorted(gut_pool', 1)[1].split('selected_guts.append', 1)[0]
        self.assertIn('gates.player_overlap(candidate, ctx)', gut)
        self.assertIn('gates.player_exposure(pick) == mine', gut)


def ranked_games(teams=16, stat='rec'):
    """Finals in why_facts' shape where team i gives up 50 - i of the stat a game: team 0 the most, the last the least."""
    games = []
    for round_ in range(3):
        for i in range(teams // 2):
            a, b = str(i), str(teams // 2 + (i + round_) % (teams // 2))
            games.append({'kickoff': f'2026-11-0{round_ + 1}T18:00Z', 'season': 2026, 'teams': {a: a, b: b},
                          'players': [{'id': f'p{a}', 'team': a, 'group': '', 'stats': {stat: 50 - int(b)}},
                                      {'id': f'p{b}', 'team': b, 'group': '', 'stats': {stat: 50 - int(a)}}]})
    return games


class StingyDefenseOvers(unittest.TestCase):
    """#4: no player over into one of the 8 stingiest defenses for that stat; unders and unknowns pass."""

    def test_ranking_threshold(self):
        games = ranked_games()
        self.assertIsNone(pick_check.stingy_defense('NFL', '7', 'rec', NOW, games=games))       # 8th of 16
        self.assertEqual(pick_check.stingy_defense('NFL', '8', 'rec', NOW, games=games)['rank'], 9)
        self.assertIn('stingiest', pick_check.stingy_over_refusal('NFL', '15', 'rec', 'over', NOW, games=games))
        self.assertIsNone(pick_check.stingy_over_refusal('NFL', '15', 'rec', 'under', NOW, games=games))
        self.assertIsNone(pick_check.stingy_over_refusal('NFL', '99', 'rec', 'over', NOW, games=games))
        self.assertIsNone(pick_check.stingy_over_refusal('NFL', '15', 'rec', 'over', NOW, games=ranked_games(8)),
                          'too few ranked teams to name eight stingiest')

    def test_reviewed_football_over_is_refused(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'home': {'id': '3'}, 'away': {'id': '15'}}
        ctx = SimpleNamespace(player_team={'7': '3'})
        over = {'athleteId': '7', 'market': 'rec', 'direction': 'over'}
        with patch.object(pick_check, 'league_finals', return_value=ranked_games()):
            self.assertIn('stingiest', reviewed.stingy_refusal(over, game, ctx, NOW))
            self.assertIsNone(reviewed.stingy_refusal(dict(over, direction='under'), game, ctx, NOW))
            self.assertIsNone(reviewed.stingy_refusal(over, game, SimpleNamespace(player_team={'7': '15'}), NOW))
            self.assertIsNone(reviewed.stingy_refusal(over, game, SimpleNamespace(player_team={}), NOW),
                              'unknown team: not blocked')

    def test_stored_ticket_player_over_leg_is_refused(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'home': {'id': '3'}, 'away': {'id': '15'}}
        ctx = SimpleNamespace()
        with patch.object(pick_check, 'league_finals', return_value=ranked_games()):
            self.assertIn('Leg 2:', stored_ticket.stingy_leg_refusal(2, game, '3', 'rec', 'over', ctx, NOW))
            self.assertIsNone(stored_ticket.stingy_leg_refusal(2, game, '3', 'rec', 'under', ctx, NOW))
            self.assertIsNone(stored_ticket.stingy_leg_refusal(2, game, '15', 'rec', 'over', ctx, NOW))
        with patch.object(pick_check, 'league_finals', return_value=[]):
            self.assertIsNone(stored_ticket.stingy_leg_refusal(2, game, '3', 'rec', 'over', ctx, NOW),
                              'no ranking: not blocked')


    def test_automatic_football_lane_refuses_the_over(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'home': {'id': '3'}, 'away': {'id': '15'}}
        ctx = SimpleNamespace(now=NOW, first={}, games={'NFL-1': game}, player_team={'7': '3'}, root=None)
        over = straight('auto-over', publishedAt=None)
        with patch.object(pick_check, 'league_finals', return_value=ranked_games()):
            held = gates.stingy_over(over, ctx)
            self.assertFalse(held.ok)
            self.assertIn('stingiest', held.reason)
            self.assertTrue(gates.stingy_over(dict(over, direction='under'), ctx).ok)
            self.assertTrue(gates.stingy_over(over, SimpleNamespace(**{**ctx.__dict__, 'player_team': {'7': '15'}})).ok)
            self.assertTrue(gates.stingy_over(over, SimpleNamespace(**{**ctx.__dict__, 'player_team': {}})).ok,
                            'unknown team: not blocked')
            posted = SimpleNamespace(**{**ctx.__dict__, 'first': {'auto-over': {'publishedAt': stamp(NOW - timedelta(hours=1))}}})
            self.assertTrue(gates.stingy_over(over, posted).ok, 'a posted play stands')
            self.assertTrue(gates.stingy_over({'id': 'ml', 'marketType': 'moneyline', 'direction': 'over',
                                               'gameIds': ['NFL-1']}, ctx).ok)
        with patch.object(pick_check, 'league_finals', return_value=[]):
            self.assertTrue(gates.stingy_over(over, ctx).ok, 'no ranking: not blocked')
        for kind in ('propLean', 'favorite', 'researched'):
            self.assertIn(gates.stingy_over, gates.RULES[kind])

    def test_reviewed_nba_over_is_refused_at_admission(self):
        import nba_reviewed_props
        play = {'direction': 'over', 'team': '3', 'stat': 'reb',
                'game': {'teams': {'home': {'id': '3'}, 'away': {'id': '15'}}}}
        with patch.object(pick_check, 'league_finals', return_value=ranked_games(stat='reb')) as finals:
            self.assertIn('stingiest', nba_reviewed_props.stingy_refusal(play, NOW))
            self.assertEqual(finals.call_args.args[0], 'NBA')
            self.assertIsNone(nba_reviewed_props.stingy_refusal(dict(play, direction='under'), NOW))
            self.assertIsNone(nba_reviewed_props.stingy_refusal(dict(play, team='15'), NOW))
            self.assertIsNone(nba_reviewed_props.stingy_refusal(dict(play, team='99'), NOW), 'unknown team: not blocked')
        with patch.object(pick_check, 'league_finals', return_value=[]):
            self.assertIsNone(nba_reviewed_props.stingy_refusal(play, NOW), 'no ranking: not blocked')
        check = inspect.getsource(nba_reviewed_props.refusal)
        self.assertIn('if held or send_recheck:', check)                 # a posted play's recheck skips the hold
        self.assertIn('return stingy_refusal(play, now)', check)         # every admission caller, not just the CLI

    def test_desk_tickets_price_their_legs_with_the_hold(self):
        source = inspect.getsource(stored_ticket)
        self.assertEqual(source.count('stingy=True)'), 2)              # fun / Daily Double / lotto, and the Climb
        self.assertIn('stingy=not send_recheck', source)                # admission recheck; a posted ticket stands


class OlderAlternateNotRevived(unittest.TestCase):
    """#7: a player missing from the newest read of a market never revives an older alternate."""

    def capture(self, at, players):
        return {'gameId': 'NFL-1', 'retrievedAt': stamp(at),
                'books': {'draftkings': {'title': 'DraftKings', 'markets': players}}}

    def pick(self, history):
        ctx = SimpleNamespace(now=NOW, prop_odds={'NFL-1': history[-1]}, prop_odds_history={'NFL-1': history})
        return stored_ticket.player_record(ctx, 'NFL-1', 'DraftKings', NOW, 'Player A', 'rec', 2.5, 'over')

    def test_missing_player_keeps_the_newest_read(self):
        older = self.capture(NOW - timedelta(hours=2), {'rec': {
            'Player A': {'line': 4.5, 'over': -110, 'under': -110, 'alternates': [{'line': 2.5, 'over': -250}]},
            'Player B': {'line': 3.5, 'over': -110, 'under': -110}}})
        newer = self.capture(NOW - timedelta(minutes=5), {'rec': {'Player B': {'line': 3.5, 'over': -110, 'under': -110}}})
        record = self.pick([older, newer])
        self.assertIs(record, newer)
        self.assertIsNone(stored_ticket.leg_quote(record, 'DraftKings', 'Player A', 'rec', 2.5, 'over')[0])

    def test_main_line_only_read_still_finds_the_matching_alternate(self):
        older = self.capture(NOW - timedelta(hours=2), {'rec': {
            'Player A': {'line': 4.5, 'over': -110, 'under': -110, 'alternates': [{'line': 2.5, 'over': -250}]}}})
        newer = self.capture(NOW - timedelta(minutes=5), {'rec': {'Player A': {'line': 4.5, 'over': -115, 'under': -105}}})
        self.assertIs(self.pick([older, newer]), older)
        moved = self.capture(NOW - timedelta(minutes=5), {'rec': {'Player A': {'line': 5.5, 'over': -115, 'under': -105}}})
        self.assertIs(self.pick([older, moved]), moved)

    def test_a_read_without_this_market_says_nothing_about_it(self):
        older = self.capture(NOW - timedelta(hours=2), {'rec': {
            'Player A': {'line': 4.5, 'over': -110, 'under': -110, 'alternates': [{'line': 2.5, 'over': -250}]}}})
        other = self.capture(NOW - timedelta(minutes=5), {'recYds': {'Player B': {'line': 40.5, 'over': -110, 'under': -110}}})
        self.assertIs(self.pick([older, other]), older)


if __name__ == '__main__':
    unittest.main()
