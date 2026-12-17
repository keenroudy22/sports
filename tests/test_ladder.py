import json
import os
import sys
import tempfile
import unittest
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gates
import ladder

NOW = datetime(2026, 9, 27, 12, 30, tzinfo=timezone.utc)          # Sunday 8:30 AM ET


def game(gid, away, home, kickoff='2026-09-27T17:00Z', league='NFL'):
    return {'id': gid, 'league': league, 'state': 'pre', 'kickoff': kickoff, 'season': 2026, 'week': 4,
            'source': f'https://www.espn.com/nfl/game/_/gameId/{gid}',
            'away': {'id': f'{gid}a', 'short': away, 'abbreviation': away[:3].upper()},
            'home': {'id': f'{gid}h', 'short': home, 'abbreviation': home[:3].upper()}}


GAMES = {'g1': game('g1', 'Bills', 'Lions'), 'g2': game('g2', 'Jets', 'Rams'),
         'late': game('late', 'Bears', 'Packers', '2026-09-27T13:15Z')}      # 9:15 AM ET: too close to post a rung before


def snapshot(gid):
    return {'gameId': gid, 'league': 'NFL', 'model': 'v2.1', 'publishedAt': '2026-09-27T12:00:00Z',
            'homeWinProb': .89, 'players': {'home': {'players': [
        {'id': f'{gid}p', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5], 'receptions': [5.8, 3.5, 8.1]},
        {'id': f'{gid}q', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5], 'limited': True},
        {'id': f'{gid}r', 'pos': 'WR', 'recYds': [70.0, 40.5, 99.5]}]}, 'away': {'players': []}}}


def ctx(first=None, latest=None, prop_odds=None, injuries=None):
    names, appearances = {}, defaultdict(int)
    for gid in ('g1', 'g2'):
        names.update({f'{gid}p': f'Player {gid.upper()}', f'{gid}q': f'Hurt {gid.upper()}', f'{gid}r': f'Rookie {gid.upper()}'})
        appearances.update({f'{gid}p': 5, f'{gid}q': 5})               # the rookies have no games: unsettled
    policy = {'ladderSegments': {
        'NFL/recYds/DraftKings': {'open': True, 'graded': 180, 'hitRate': .86},
        'NFL/passYds/DraftKings': {'open': True, 'graded': 180, 'hitRate': .86},
        'NFL/passYds/FanDuel': {'open': True, 'graded': 180, 'hitRate': .86},
        'CFB/recYds/DraftKings': {'open': True, 'graded': 180, 'hitRate': .86},
        'NFL/spread/FanDuel': {'open': True, 'graded': 180, 'hitRate': .84},
        'CFB/spread/FanDuel': {'open': True, 'graded': 180, 'hitRate': .84},
    }}
    # Keep legacy dated replay fixtures, and provide exact current side/book/band evidence.
    for key, row in list(policy['ladderSegments'].items()):
        league, market, book = key.split('/')
        row.update(schemaVersion=2, scope='alternate-offers', checkedAt='2026-10-22T10:40:00Z',
                   priceNeeded=.70, last100AbovePrice=.02)
        for side in ('home','away') if market == 'spread' else ('over','under'):
            for band in range(150,950,50):
                policy['ladderSegments'][f'{league}/{market}/{side}/{book}/{band}-{band+49}']=row
    return SimpleNamespace(now=NOW, snapshot=lambda gid: snapshot(gid) if gid in ('g1', 'g2') else None, names=names,
                           appearances=appearances, established=set(), injuries=injuries or {}, first=first or {},
                           latest=latest or {}, policy=policy, passers={}, root=Path('/tmp'),
                           prop_odds=prop_odds if prop_odds is not None else {g: record(g) for g in ('g1', 'g2')})


def record(gid, price=-450, retrieved='2026-09-27T12:10:00Z'):
    ladder_rungs = [{'line': 39.5, 'over': price},        # 91% on our numbers against 75%: the leg
                    {'line': 29.5, 'over': -150},          # out of order below it: another market's rung
                    {'line': 24.5, 'over': -900},          # never reached: the walk stopped at 29.5
                    {'line': 89.5, 'over': 250}]           # a long shot on our numbers
    quote = lambda: {'line': 64.5, 'over': -115, 'under': -105, 'alternates': [dict(r) for r in ladder_rungs]}
    return {'gameId': gid, 'retrievedAt': retrieved, 'books': {'draftkings': {'markets': {'recYds': {
        f'Player {gid.upper()}': quote(), f'Hurt {gid.upper()}': quote(), f'Rookie {gid.upper()}': quote(),
        'Somebody Else': quote()}}}, 'betmgm': {'markets': {'recYds': {f'Player {gid.upper()}': quote()}}}}}


def rung(key, published, step, stake, payout, result=None, run=1, ladder_info=None, **over):
    info = {'run': run, 'step': step, 'stake': stake, 'payout': payout, 'start': 50, 'goal': 1000}
    info.update(ladder_info or {})
    pick = {'id': key, 'parlayType': 'ladder', 'publishedAt': published, 'status': 'active', 'odds': 100, 'book': 'FanDuel',
            'ladder': info,
            'legs': [{'title': 'A 40+ receiving yards'}, {'title': 'B 50+ rushing yards'}]}
    latest = dict(pick, **over)
    if result:
        latest.update(result=result, status='settled', settledAt=published)
    return pick, latest


def book_of(*rungs):
    first, latest = {}, {}
    for pick, recent in rungs:
        first[pick['id']], latest[pick['id']] = pick, recent
    return first, latest


class StateTests(unittest.TestCase):
    def test_full_rollover_cent_accounting_and_neutral_grades(self):
        first, latest = book_of(
            rung('a', '2026-11-17T12:30:00Z', 1, 50, 75, 'loss'),
            rung('b', '2026-11-18T12:30:00Z', 1, 50, 75, 'loss', run=2),
            rung('c', '2026-11-19T12:30:00Z', 1, 50, 75, 'loss', run=3),
            rung('d', '2026-11-20T12:30:00Z', 1, 50, 75, 'loss', run=4),
            rung('e', '2026-11-21T12:30:00Z', 1, 50, 72.73, 'win', run=5,
                 ladder_info={'fullRollover': True}),
            rung('f', '2026-11-22T12:30:00Z', 2, 72.73, 105.79, 'push', run=5,
                 ladder_info={'fullRollover': True}),
            rung('g', '2026-11-23T12:30:00Z', 2, 72.73, 105.79, 'void', run=5,
                 ladder_info={'fullRollover': True}))
        where = ladder.state(first, latest, ladder.FULL_ROLLOVER_FROM)
        self.assertEqual((where['run'], where['step'], where['stake'], where['banked']), (5, 2, 72.73, 0))
        self.assertEqual((where['accounting']['returned'], where['accounting']['net']), (218.19, -177.27))
        amount = 50
        for _ in range(8):
            amount = ladder.payout(amount, -220, full=True)
        self.assertEqual(amount, 1001.91)

    def test_a_win_banks_twenty_rides_eighty_and_a_loss_cannot_take_the_bank(self):
        first, latest = book_of(rung('r1', '2026-09-27T12:30:00Z', 1, 50, 96, 'win'),
                                rung('r2', '2026-09-28T12:30:00Z', 2, 77, 150, 'loss'),
                                rung('r4', '2026-10-03T12:30:00Z', 1, 50, 97, run=2))
        where = ladder.state(first, latest)
        self.assertEqual((where['run'], where['step'], where['stake']), (2, 1, 50))
        self.assertEqual((where['banked'], where['saved']), (0, 19))
        self.assertEqual(where['open']['id'], 'r4')
        self.assertEqual([h['id'] for h in where['history']], ['r1', 'r2'])
        self.assertEqual((where['history'][0]['bankedAfter'], where['history'][0]['nextStake']), (19, 77))
        self.assertEqual(where['accounting'], {'wagered': 127, 'returned': 96, 'net': -31, 'atRisk': 50,
                                               'wins': 1, 'losses': 1, 'pushes': 0, 'voids': 0})
        self.assertEqual([h['ladderTotal']['net'] for h in where['history']], [46, -31])

    def test_the_goal_finishes_a_climb_and_a_push_keeps_the_stake(self):
        first, latest = book_of(rung('a', '2026-09-27T12:30:00Z', 5, 675, 850, 'win',
                                            ladder_info={'banked': 150, 'bankThisWin': 170, 'bankedAfter': 320,
                                                         'nextStake': 680, 'totalAfter': 1000}),
                                rung('b', '2026-09-28T12:30:00Z', 1, 50, 98, 'push', run=2))
        where = ladder.state(first, latest)
        self.assertEqual(where['climbs'], [{'run': 1, 'steps': 5, 'final': 1000, 'banked': 320, 'id': 'a'}])
        self.assertEqual((where['run'], where['step'], where['stake'], where['open']), (2, 1, 50, None))
        self.assertEqual(where['accounting'], {'wagered': 725, 'returned': 900, 'net': 175, 'atRisk': 0,
                                               'wins': 1, 'losses': 0, 'pushes': 1, 'voids': 0})

    def test_a_rung_pulled_before_its_post_counts_once_graded_and_blocks_while_ungraded(self):
        note = 'Closed to new entries at 8:46 AM ET, before its post went out: soft news'
        first, latest = book_of(rung('pulled', '2026-09-27T10:45:06Z', 1, 50, 94, 'win', entryNote=note))
        where = ladder.state(first, latest)
        self.assertEqual((where['step'], where['stake'], where['banked'], where['saved'], [h['id'] for h in where['history']]),
                         (2, 75, 19, 19, ['pulled']))
        first, latest = book_of(rung('waiting', '2026-09-28T10:45:06Z', 2, 75, 146, entryNote=note, status='expired'))
        where = ladder.state(first, latest)
        self.assertEqual(where['open']['id'], 'waiting', 'a pulled rung still waits for its result')

    def test_payout_is_whole_dollars(self):
        self.assertEqual(ladder.payout(50, -108), 96)
        self.assertEqual(ladder.payout(96, 125), 216)
        self.assertEqual(ladder.split_return(94), (19, 75))
        self.assertEqual(ladder.split_return(89), (18, 71))

    def test_saved_through_reconstructs_a_legacy_win_without_bank_fields(self):
        first, latest = book_of(rung('legacy', '2026-09-27T12:30:00Z', 1, 50, 94, 'win'),
                                rung('current', '2026-10-03T12:30:00Z', 1, 50, 114, 'win', run=2,
                                     ladder_info={'banked': 0, 'bankedAfter': 23}))
        self.assertEqual(ladder.saved_through(first, latest, 'legacy'), 19)
        self.assertEqual(ladder.saved_through(first, latest, 'current'), 42)


class LegTests(unittest.TestCase):
    def test_only_the_main_lines_own_ladder_at_a_sane_price_for_a_settled_healthy_player(self):
        legs = ladder.legs_for_game(GAMES['g1'], record('g1'), ctx(), NOW)
        self.assertEqual([(l['title'], l['odds'], l['book']) for l in legs], [('Player G1 40+ receiving yards', -450, 'DraftKings')])
        leg = legs[0]
        self.assertEqual((leg['athleteId'], leg['market'], leg['direction'], leg['line']), ('g1p', 'recYds', 'over', 39.5))
        self.assertTrue(leg['alternate'], 'the selected rung is distinct from the market main line')
        self.assertTrue(ladder.MIN_GAP <= leg['chance'] - leg['implied'] <= ladder.MAX_GAP)

    def test_three_game_role_and_three_start_quarterback_are_not_ladder_certainty(self):
        world = ctx()
        world.appearances['g1p'] = 3
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], record('g1'), world, NOW), [])

        passing = snapshot('g1')
        passing['players']['home']['players'][0] = {
            'id': 'g1p', 'pos': 'QB', 'passYds': [220.0, 150.0, 290.0]}
        quote = {'line': 170.5, 'over': -115, 'under': -105,
                 'alternates': [{'line': 124.5, 'over': -440}]}
        prices = {'gameId': 'g1', 'retrievedAt': '2026-09-27T12:10:00Z',
                  'books': {'fanduel': {'markets': {'passYds': {'Player G1': quote}}}}}
        world.appearances['g1p'] = 5
        world.passers = {gates.team_key('NFL', 'g1h'): ['g1p', 'g1p', 'g1p']}
        old_snapshot = world.snapshot
        world.snapshot = lambda gid: passing if gid == 'g1' else old_snapshot(gid)
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], prices, world, NOW), [])
        world.passers[gates.team_key('NFL', 'g1h')] = ['g1p'] * 5
        legs = ladder.legs_for_game(GAMES['g1'], prices, world, NOW)
        self.assertEqual([leg['title'] for leg in legs], ['Player G1 125+ passing yards'])
        self.assertLess(legs[0]['chance'], legs[0]['rawChance'], 'public/ranking chance is anchored to the market')

    def test_a_listed_player_a_stale_capture_and_a_book_far_off_our_number_are_left_off(self):
        listed = ctx(injuries={'NFL-g1h': {'g1p': {'status': 'Questionable'}}})
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], record('g1'), listed, NOW), [])
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], record('g1', retrieved='2026-09-26T20:00:00Z'), ctx(), NOW), [])
        confirmed = ladder.legs_for_game(GAMES['g1'], record('g1', retrieved='2026-09-26T20:00:00Z'), ctx(), NOW,
                                         {'g1': '2026-09-27T12:05:00Z'})
        self.assertEqual([l['observedAt'] for l in confirmed], ['2026-09-27T12:05:00Z'],
                         'unchanged since last night but read again this morning: the prices are this morning\'s')
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], record('g1', retrieved='2026-09-26T20:00:00Z'), ctx(), NOW,
                                              {'g1': '2026-09-27T13:05:00Z'}), [], 'a reading after now does not count')
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], record('g1', price=-180), ctx(), NOW), [],
                         '91% against 64% is a gap no book leaves on an easy line: a data or role problem')
        self.assertEqual(ladder.legs_for_game(GAMES['g1'], record('g1', price=-1000), ctx(), NOW), [],
                         'a price so short it barely moves the climb is left off')


class BuildTests(unittest.TestCase):
    def test_v3_has_a_kill_switch(self):
        old = os.environ.get('KEENROUDY_CLIMB_V3')
        os.environ['KEENROUDY_CLIMB_V3'] = '0'
        try:
            self.assertEqual(ladder.candidate(ctx(), GAMES, NOW), (None, 'Climb v3 is switched off'))
        finally:
            if old is None:
                os.environ.pop('KEENROUDY_CLIMB_V3', None)
            else:
                os.environ['KEENROUDY_CLIMB_V3'] = old

    def test_v3_uses_market_cap_for_moneylines_and_proven_hit_rate_for_other_legs(self):
        self.assertAlmostEqual(ladder.used_chance(.90, .78, moneyline=True), .84)
        self.assertAlmostEqual(ladder.used_chance(.90, .78, .82), .82)
        self.assertIsNone(ladder.used_chance(.90, .78), 'an unproven non-moneyline segment stays out')

    def test_ticket_needs_positive_joint_edge(self):
        leg = {'id': 'thin', 'title': 'Thin leg', 'gameId': 'g1', 'book': 'DraftKings',
               'odds': -175, 'chance': .60, 'kickoff': GAMES['g1']['kickoff'],
               'observedAt': '2026-09-27T12:10:00Z'}
        ticket, reason = ladder.build([leg], NOW)
        self.assertIsNone(ticket)
        self.assertIn('supported legs', reason)

    def test_two_games_one_book_make_a_favored_ticket(self):
        legs = [leg for gid in ('g1', 'g2') for leg in ladder.legs_for_game(GAMES[gid], record(gid), ctx(), NOW)]
        ticket, reason = ladder.build(legs, NOW)
        self.assertIsNone(reason)
        self.assertEqual((ticket['book'], ticket['odds'], sorted(ticket['gameIds'])), ('DraftKings', -202, ['g1', 'g2']))
        self.assertTrue(ladder.LEGACY_TARGET[0] <= ticket['odds'] <= ladder.LEGACY_TARGET[1])
        none, why = ladder.build(legs[:1], NOW)
        self.assertIsNone(none)
        self.assertIn('one to three supported legs', why)

    def test_historical_replay_retains_old_single_leg_shape(self):
        leg = {'id': 'one', 'title': 'Patriots moneyline', 'gameId': 'g1', 'book': 'DraftKings',
               'odds': -175, 'chance': .68, 'kickoff': GAMES['g1']['kickoff'],
               'observedAt': '2026-09-27T12:10:00Z'}
        ticket, reason = ladder.build([leg], NOW)
        self.assertIsNone(reason)
        self.assertEqual((ticket['odds'], len(ticket['legs']), ticket['gameIds']), (-175, 1, ['g1']))

    def test_best_ticket_is_ranked_across_leagues_not_first_league(self):
        games = {'g1': dict(GAMES['g1'], league='NFL'), 'g2': dict(GAMES['g2'], league='CFB')}
        for preferred in ('NFL', 'CFB'):
            def supported(game, *args):
                return [{'id': game['id'], 'title': game['id'] + ' moneyline', 'gameId': game['id'],
                         'book': 'DraftKings', 'odds': -175, 'chance': .80 if game['league']==preferred else .70,
                         'kickoff': game['kickoff'], 'observedAt': '2026-09-27T12:10:00Z'}]
            with patch.object(ladder, 'moneyline_legs', side_effect=supported), patch.object(ladder, 'legs_for_game', return_value=[]):
                pick, reason = ladder.candidate(ctx(), games, NOW)
            self.assertIsNone(reason)
            self.assertEqual(pick['_league'], preferred)
            self.assertEqual(pick['gameIds'], ['g1' if preferred == 'NFL' else 'g2'])

    def test_standalone_monday_nfl_game_can_supply_single_leg(self):
        now = datetime(2026, 9, 28, 12, 30, tzinfo=timezone.utc)
        games = {'g1': dict(GAMES['g1'], kickoff='2026-09-29T00:15Z')}
        leg = {'id':'solo','title':'NFL moneyline','gameId':'g1','book':'DraftKings','odds':-175,
               'chance':.75,'kickoff':games['g1']['kickoff'],'observedAt':'2026-09-28T12:10:00Z'}
        with patch.object(ladder, 'moneyline_legs', return_value=[leg]), patch.object(ladder, 'legs_for_game', return_value=[]):
            pick, reason = ladder.candidate(ctx(), games, now)
        self.assertIsNone(reason)
        self.assertEqual(pick['gameIds'], ['g1'])

    def test_standalone_thursday_nfl_game_can_supply_player_prop(self):
        now = datetime(2026, 10, 1, 12, 30, tzinfo=timezone.utc)
        games = {'g1': dict(GAMES['g1'], kickoff='2026-10-02T00:15Z')}
        leg = {'id':'solo-prop','title':'Quarterback 175+ passing yards','gameId':'g1',
               'book':'DraftKings','odds':-175,'chance':.75,'marketType':'player_prop',
               'athleteId':'solo','kickoff':games['g1']['kickoff'],'observedAt':'2026-10-01T12:10:00Z'}
        with patch.object(ladder, 'moneyline_legs', return_value=[]), patch.object(ladder, 'legs_for_game', return_value=[leg]):
            pick, reason = ladder.candidate(ctx(), games, now)
        self.assertIsNone(reason)
        self.assertEqual(pick['legs'][0]['marketType'], 'player_prop')
        self.assertEqual(pick['gameIds'], ['g1'])

    def test_saturday_replay_can_use_two_exact_main_moneylines(self):
        games = {gid: dict(GAMES[gid], league='CFB', market={
            'provider': 'DraftKings', 'homeML': '-450', 'awayML': '+350'},
            marketRetrievedAt='2026-09-27T12:10:00Z') for gid in ('g1', 'g2')}
        world = ctx(prop_odds={})
        pick, reason = ladder.candidate(world, games, NOW)
        self.assertIsNone(reason)
        self.assertEqual((pick['book'], pick['odds'], len(pick['legs'])), ('DraftKings', -202, 2))
        self.assertEqual([leg['marketType'] for leg in pick['legs']], ['moneyline', 'moneyline'])
        self.assertTrue(all(leg['fairChance'] < leg['rawChance'] for leg in pick['legs']))

    def test_espn_spaced_book_names_keep_exact_moneyline_legs(self):
        for provider, expected in (('Draft Kings', 'DraftKings'), ('Fan Duel', 'FanDuel')):
            game_row = dict(GAMES['g1'], market={'provider': provider, 'homeML': '-450', 'awayML': '+350'},
                            marketRetrievedAt='2026-09-27T12:10:00Z')
            legs = ladder.moneyline_legs(game_row, ctx(), NOW)
            self.assertTrue(legs, provider)
            self.assertEqual({leg['book'] for leg in legs}, {expected})

    def test_a_rung_may_mix_early_and_night_games_on_the_same_day(self):
        games = {
            'early-one': game('early-one', 'Bills', 'Lions', '2026-09-27T17:00Z'),
            'early-two': game('early-two', 'Jets', 'Rams', '2026-09-27T17:25Z'),
            'night': game('night', 'Ravens', 'Falcons', '2026-09-28T00:20Z'),
        }
        legs = [
            {'id': 'early', 'title': 'Early 1+', 'gameId': 'early-one', 'book': 'FanDuel', 'odds': -400,
             'chance': .84, 'kickoff': games['early-one']['kickoff'], 'observedAt': '2026-09-27T12:10:00Z'},
            {'id': 'night', 'title': 'Night 1+', 'gameId': 'night', 'book': 'FanDuel', 'odds': -600,
             'chance': .88, 'kickoff': games['night']['kickoff'], 'observedAt': '2026-09-27T12:10:00Z'},
        ]
        windows = ladder.kickoff_windows(games.values())
        self.assertEqual([[g['id'] for g in window] for window in windows],
                         [['early-one', 'early-two', 'night']])
        self.assertIsNotNone(ladder.build(legs, NOW)[0], 'the game-day pool may pair eligible early and night legs')

    def test_an_815_pm_monday_game_stays_on_mondays_eastern_climb_pool(self):
        monday_morning = datetime(2026, 10, 12, 10, 45, tzinfo=timezone.utc)  # 6:45 AM ET
        mnf = game('mnf', 'Bills', 'Rams', '2026-10-13T00:15Z')              # 8:15 PM ET Monday
        self.assertEqual([row['id'] for row in ladder.todays_games({'mnf': mnf}, monday_morning, 'NFL')],
                         ['mnf'])

    def test_candidate_uses_the_whole_day_then_waits_for_settlement(self):
        games = dict(GAMES)
        games['night'] = game('night', 'Ravens', 'Falcons', '2026-09-28T00:20Z')
        world = ctx()
        original_legs = ladder.legs_for_game
        def fake_legs(game_row, *args, **kwargs):
            price = -175 if game_row['id'] == 'night' else -450
            return [{'id': f"leg-{game_row['id']}", 'title': f"{game_row['id']} safe line",
                     'gameId': game_row['id'], 'book': 'DraftKings', 'odds': price, 'chance': .86,
                     'kickoff': game_row['kickoff'], 'observedAt': '2026-09-27T12:10:00Z'}]
        ladder.legs_for_game = fake_legs
        try:
            pick, reason = ladder.candidate(world, games, NOW)
            self.assertIsNone(reason)
            self.assertIn('night', pick['gameIds'])
            first, latest = book_of(rung(pick['id'], '2026-09-27T12:30:00Z', 1, 50, 72, 'win'))
            later_now = datetime(2026, 9, 27, 22, 0, tzinfo=timezone.utc)
            later_world = ctx(first, latest)
            later_world.now = later_now
            later_world.snapshot = lambda gid: snapshot('g1') if gid == 'night' else None
            later_world.prop_odds = {'night': record('night', price=-175, retrieved='2026-09-27T21:55:00Z')}
            later, why = ladder.candidate(later_world, games, later_now)
            self.assertIsNone(why)
            self.assertEqual(later['gameIds'], ['night'])
            self.assertIn('-c1s2-', later['id'])
        finally:
            ladder.legs_for_game = original_legs

    def test_the_rung_carries_the_climb_and_waits_while_one_is_open(self):
        pick, reason = ladder.candidate(ctx(), GAMES, NOW)
        self.assertIsNone(reason)
        self.assertEqual(pick['id'], 'NFL-2026-W4-ladder-0927-c1s1-dk')
        self.assertEqual((pick['parlayType'], pick['odds'], pick['book']), ('ladder', -202, 'DraftKings'))
        self.assertEqual(pick['ladder'], {'run': 1, 'step': 1, 'stake': 50, 'payout': 75, 'banked': 0,
                                          'bankThisWin': 15, 'bankedAfter': 15, 'nextStake': 60, 'totalAfter': 75,
                                          'bankPercent': 20, 'ridePercent': 80, 'start': 50, 'goal': 1000})
        self.assertEqual(pick['expiresAt'], '2026-09-27T14:10:00Z', 'two hours after the captured quote')
        self.assertIn('https://sharpapi.io/', pick['sources'])
        first, latest = book_of(rung('open', '2026-09-26T12:30:00Z', 1, 50, 96))
        none, why = ladder.candidate(ctx(first, latest), GAMES, NOW)
        self.assertIsNone(none)
        self.assertIn('still open', why)
        self.assertIn('0 games left today', ladder.candidate(ctx(), {'late': GAMES['late']}, NOW)[1])

    def test_dark_rung_names_zero_supported_legs_and_up_to_three_near_misses(self):
        none, reason = ladder.build([])
        self.assertIsNone(none)
        self.assertIn('zero supported legs', reason)
        legs = [
            {'title': f'Leg {i}', 'gameId': f'g{i}', 'book': 'FanDuel', 'odds': odds,
             'chance': chance, 'kickoff': '2026-09-27T17:00Z', 'observedAt': '2026-09-27T12:10:00Z'}
            for i, (odds, chance) in enumerate(((-260, .76), (-250, .75), (-240, .74), (-230, .72)), 1)
        ]
        misses = ladder.near_misses(legs, now=NOW)
        self.assertLessEqual(len(misses), 3)
        self.assertTrue(misses)
        self.assertTrue(all(row['odds'] < ladder.LEGACY_TARGET[0] or row['odds'] > ladder.LEGACY_TARGET[1] for row in misses))

    def test_college_legs_wait_for_college_calibration(self):
        college = {gid: dict(g, league='CFB') for gid, g in GAMES.items()}
        none, why = ladder.candidate(ctx(), college, NOW)
        self.assertIsNone(none)
        self.assertIn('CFB: player alternates wait for their own calibration', why)
        calibrated = ctx()
        calibrated.policy['calibration'] = {'CFB/prop': {'k': 0.4, 'n': 320}}
        pick, _ = ladder.candidate(calibrated, college, NOW)
        self.assertEqual(pick['id'][:4], 'CFB-')

    def test_manual_game_alternates_need_model_support_and_make_the_faster_rung(self):
        games = {gid: dict(g, league='CFB') for gid, g in GAMES.items() if gid in ('g1', 'g2')}
        spec = {'book': 'FanDuel', 'quotedAt': '2026-09-27T12:20:00Z',
                'source': 'https://sportsbook.fanduel.com/', 'legs': [
                    {'gameId': 'g1', 'marketType': 'spread', 'direction': 'home', 'line': -1.5, 'odds': -450},
                    {'gameId': 'g2', 'marketType': 'spread', 'direction': 'home', 'line': -4.5, 'odds': -450},
                ]}
        original = ladder.pricing.price
        ladder.pricing.price = lambda *a, **k: {'rawChance': .86, 'breakEven': .8, 'projection': -1.0}
        try:
            pick, reason = ladder.manual_candidate(ctx(), games, NOW, spec)
            self.assertIsNone(reason)
            self.assertEqual((pick['odds'], pick['quoteType'], pick['priceEstimated']), (-202, 'sportsbook', False))
            self.assertEqual([l['title'] for l in pick['legs']], ['Lions -1.5', 'Rams -4.5'])
            self.assertNotIn(ladder.SOURCE, pick['sources'], 'a person-verified sportsbook quote is not SharpAPI data')
            self.assertEqual((pick['ladder']['stake'], pick['ladder']['payout'], pick['ladder']['bankThisWin'],
                              pick['ladder']['nextStake']), (50, 75, 15, 60))
            ladder.pricing.price = lambda *a, **k: {'rawChance': .60, 'breakEven': .8, 'projection': -1.0}
            none, why = ladder.manual_candidate(ctx(), games, NOW, spec)
            self.assertIsNone(none)
            self.assertIn('raw model only gives', why)
        finally:
            ladder.pricing.price = original

    def test_morning_rung_quote_survives_until_discord_release(self):
        """A 7:30 ET capture remains fresh for the 9:15 Discord handoff."""
        games = {gid: dict(g, league='CFB') for gid, g in GAMES.items() if gid in ('g1', 'g2')}
        spec = {'book': 'FanDuel', 'quotedAt': '2026-09-27T11:30:00Z',
                'source': 'https://sportsbook.fanduel.com/', 'legs': [
                    {'gameId': 'g1', 'marketType': 'spread', 'direction': 'home', 'line': -1.5, 'odds': -450},
                    {'gameId': 'g2', 'marketType': 'spread', 'direction': 'home', 'line': -4.5, 'odds': -450},
                ]}
        original = ladder.pricing.price
        ladder.pricing.price = lambda *a, **k: {'rawChance': .86, 'breakEven': .8, 'projection': -1.0}
        try:
            pick, reason = ladder.manual_candidate(ctx(), games, NOW, spec)
            self.assertIsNone(reason)
            self.assertEqual(pick['expiresAt'], '2026-09-27T13:30:00Z')
            self.assertLess(datetime(2026, 9, 27, 13, 15, tzinfo=timezone.utc),
                            gates.when(pick['expiresAt']))
        finally:
            ladder.pricing.price = original

    def test_late_morning_rung_expires_at_the_next_desk_run(self):
        """A fresh late-morning quote must carry the same next-run expiry that the gate enforces."""
        now = datetime(2026, 10, 17, 15, 15, tzinfo=timezone.utc)  # Saturday 11:15 AM ET
        games = {'g1': game('g1', 'Arizona State', 'Texas Tech', '2026-10-17T19:30Z', league='CFB'),
                 'g2': game('g2', 'Oklahoma State', 'Houston', '2026-10-17T23:30Z', league='CFB')}
        ticket = {'book': 'DraftKings', 'legs': [
                      {'title': 'Texas Tech moneyline', 'gameId': 'g1', 'odds': -700, 'chance': .90,
                       'implied': .875, 'kickoff': games['g1']['kickoff']},
                      {'title': 'Houston moneyline', 'gameId': 'g2', 'odds': -192, 'chance': .69,
                       'implied': .658, 'kickoff': games['g2']['kickoff']}],
                  'odds': -135, 'gameIds': ['g1', 'g2'], 'quotedAt': '2026-10-17T15:10:00Z',
                  'firstKickoff': games['g1']['kickoff'], 'priceEstimated': True, 'sources': []}
        pick = ladder.ticket_pick(ticket, 'CFB', ladder.state({}, {}), now, games)
        self.assertEqual(pick['expiresAt'], '2026-10-17T15:45:00Z')
        world = ctx()
        world.now, world.games = now, games
        self.assertTrue(gates.expiry_ok(pick, world).ok, gates.expiry_ok(pick, world).reason)

    def test_nba_game_source_dict_does_not_break_a_course(self):
        """Dec 8: NBA slate games store source as {'name', 'url'}; the Tasting Menu crashed on it."""
        now = datetime(2026, 10, 17, 15, 15, tzinfo=timezone.utc)
        games = {'g1': game('g1', 'Arizona State', 'Texas Tech', '2026-10-17T19:30Z', league='CFB'),
                 'g2': game('g2', 'Oklahoma State', 'Houston', '2026-10-17T23:30Z', league='CFB')}
        games['g1']['source'] = {'name': 'ESPN', 'url': 'https://www.espn.com/nba/game/_/gameId/1'}
        games['g2']['source'] = 'https://www.espn.com/nba/game/_/gameId/2'
        ticket = {'book': 'DraftKings', 'legs': [
                      {'title': 'Texas Tech moneyline', 'gameId': 'g1', 'odds': -700, 'chance': .90,
                       'implied': .875, 'kickoff': games['g1']['kickoff']},
                      {'title': 'Houston moneyline', 'gameId': 'g2', 'odds': -192, 'chance': .69,
                       'implied': .658, 'kickoff': games['g2']['kickoff']}],
                  'odds': -135, 'gameIds': ['g1', 'g2'], 'quotedAt': '2026-10-17T15:10:00Z',
                  'firstKickoff': games['g1']['kickoff'], 'priceEstimated': True, 'sources': []}
        pick = ladder.ticket_pick(ticket, 'CFB', ladder.state({}, {}), now, games)
        self.assertIn('https://www.espn.com/nba/game/_/gameId/1', json.dumps(pick))
        self.assertIn('https://www.espn.com/nba/game/_/gameId/2', json.dumps(pick))

    def test_manual_rung_can_mix_early_and_night_games_at_one_book(self):
        games = {'g1': dict(GAMES['g1'], league='NFL'),
                 'g2': game('g2', 'Ravens', 'Falcons', '2026-09-28T00:20Z')}
        spec = {'book': 'FanDuel', 'quotedAt': '2026-09-27T12:20:00Z',
                'source': 'https://sportsbook.fanduel.com/', 'legs': [
                    {'gameId': 'g1', 'marketType': 'spread', 'direction': 'home', 'line': -1.5, 'odds': -450},
                    {'gameId': 'g2', 'marketType': 'spread', 'direction': 'home', 'line': -1.5, 'odds': -450},
                ]}
        original = ladder.pricing.price
        ladder.pricing.price = lambda *a, **k: {'rawChance': .86, 'breakEven': .8, 'projection': -1.0}
        try:
            pick, reason = ladder.manual_candidate(ctx(), games, NOW, spec)
            self.assertIsNone(reason)
            self.assertEqual(pick['gameIds'], ['g1', 'g2'])
        finally:
            ladder.pricing.price = original


class GateTests(unittest.TestCase):
    def test_private_shadow_records_candidate_math_and_blocking_rule(self):
        with tempfile.TemporaryDirectory() as folder:
            world = ctx()
            world.root = Path(folder)
            ticket, reason = ladder.candidate(world, GAMES, NOW)
            path = Path(folder) / 'work' / ladder.SHADOW_NAME
            ladder.record_shadow(world, NOW, ticket=ticket, blocked=reason, path=path)
            row = json.loads(path.read_text(encoding='utf-8').splitlines()[0])
            self.assertEqual(row['ticket']['odds'], -202)
            self.assertGreater(row['ticket']['edge'], 0)
            self.assertIsNone(row['result'])

    def test_one_rung_open_at_a_time_and_another_may_follow_after_settlement(self):
        pick, _ = ladder.candidate(ctx(), GAMES, NOW)
        self.assertEqual(gates.kind_of(pick), 'ladder')
        view = lambda first, latest: SimpleNamespace(first=first, latest=latest, now=NOW)
        self.assertTrue(gates.ladder_one_rung(pick, view({}, {})).ok)
        first, latest = book_of(rung('open', '2026-09-26T12:30:00Z', 1, 50, 96))
        self.assertIn('still open', gates.ladder_one_rung(pick, view(first, latest)).reason)
        first, latest = book_of(rung('today', '2026-09-27T11:00:00Z', 1, 50, 96, 'win'))
        self.assertTrue(gates.ladder_one_rung(pick, view(first, latest)).ok,
                        'after settlement a later scan may publish the next qualifying rung')
        first, latest = book_of(rung('pulled', '2026-09-27T11:00:00Z', 1, 50, 96,
                                     entryNote='Closed before its post went out: injury', status='expired'),
                                rung('yesterday', '2026-09-26T11:00:00Z', 1, 50, 96, 'loss'))
        self.assertIn('still open', gates.ladder_one_rung(pick, view(first, latest)).reason,
                      'an ungraded pulled rung blocks the next one')

    def test_a_graded_pulled_rung_advances_instead_of_being_replaced(self):
        first_pick, _ = ladder.candidate(ctx(), GAMES, NOW)
        pulled, recent = rung(first_pick['id'], '2026-09-27T10:45:06Z', 1, 50, 94, 'win',
                              entryNote='Closed before its post went out: injury')
        world = ctx()
        world.first[pulled['id']], world.latest[pulled['id']] = pulled, recent
        next_pick, _ = ladder.candidate(world, GAMES, NOW)
        self.assertNotEqual(next_pick['id'], first_pick['id'])
        self.assertIn('-c1s2-', next_pick['id'], 'the original rung counted and the climb advanced to step 2')


if __name__ == '__main__':
    unittest.main()


class ChristmasTastingMenuTests(unittest.TestCase):
    """Owner, Dec 7: a public challenge from $50 to what we can reach by Christmas. Run 6 aims at $500."""

    def test_earlier_runs_keep_their_goal_and_christmas_runs_aim_at_500(self):
        # Run 7 is Low & Slow (owner, Dec 11), which aims at $1,000 from its first hour.
        self.assertEqual([ladder.goal_for(run) for run in (1, 5, 6, 7)], [1000, 1000, 500, 1000])
        self.assertIsNone(ladder.course(5, 1))
        self.assertEqual([ladder.course(6, step) for step in (1, 2, 6, 7, 9)],
                         ['Amuse-bouche', 'Soup', 'Cheese', 'Seconds', 'Seconds'])
        self.assertEqual(ladder.course(6, 6, 350, 517), 'Dessert')
        # Owner, Dec 7: "if we hit 500 we keep going to 1000".
        self.assertEqual([ladder.course(6, 7, 517, 763, 0), ladder.course(6, 8, 763, 990, 1),
                          ladder.course(6, 9, 990, 1400, 2)], ['Coffee', 'Petit fours', 'Nightcap'])
        self.assertEqual((ladder.goal_for(6, 517), ladder.finish_for(6), ladder.finish_for(5)), (1000, 1000, 1000))

    def test_a_christmas_run_keeps_going_past_500_and_finishes_at_1000(self):
        dec = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
        busts = [rung(f'r{run}', f'2026-11-0{run}T12:00:00Z', 1, 50, 70, 'loss', run=run) for run in range(1, 6)]
        steps, stake = [], 50.0
        for step in range(1, 9):
            payout = round(stake * 1.5, 2)
            steps.append(rung(f'x{step}', f'2026-12-{10 + step:02d}T12:00:00Z', step, stake, payout, 'win', run=6,
                              ladder_info={'fullRollover': True, 'goal': 500, 'nextStake': payout, 'banked': 0,
                                           'bankedAfter': 0}))
            stake = payout
        with patch.object(ladder, 'FULL_ROLLOVER_FROM', datetime(2026, 11, 1, tzinfo=timezone.utc)):
            where = ladder.state(*book_of(*busts, *steps), dec)
        self.assertEqual(len(where['climbs']), 1)
        self.assertEqual(where['climbs'][0]['run'], 6)
        self.assertGreaterEqual(where['climbs'][0]['final'], 1000)
        self.assertEqual(where['climbs'][0]['steps'], 8)
        self.assertEqual((where['run'], where['goal']), (7, 1000))   # run 7 is Low & Slow (owner, Dec 11)
        with patch.object(ladder, 'FULL_ROLLOVER_FROM', datetime(2026, 11, 1, tzinfo=timezone.utc)):
            past_dessert = ladder.state(*book_of(*busts, *steps[:6]), dec)
        self.assertEqual((past_dessert['run'], past_dessert['step'], past_dessert['goal']), (6, 7, 1000))
        self.assertEqual(past_dessert['climbs'], [])


class ChristmasTastingMenuDollarsTests(unittest.TestCase):
    """Owner, Dec 7: this challenge shows dollars; other Climbs and straights keep the Oct 25 units rule."""

    def test_only_tasting_menu_steps_show_their_exact_dollars(self):
        import social_style
        import social_units
        course = {'parlayType': 'ladder', 'publishedAt': '2026-12-08T15:00:00Z',
                  'ladder': {'fullRollover': True, 'course': 'Amuse-bouche', 'start': 50, 'goal': 500,
                             'stake': 50, 'payout': 73.81, 'nextStake': 73.81, 'totalAfter': 73.81}}
        older = dict(course, ladder={k: v for k, v in course['ladder'].items() if k != 'course'})
        self.assertFalse(social_units.hide_climb_amounts(course))
        self.assertTrue(social_units.hide_climb_amounts(older))
        allowed = social_style.challenge_amounts(course)
        self.assertEqual(social_style.privacy_issues('$50 to $500 by Christmas. $50 → $73.81', challenge=allowed), [])
        self.assertTrue(social_style.privacy_issues('$50 → $80', challenge=allowed))
        self.assertTrue(social_style.privacy_issues('$50 → $73.81', challenge=social_style.challenge_amounts(older)))


class ChristmasTastingMenuOneShotTests(unittest.TestCase):
    """Owner, Dec 7: "A miss doesnt start over. Its just done." """

    def ctx(self, *rows):
        first, latest = book_of(*rows)
        return SimpleNamespace(first=first, latest=latest)

    def test_a_christmas_miss_ends_the_menu_but_older_misses_do_not(self):
        busts = [rung(f'r{run}', f'2026-11-0{run}T12:00:00Z', 1, 50, 70, 'loss', run=run) for run in range(1, 6)]
        self.assertIsNone(ladder.menu_refusal(self.ctx(*busts)))
        # A Tasting Menu course still open and then missed: the menu ends with it (run 6 is still the current run
        # until the miss is graded; afterwards run 7, Low & Slow, takes over under its own rules).
        missed = rung('x1', '2026-12-08T12:00:00Z', 1, 50, 73.81, 'loss', run=6, ladder_info={'fullRollover': True})
        won = rung('x0', '2026-12-07T12:00:00Z', 1, 50, 73.81, 'win', run=6,
                   ladder_info={'fullRollover': True, 'nextStake': 73.81, 'banked': 0, 'bankedAfter': 0})
        open_six = SimpleNamespace(first=book_of(*busts, won)[0], latest=book_of(*busts, won)[1],
                                   now=datetime(2026, 12, 8, 12, tzinfo=timezone.utc))
        self.assertIsNone(ladder.menu_refusal(open_six))
        after = SimpleNamespace(first=book_of(*busts, missed)[0], latest=book_of(*busts, missed)[1],
                                now=datetime(2026, 12, 9, 12, tzinfo=timezone.utc))
        self.assertEqual(ladder.menu_refusal(after), 'Low & Slow starts Saturday, December 12')


class TastingMenuPhonePingTests(unittest.TestCase):
    """Owner, Dec 7: "let me know when codex picks it"."""

    def test_a_course_names_itself_and_its_legs_and_other_picks_stay_quiet(self):
        import run
        pick = {'parlayType': 'ladder', 'odds': -210, 'book': 'DraftKings',
                'ladder': {'step': 1, 'course': 'Amuse-bouche', 'stake': 50, 'payout': 73.81},
                'legs': [{'title': 'Bills -2.5', 'odds': -150}, {'title': 'Lions +6.5', 'odds': -140}]}
        title, body = run.tasting_menu_ping(pick)
        self.assertEqual(title, '🎄 Tasting Menu course 1: Amuse-bouche')
        self.assertIn('$50 → $73.81 (-210, DraftKings)', body)
        self.assertIn('• Bills -2.5 (-150)', body)
        self.assertIsNone(run.tasting_menu_ping(dict(pick, ladder={'step': 1})))
        self.assertIsNone(run.tasting_menu_ping({'parlayType': 'longshot'}))


class LowAndSlowTests(unittest.TestCase):
    """Owner, Dec 11: run 7 is Low & Slow, the Christmas roast: $50 into $1,000 by Christmas Day, one cook a day."""

    BUSTS = [rung(f'r{run}', f'2026-11-0{run}T12:00:00Z', 1, 50, 70, 'loss', run=run,
                  ladder_info={'fullRollover': run >= 5}) for run in range(1, 7)]

    def ctx(self, *rows, now):
        first, latest = book_of(*self.BUSTS, *rows)
        return SimpleNamespace(first=first, latest=latest, now=now)

    def cook(self, key, day, step, stake, payout, result=None):
        return rung(key, f'2026-12-{day:02d}T15:00:00Z', step, stake, payout, result, run=7,
                    ladder_info={'fullRollover': True, 'course': f'Hour {step}', 'goal': 1000, 'finish': 1000,
                                 'nextStake': payout, 'banked': 0, 'bankedAfter': 0, 'totalAfter': payout})

    def test_run_seven_shape_and_price_limits(self):
        def ticket(odds, legs=1, alternate=False, run=7):
            return {'legs': [{'alternate': alternate}] * legs, 'odds': odds, 'fullRollover': True, 'climbRun': run}
        self.assertIsNone(ladder.shape_refusal(ticket(-420)))                      # a main-line favorite alone
        self.assertIsNone(ladder.shape_refusal(ticket(-350, legs=2, alternate=True)))
        self.assertIsNone(ladder.shape_refusal(ticket(-450, legs=2)))
        self.assertIsNone(ladder.shape_refusal(ticket(-260)))                      # Dec 17: the band widened to -250
        for held in (ladder.shape_refusal(ticket(-240)), ladder.shape_refusal(ticket(-460))):
            self.assertEqual(held, 'A Low & Slow cook must be priced -450 to -250')
        self.assertIn('one or two', ladder.shape_refusal(ticket(-420, legs=3)))
        # The published ladder terms decide the run as well.
        self.assertIsNone(ladder.shape_refusal({'legs': [{}], 'odds': -400, 'ladder': {'run': 7, 'fullRollover': True}}))
        # Run 6 (the Tasting Menu) keeps its own rules byte for byte: alternates at -220 to -200.
        self.assertIn('alternate', ladder.shape_refusal(ticket(-210, run=6)))
        self.assertIsNone(ladder.shape_refusal(ticket(-210, alternate=True, run=6)))
        self.assertIn('-220 to -200', ladder.shape_refusal(ticket(-420, alternate=True, run=6)))
        self.assertEqual((ladder.rollover_target(6), ladder.rollover_target(7)), ((-220, -200), (-450, -250)))
        self.assertEqual(ladder.LEG_PRICES[0] <= -420 <= ladder.LEG_PRICES[1], True)

    def test_hours_and_done(self):
        self.assertEqual([ladder.course(7, step, 50, 61.9) for step in (1, 2, 14)], ['Hour 1', 'Hour 2', 'Hour 14'])
        self.assertEqual(ladder.course(7, 12, 812.5, 1005.95), 'Done')
        self.assertEqual((ladder.goal_for(7), ladder.goal_for(7, 600), ladder.finish_for(7)), (1000, 1000, 1000))
        # Run 6 still serves its menu.
        self.assertEqual((ladder.course(6, 1), ladder.course(6, 6, 350, 517)), ('Amuse-bouche', 'Dessert'))
        self.assertEqual(ladder.goal_for(6), 500)

    def test_ticket_titles(self):
        ticket = {'gameIds': ['NFL-1'], 'book': 'FanDuel', 'odds': -420, 'legs': [{'title': 'Bills moneyline'}],
                  'quotedAt': '2026-12-13T14:00:00Z', 'firstKickoff': '2026-12-13T18:00:00Z'}
        now = datetime(2026, 12, 13, 14, 30, tzinfo=timezone.utc)
        where = {'run': 7, 'step': 3, 'stake': 85.15, 'banked': 0, 'fullRollover': True, 'history': []}
        pick = ladder.ticket_pick(ticket, 'NFL', where, now, {})
        self.assertEqual((pick['title'], pick['ladder']['course'], pick['ladder']['goal']), ('Low & Slow, hour 3', 'Hour 3', 1000))
        self.assertEqual(pick['ladder']['payout'], 105.42)
        done = ladder.ticket_pick(ticket, 'NFL', dict(where, step=13, stake=812.5), now, {})
        self.assertEqual((done['title'], done['ladder']['course']), ('Low & Slow, done', 'Done'))
        six = ladder.ticket_pick(dict(ticket, odds=-210), 'NFL', dict(where, run=6, step=1, stake=50), now, {})
        self.assertEqual(six['title'], 'Christmas Tasting Menu, course 1: Amuse-bouche')

    def test_the_run_six_miss_opens_low_and_slow_on_its_dates(self):
        at = lambda day, hour=15: datetime(2026, 12, day, hour, tzinfo=timezone.utc)
        self.assertEqual(ladder.state(*book_of(*self.BUSTS), at(12))['run'], 7)
        self.assertEqual(ladder.menu_refusal(self.ctx(now=at(11))), 'Low & Slow starts Saturday, December 12')
        self.assertIsNone(ladder.menu_refusal(self.ctx(now=at(12))))
        self.assertIsNone(ladder.menu_refusal(self.ctx(now=at(25, 20))))
        self.assertIn('Christmas Day', ladder.menu_refusal(self.ctx(now=at(26, 18))))

    def test_a_run_seven_loss_or_finish_ends_it(self):
        now = datetime(2026, 12, 15, 15, tzinfo=timezone.utc)
        burnt = self.cook('c1', 12, 1, 50, 61.9, 'loss')
        held = ladder.menu_refusal(self.ctx(burnt, now=now))
        self.assertEqual(held, 'Low & Slow is burnt: one shot, no restart')
        self.assertEqual(ladder.reviewed_day_refusal(self.ctx(burnt, now=now)), held)
        self.assertEqual(ladder.weekly_refusal(self.ctx(burnt, now=now), now), held)
        done = self.cook('c1', 12, 1, 812.5, 1005.95, 'win')
        self.assertEqual(ladder.menu_refusal(self.ctx(done, now=now)), 'Low & Slow is done; a new challenge needs the owner')

    def test_no_weekly_cap_but_one_cook_a_day(self):
        cooks, stake = [], 50.0
        for step, day in enumerate((14, 15, 16, 17), 1):      # Monday to Thursday, one Eastern week
            payout = ladder.payout(stake, -420, True)
            cooks.append(self.cook(f'c{step}', day, step, stake, payout, 'win'))
            stake = payout
        friday = datetime(2026, 12, 18, 14, tzinfo=timezone.utc)
        first, _ = book_of(*self.BUSTS, *cooks)
        self.assertGreaterEqual(ladder.weekly_status(first, friday)['posted'], ladder.MAX_WEEKLY_STEPS)
        self.assertIsNone(ladder.weekly_refusal(self.ctx(*cooks, now=friday), friday))
        self.assertIsNone(ladder.reviewed_day_refusal(self.ctx(*cooks, now=friday)))
        thursday_again = datetime(2026, 12, 17, 20, tzinfo=timezone.utc)
        self.assertIn('already has', ladder.weekly_refusal(self.ctx(*cooks, now=thursday_again), thursday_again))
        import climb_review
        source = Path(climb_review.__file__).read_text(encoding='utf-8')
        self.assertIn("ladder.reviewed_daily(spec, now) or ladder.low_slow(where['run'])", source)

    def test_gates_skip_the_weekly_cap_for_low_and_slow(self):
        import gates as g
        cooks, stake = [], 50.0
        for step, day in enumerate((14, 15, 16), 1):
            payout = ladder.payout(stake, -420, True)
            cooks.append(self.cook(f'c{step}', day, step, stake, payout, 'win'))
            stake = payout
        now = datetime(2026, 12, 17, 14, tzinfo=timezone.utc)
        ctx = self.ctx(*cooks, now=now)
        ctx.games = {'NFL-9': {'id': 'NFL-9', 'league': 'NFL'}}
        payout = ladder.payout(stake, -420, True)
        candidate = {'id': 'NFL-2026-W15-ladder-1217-c7s4-fd', 'parlayType': 'ladder', 'odds': -420,
                     'book': 'FanDuel', 'gameIds': ['NFL-9'], 'selectionMethod': 'stored-price-ticket-v1',
                     'legs': [{'gameId': 'NFL-9', 'book': 'FanDuel', 'alternate': False, 'odds': -420}],
                     'ladder': {'run': 7, 'step': 4, 'stake': stake, 'payout': payout, 'nextStake': payout,
                                'totalAfter': payout, 'banked': 0, 'bankThisWin': 0, 'bankedAfter': 0,
                                'bankPercent': 0, 'ridePercent': 100, 'fullRollover': True, 'course': 'Hour 4'}}
        decision = g.ladder_selective(candidate, ctx)
        self.assertTrue(decision.ok, decision.reason)
        self.assertNotIn('weekly', decision.reason)

    def test_social_units_low_slow_matches_the_ladder_run(self):
        import social_units
        self.assertEqual(ladder.LOW_SLOW_RUN, 7)
        self.assertTrue(social_units.low_slow({'run': 7, 'course': 'Hour 1'}))
        self.assertFalse(social_units.low_slow({'run': 6, 'course': 'Soup'}))
        self.assertFalse(social_units.hide_climb_amounts({'parlayType': 'ladder', 'publishedAt': '2026-12-12T15:00:00Z',
                                                          'ladder': {'run': 7, 'course': 'Hour 1'}}))


class LowAndSlowWordsTests(unittest.TestCase):
    PICK = {'parlayType': 'ladder', 'odds': -420, 'book': 'DraftKings', 'publishedAt': '2026-12-12T15:00:00Z',
            'ladder': {'run': 7, 'step': 3, 'course': 'Hour 3', 'stake': 85.15, 'payout': 105.42, 'start': 50,
                       'goal': 1000, 'finish': 1000, 'fullRollover': True, 'nextStake': 105.42,
                       'totalAfter': 105.42, 'banked': 0, 'bankedAfter': 0, 'bankThisWin': 0},
            'legs': [{'title': 'Bills moneyline', 'odds': -420}]}

    def test_the_phone_ping_names_the_hour(self):
        import run
        title, body = run.tasting_menu_ping(self.PICK)
        self.assertEqual(title, '🔥 Low & Slow hour 3')
        self.assertIn('$85.15 → $105.42 (-420, DraftKings)', body)
        self.assertIn('• Bills moneyline (-420)', body)
        done = dict(self.PICK, ladder=dict(self.PICK['ladder'], course='Done', step=13))
        self.assertEqual(run.tasting_menu_ping(done)[0], '🔥 Low & Slow hour 13: a win is Done at $1,000')

    def test_receipts_cook_burn_and_finish(self):
        import receipts
        import social_style
        won = dict(self.PICK, result='win', settledAt='2026-12-12T23:00:00Z')
        head, body = receipts.ladder_result(won)
        self.assertEqual(head, '🔥 Low & Slow hour 3 cooked ✅ $105.42 back.')
        self.assertIn('rides into hour 4', body)
        lost = dict(self.PICK, result='loss', actual='legs: loss', settledAt='2026-12-12T23:00:00Z')
        head, _ = receipts.ladder_result(lost)
        self.assertEqual(head, 'Low & Slow burnt at hour 3. One shot, and it is over.')
        info = dict(self.PICK['ladder'], step=13, course='Done', stake=812.5, payout=1005.95, totalAfter=1005.95,
                    nextStake=1005.95)
        head, body = receipts.ladder_result(dict(self.PICK, ladder=info, result='win'))
        self.assertEqual(head, '🔥 LOW & SLOW IS DONE: $50 → $1,005.95 in 13 hours')
        allowed = social_style.challenge_amounts(dict(self.PICK, ladder=info))
        self.assertEqual(social_style.privacy_issues(f'{head}\n{body}', challenge=allowed), [])

    def test_the_x_text_is_public_safe(self):
        import public_copy
        import social_style
        import voice
        import x_post
        head, money, tail = x_post.ladder_text(self.PICK)
        self.assertEqual(head, '🔥 LOW & SLOW · Hour 3')
        self.assertEqual(money, '$85.15 → $105.42 (-420, DraftKings)')
        self.assertIn('$50 cooking low and slow to $1,000 by Christmas Day', tail)
        text = '\n'.join((head, money, tail))
        self.assertEqual(social_style.privacy_issues(text, challenge=social_style.challenge_amounts(self.PICK)), [])
        self.assertFalse(public_copy.issues(text))
        self.assertEqual(voice.lint(text), [])
