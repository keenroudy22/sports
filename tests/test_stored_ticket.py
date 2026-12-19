import json
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gates
import stored_ticket as t

NOW = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def capture(name, market, line, over, under, alternates=()):
    return {'retrievedAt': stamp(NOW - timedelta(minutes=40)),
            'books': {'fanduel': {'title': 'FanDuel', 'markets': {market: {name: {
                'line': line, 'over': over, 'under': under,
                'alternates': [{'line': a, 'over': p} for a, p in alternates]}}}}}}


class StoredTicket(unittest.TestCase):
    def setUp(self):
        kick = stamp(NOW + timedelta(hours=3))
        self.games = {f'NFL-{i}': {'id': f'NFL-{i}', 'league': 'NFL', 'state': 'pre', 'kickoff': kick}
                      for i in (1, 2, 3, 4)}
        self.ctx = SimpleNamespace(
            now=NOW, games=self.games, names={'11': 'Ann Able', '22': 'Ben Bell', '33': 'Cal Cole', '44': 'Dee Dunn'},
            prop_odds={'NFL-1': capture('Ann Able', 'rec', 4.5, -110, -110, [(2.5, -250)]),
                       'NFL-2': capture('Ben Bell', 'recYds', 40.5, 170, -210),
                       'NFL-3': capture('Cal Cole', 'rushYds', 60.5, 185, -230),
                       'NFL-4': capture('Dee Dunn', 'rec', 3.5, -220, 175)})
        reason = 'Five targets in each of his last four games in the same role.'
        self.spec = {'book': 'FanDuel', 'why': 'Three steady roles in three different games today.',
                     'risk': 'One short day from any of the three ends the ticket.',
                     'legs': [{'gameId': 'NFL-1', 'athleteId': '11', 'market': 'rec', 'line': 2.5,
                               'direction': 'over', 'reason': reason},
                              {'gameId': 'NFL-2', 'athleteId': '22', 'market': 'recYds', 'line': 40.5,
                               'direction': 'under', 'reason': reason},
                              {'gameId': 'NFL-3', 'athleteId': '33', 'market': 'rushYds', 'line': 60.5,
                               'direction': 'under', 'reason': reason},
                              {'gameId': 'NFL-4', 'athleteId': '44', 'market': 'rec', 'line': 3.5,
                               'direction': 'over', 'reason': reason}]}

    def legs(self, spec=None):
        return t.price_legs((spec or self.spec)['legs'], 'FanDuel', self.ctx, NOW)

    def test_prices_main_and_alternate_lines_from_the_capture(self):
        legs, held = self.legs()
        self.assertIsNone(held)
        self.assertEqual([l['odds'] for l in legs], [-250, -210, -230, -220])
        self.assertEqual([l['alternate'] for l in legs], [True, False, False, False])
        self.assertEqual(legs[0]['title'], 'Ann Able 3+ receptions')
        self.assertEqual(legs[1]['title'], 'Ben Bell under 40.5 receiving yards')

    def test_a_later_read_of_the_other_book_alone_does_not_hide_these_prices(self):
        earlier = self.ctx.prop_odds['NFL-1']
        later = {'retrievedAt': stamp(NOW - timedelta(minutes=5)),
                 'books': {'draftkings': {'title': 'DraftKings', 'markets': {'rec': {'Ann Able': {'line': 4.5}}}},
                           'fanduel': {'title': 'FanDuel', 'markets': {}}}}
        self.ctx.prop_odds['NFL-1'] = later
        self.ctx.prop_odds_history = {'NFL-1': [earlier, later]}
        legs, held = self.legs()
        self.assertIsNone(held)
        self.assertEqual(legs[0]['odds'], -250)
        self.assertIs(t.book_record(self.ctx, 'NFL-1', 'FanDuel', NOW), earlier)
        self.assertIs(t.book_record(self.ctx, 'NFL-1', 'DraftKings', NOW), later)
        self.assertIs(t.book_record(self.ctx, 'NFL-1', 'FanDuel', NOW - timedelta(hours=1)), later)   # nothing read yet
        earlier['retrievedAt'] = stamp(NOW - timedelta(hours=7))          # the hidden read keeps its own age
        self.assertIn('within six hours', self.legs()[1])

    def test_a_later_player_prop_only_read_does_not_hide_game_lines(self):
        # Dec 13: a 12:04 prop-only read hid the 9:59 DraftKings alternate spreads for every 1 PM game.
        lines = {'retrievedAt': stamp(NOW - timedelta(hours=2)),
                 'books': {'draftkings': {'gameMarkets': {'schemaVersion': 1, 'spread': {'home': -3}}}}}
        props = {'retrievedAt': stamp(NOW - timedelta(minutes=5)),
                 'books': {'draftkings': {'markets': {'rec': {'Ann Able': {'line': 4.5}}}}}}
        self.ctx.prop_odds_history = {'NFL-9': [lines, props]}
        self.assertIs(t.book_record(self.ctx, 'NFL-9', 'DraftKings', NOW), props)
        self.assertIs(t.book_record(self.ctx, 'NFL-9', 'DraftKings', NOW, game_markets=True), lines)

    def test_a_later_main_lines_only_read_does_not_hide_player_alternates(self):
        # Dec 13: a 12:04 read had Lions main player lines only and hid the 10:04 alternate ladders.
        ladder = {'retrievedAt': stamp(NOW - timedelta(hours=2)),
                  'books': {'draftkings': {'markets': {'rec': {'Ann Able': {
                      'line': 6.5, 'over': -139, 'under': 109, 'alternates': [{'line': 5.5, 'over': -249}]}}}}}}
        mains = {'retrievedAt': stamp(NOW - timedelta(minutes=5)),
                 'books': {'draftkings': {'markets': {'rec': {'Ann Able': {'line': 6.5, 'over': -140, 'under': 110}}}}}}
        self.ctx.prop_odds_history = {'NFL-9': [ladder, mains]}
        self.assertIs(t.player_record(self.ctx, 'NFL-9', 'DraftKings', NOW, 'Ann Able', 'rec', 5.5, 'over'), ladder)
        self.assertIs(t.player_record(self.ctx, 'NFL-9', 'DraftKings', NOW, 'Ann Able', 'rec', 6.5, 'over'), mains)
        mains['books']['draftkings']['markets']['rec']['Ann Able']['line'] = 7.5     # the market moved: no stale rung
        self.assertIs(t.player_record(self.ctx, 'NFL-9', 'DraftKings', NOW, 'Ann Able', 'rec', 5.5, 'over'), mains)

    def test_ticket_price_is_the_product_of_leg_prices(self):
        self.assertEqual(t.combined([-110, -110]), 264)
        self.assertEqual(t.combined([-250, -105, -110]), 422)

    def test_a_line_the_book_does_not_list_is_refused(self):
        spec = dict(self.spec, legs=[dict(self.spec['legs'][0], line=3.5), *self.spec['legs'][1:]])
        self.assertIn('no stored price', self.legs(spec)[1])

    def test_an_alternate_under_has_no_stored_price(self):
        spec = dict(self.spec, legs=[dict(self.spec['legs'][0], direction='under'), *self.spec['legs'][1:]])
        self.assertIn('no stored price', self.legs(spec)[1])

    def test_stale_capture_and_missing_reason_hold(self):
        self.ctx.prop_odds['NFL-2']['retrievedAt'] = stamp(NOW - timedelta(hours=7))
        self.assertIn('within six hours', self.legs()[1])
        self.ctx.prop_odds['NFL-2']['retrievedAt'] = stamp(NOW)
        spec = dict(self.spec, legs=[dict(self.spec['legs'][0], reason='short'), *self.spec['legs'][1:]])
        self.assertIn('specific reason', self.legs(spec)[1])

    def ticket(self):
        legs, _ = self.legs()
        return {'selectionMethod': t.METHOD, 'parlayType': 'longshot', 'parlayStyle': 'stored-fun',
                'riskUnits': .25, 'book': 'FanDuel', 'legs': legs, 'odds': t.combined([l['odds'] for l in legs]),
                'why': self.spec['why'], 'risk': self.spec['risk'], 'priceEstimated': True,
                'quoteType': 'capture'}

    def test_refusal_shape_and_release_reprice(self):
        ticket = self.ticket()
        self.assertIsNone(t.refusal(ticket, self.ctx))
        self.assertIn('different game', t.refusal(dict(ticket, legs=[ticket['legs'][0]] * 3), self.ctx))
        self.assertIn('3 to 4 legs', t.refusal(dict(ticket, legs=ticket['legs'][:1]), self.ctx))
        # A worse current price at release holds; a better one keeps the posted terms.
        self.ctx.prop_odds['NFL-3']['books']['fanduel']['markets']['rushYds']['Cal Cole']['under'] = -240
        self.assertIn('no longer holds', t.refusal(ticket, self.ctx, send_recheck=True))
        self.ctx.prop_odds['NFL-3']['books']['fanduel']['markets']['rushYds']['Cal Cole']['under'] = -225
        self.assertIsNone(t.refusal(ticket, self.ctx, send_recheck=True))

    def test_price_must_fit_the_fun_range_and_match_its_legs(self):
        ticket = self.ticket()
        self.assertIn('product of its leg prices', t.refusal(dict(ticket, odds=900), self.ctx))
        self.assertEqual(ticket['odds'], 331)                 # -250, -210, -230, -220
        self.assertIsNone(t.refusal(ticket, self.ctx))
        two = dict(ticket, legs=ticket['legs'][1:], odds=t.combined([l['odds'] for l in ticket['legs'][1:]]))
        self.assertIn('prices +300 to +560', t.refusal(two, self.ctx))   # -210, -230, -220 -> +208
        # Owner, Dec 5: every leg -115 or shorter, as many as the ticket needs (their +337 winner).
        self.ctx.prop_odds['NFL-2']['books']['fanduel']['markets']['recYds']['Ben Bell'].update(over=110, under=-140)
        self.ctx.prop_odds['NFL-3']['books']['fanduel']['markets']['rushYds']['Cal Cole'].update(over=115, under=-145)
        self.assertNotIn('or shorter', t.refusal(self.ticket(), self.ctx) or '')
        self.ctx.prop_odds['NFL-3']['books']['fanduel']['markets']['rushYds']['Cal Cole'].update(over=-110, under=-110)
        self.assertIn('leg', t.refusal(self.ticket(), self.ctx) or '')

    def test_rulebook_leg_count_leg_price_and_lotto_cap(self):
        # Audit Dec 14: the rulebook's 3-4 legs about -115 to -275 and the +3000 lotto ceiling are enforced.
        self.assertEqual(t.STYLES['fun']['legs'], (3, 4))
        self.assertEqual(t.STYLES['fun']['legPrice'][0], -300)
        self.assertEqual(t.STYLES['lotto']['price'], (1000, 3000))

    def test_started_leg_and_effective_clock(self):
        ticket = self.ticket()
        self.games['NFL-2']['kickoff'] = stamp(NOW + timedelta(minutes=10))
        self.assertIn('release cutoff', t.refusal(ticket, self.ctx))
        self.assertIn('not effective', t.refusal(ticket, self.ctx, t.EFFECTIVE - timedelta(minutes=1)))

    def test_shared_gates_accept_this_route_only(self):
        ticket = dict(self.ticket(), legs=self.ticket()['legs'])
        ctx = SimpleNamespace(now=NOW, first={}, latest={})
        self.assertTrue(gates.longshot_shape(ticket, ctx).ok)
        self.assertTrue(gates.longshot_exact_ticket(ticket, ctx).ok)
        self.assertTrue(gates.alternate_parlay_frequency(ticket, ctx).ok)
        other = dict(ticket, selectionMethod=None)
        self.assertFalse(gates.longshot_exact_ticket(other, ctx).ok)
        self.assertFalse(gates.longshot_shape(dict(ticket, odds=3000), ctx).ok)
        self.assertFalse(gates.longshot_shape(dict(ticket, odds=250), ctx).ok)

    def test_release_recheck_calls_the_route(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'run.py').read_text(encoding='utf-8')
        self.assertIn('stored_ticket.refusal(pick, ctx, now, send_recheck=True)', source)


if __name__ == '__main__':
    unittest.main()


class StoredNBATicket(unittest.TestCase):
    def setUp(self):
        kick = stamp(NOW + timedelta(hours=4))
        self.games = {f'NBA-40191000{i}': {'id': f'NBA-40191000{i}', 'league': 'NBA', 'state': 'pre',
                                           'kickoff': kick} for i in (1, 2, 3)}
        role = {'games': 6, 'medianMinutes': 30}
        fresh = stamp(NOW - timedelta(minutes=30))
        self.rows = [dict(eventId=f'NBA-40191000{i}', athleteId=str(i), stat='pts', book='DraftKings',
                          name=f'Player {i}', team=str(10 + i), line=12.5, over=-110, under=-110,
                          sourceAt=fresh, currentRole=role, hold=None) for i in (1, 2, 3)]
        self.ctx = SimpleNamespace(now=NOW, games=self.games, names={}, prop_odds={}, nba_rows=self.rows)
        reason = 'He has stayed under this number in four of his last six games.'
        self.legs = [{'gameId': f'NBA-40191000{i}', 'athleteId': str(i), 'market': 'pts',
                      'direction': 'under', 'reason': reason} for i in (1, 2, 3)]

    def test_prices_the_stored_draftkings_main_line(self):
        legs, held = t.price_legs(self.legs, 'DraftKings', self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual([l['odds'] for l in legs], [-110] * 3)
        self.assertEqual(legs[0]['title'], 'Player 1 under 12.5 points')
        self.assertEqual(legs[0]['period'], 'full_game')
        self.assertEqual(t.combined([l['odds'] for l in legs]), 596)

    def test_nba_needs_a_stored_line_at_that_book_and_keeps_the_hard_holds(self):
        self.assertIn('no stored FanDuel line', t.price_legs(self.legs, 'FanDuel', self.ctx, NOW)[1])
        self.assertIn('DraftKings or FanDuel', t.price_legs(self.legs, 'Caesars', self.ctx, NOW)[1])
        self.rows[1]['hold'] = 'Availability: Questionable'
        self.assertIn('hard hold', t.price_legs(self.legs, 'DraftKings', self.ctx, NOW)[1])
        self.rows[1]['hold'] = 'Model projection held'
        self.assertIsNone(t.price_legs(self.legs, 'DraftKings', self.ctx, NOW)[1])
        self.rows[1]['currentRole'] = {'games': 2, 'medianMinutes': 30}
        self.assertIn('role observations', t.price_legs(self.legs, 'DraftKings', self.ctx, NOW)[1])

    def test_line_in_the_spec_must_be_current(self):
        self.ctx.nba_alternates = {}
        legs = [dict(self.legs[0], line=13.5), *self.legs[1:]]
        self.assertIn('overs only; the main line is 12.5', t.price_legs(legs, 'DraftKings', self.ctx, NOW)[1])

    def alt_ladder(self, read=None, rungs=((8.5, -420), (10.5, -230), (14.5, 150))):
        read = read or stamp(NOW - timedelta(minutes=20))
        self.ctx.nba_alternates = {('401910001', '1', 'pts', 'DraftKings'): [
            dict(line=line, odds=odds, side='over', sourceAt=read, retrievedAt=read, kind='alternate')
            for line, odds in rungs]}

    def test_a_lower_over_prices_from_the_stored_draftkings_alternate(self):
        """Owner, Dec 1: "yes add the nba alt reads". Lower overs like the football winners."""
        self.alt_ladder()
        leg = dict(self.legs[0], direction='over', line=8.5)
        quote, held = t.price_nba_leg(1, leg, 'DraftKings', self.games['NBA-401910001'], self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual((quote['line'], quote['odds'], quote['alternate']), (8.5, -420, True))
        legs, held = t.price_legs([leg, *self.legs[1:]], 'DraftKings', self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual(legs[0]['title'], 'Player 1 9+ points')
        self.assertEqual([l['alternate'] for l in legs], [True, False, False])
        self.assertTrue(legs[0]['id'].endswith('-8.5-over'))

    def test_alternate_refusals_name_what_is_missing(self):
        game = self.games['NBA-401910001']
        over = dict(self.legs[0], direction='over')
        self.ctx.nba_alternates = {}
        self.assertIn('no alternates captured for this game yet',
                      t.price_nba_leg(1, dict(over, line=8.5), 'DraftKings', game, self.ctx, NOW)[1])
        self.alt_ladder()
        held = t.price_nba_leg(1, dict(over, line=9.5), 'DraftKings', game, self.ctx, NOW)[1]
        self.assertIn('no stored DraftKings alternate at 9.5', held)
        self.assertIn('8.5 -420, 10.5 -230', held)
        self.alt_ladder(read=stamp(NOW - timedelta(hours=5)))
        self.assertIn('needs renewal', t.price_nba_leg(1, dict(over, line=8.5), 'DraftKings', game, self.ctx, NOW)[1])
        self.alt_ladder()
        self.rows[0]['over'] = -600          # the main line moved past the alternate's price
        self.assertIn('does not fit the current main line',
                      t.price_nba_leg(1, dict(over, line=10.5), 'DraftKings', game, self.ctx, NOW)[1])

    def test_alternates_keep_the_hard_holds_and_our_number(self):
        self.alt_ladder()
        game = self.games['NBA-401910001']
        over = dict(self.legs[0], direction='over', line=8.5)
        self.rows[0]['hold'] = 'Availability: Out'
        self.assertIn('hard hold', t.price_nba_leg(1, over, 'DraftKings', game, self.ctx, NOW)[1])
        self.rows[0]['hold'] = None
        self.rows[0]['projection'] = {'value': 7.0}
        self.assertIn('other side of 8.5', t.price_nba_leg(1, over, 'DraftKings', game, self.ctx, NOW)[1])

    def test_ledger_accepts_the_stored_ticket_terms(self):
        import nba_fun_record
        legs, _ = t.price_legs(self.legs, 'DraftKings', self.ctx, NOW)
        pick = {'id': 'NBA-2026-12-06-fun-abc', 'league': 'NBA', 'kind': 'parlays', 'family': 'NBA-alts',
                'title': '3-leg fun ticket at DraftKings', 'selectionMethod': t.METHOD, 'parlayType': 'longshot',
                'parlayStyle': 'stored-fun', 'book': 'DraftKings', 'odds': 596, 'riskUnits': .25,
                'gameIds': [l['gameId'] for l in legs], 'firstKickoff': legs[0]['kickoff'],
                'quotedAt': legs[0]['observedAt'], 'expiresAt': stamp(NOW + timedelta(hours=2)),
                'propTicketFingerprint': None, 'publishedAt': stamp(NOW), 'legs': legs}
        row = nba_fun_record.original_row(pick)
        self.assertEqual(row['type'], 'publish')
        with self.assertRaises(ValueError):
            nba_fun_record.original_row(dict(pick, book='FanDuel'))

    def ticket(self):
        legs, _ = t.price_legs(self.legs, 'DraftKings', self.ctx, NOW)
        return {'id': 'NBA-2026-12-06-fun-abc', 'legs': legs, 'quotedAt': legs[0]['observedAt'],
                'publishedAt': stamp(NOW), 'odds': 596}

    def finals(self):
        return {f'40191000{i}': {'season': 2027, 'players': [{'id': str(i), 'team': str(10 + i)}]} for i in (1, 2, 3)}

    def test_grades_leg_by_leg(self):
        import nba_fun_record
        outcome = {}
        grade = lambda play, final, now: ({'result': outcome[play['athleteId']], 'actual': 9,
                                           'source': 'https://site.api.espn.com/x'}
                                          if outcome.get(play['athleteId']) else None)
        later = NOW + timedelta(hours=8)
        outcome.update({'1': 'win', '2': 'win'})
        self.assertIsNone(nba_fun_record.stored_revision(self.ticket(), self.finals(), later, grade))
        outcome['3'] = 'win'
        won = nba_fun_record.stored_revision(self.ticket(), self.finals(), later, grade)
        self.assertEqual((won['result'], won['units'], won['settledOdds']), ('win', 1.49, None))
        outcome.update({'1': 'loss', '3': None})
        lost = nba_fun_record.stored_revision(self.ticket(), self.finals(), later, grade)
        self.assertEqual((lost['result'], lost['units']), ('loss', -.25))
        self.assertIn('not needed', lost['actual'])
        outcome.update({'1': 'void', '3': 'win'})
        repriced = nba_fun_record.stored_revision(self.ticket(), self.finals(), later, grade)
        self.assertEqual((repriced['result'], repriced['settledOdds']), ('win', 264))
        self.assertIn('removed from the ticket', repriced['actual'])

    def test_nba_course_blocks_football_until_graded_then_rides_the_return(self):
        import ladder
        import nba_fun_record
        import staking

        self.alt_ladder(rungs=((8.5, -210),))
        leg = dict(self.legs[0], direction='over', line=8.5)
        spec = {'book': 'DraftKings', 'legs': [leg], 'why': leg['reason'],
                'risk': 'Foul trouble could cut his minutes in the second half.'}
        ctx = gates.Context(now=NOW, games=self.games)
        ctx.nba_rows, ctx.nba_alternates = self.rows, self.ctx.nba_alternates
        for run in range(1, 6):
            key = f'football-{run}'
            ctx.first[key] = dict(id=key, publishedAt=stamp(NOW - timedelta(days=8-run)),
                                  parlayType='ladder', ladder={'run': run, 'step': 1, 'stake': 50})
            ctx.latest[key] = {'result': 'loss'}
        with mock.patch.object(t, 'santa_refusal', return_value=None):
            pick, held = t.build_climb(spec, ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual(pick['ladder']['course'], 'Amuse-bouche')
        with mock.patch.object(t, 'overlap_refusal', return_value='a later overlap'):
            self.assertIn('later overlap', gates.ladder_supported(pick, ctx).reason)
            self.assertTrue(gates.ladder_supported(pick, ctx, send_recheck=True).ok)
        pick['publishedAt'] = stamp(NOW)
        posts = [dict(id=pick['id'], kind='buffer:play', discord=dict(state='sent', sentAt=stamp(NOW),
                      messageId='123456789012345678', attachmentState='attached', attachmentReceipt='receipt'))]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertTrue(nba_fun_record.publish(root, pick, posts, NOW))
            ctx.risk_external, _ = staking.external(root, NOW)
            self.assertFalse(gates.ladder_one_rung({'id': 'next-football'}, ctx).ok)
            self.assertIn('open', t.build_climb({'legs': []}, ctx, NOW)[1])
            tomorrow = NOW + timedelta(days=1)
            event = '401910001'
            final = dict(season=2027, seasonType=2, league='NBA', eventId=event, kickoff=pick['firstKickoff'],
                         retrievedAt=stamp(tomorrow), players=[dict(id='1', team='11', stats={'pts': 12}, dnp=False)],
                         source=f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={event}')
            finals = {event: final}
            self.assertEqual(nba_fun_record.settle_stored(root, posts, finals, tomorrow), 1)
            ctx.now = tomorrow
            ctx.risk_external, _ = staking.external(root, tomorrow)
            where = ladder.state(*ladder.with_nba(ctx), tomorrow)
            self.assertTrue(gates.ladder_one_rung({'id': 'next-football'}, ctx).ok)
            self.assertEqual((where['open'], where['run'], where['step'], where['stake']), (None, 6, 2, 73.81))
            self.assertEqual(ladder.course(where['run'], where['step']), 'Soup')
            self.assertEqual(nba_fun_record.settle_stored(root, posts, finals, tomorrow), 0)

    def test_losing_nba_course_reports_the_missed_line_and_official_final(self):
        import discord_post
        pick = dict(league='NBA', result='loss', parlayType='ladder', selectionMethod=t.METHOD, correctedAt=stamp(NOW),
                    ladder=dict(fullRollover=True, start=50, stake=50, goal=500, course='Amuse-bouche', step=1),
                    settlementLegResults=[None, 'loss'])
        for leg, actual, detail in [
                (dict(athleteId='1', market='pts', title='Jay Lane 9+ points'), 7, 'finished with 7 points'),
                (dict(marketType='spread', title='Atlanta +6.5'), -9, 'lost by 9')]:
            text = discord_post.nba_fun_final_text(dict(pick, legs=[{}, leg], settlementLegActuals=[None, actual]))
            self.assertTrue(text.startswith('Correction\n'))
            self.assertIn(f"{leg['title']} ({detail}).", text)

    def test_nba_grading_pass_settles_tickets(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'nba_trial_runtime.py').read_text(encoding='utf-8')
        self.assertIn('nba_fun_record.settle_stored(', source)


class StoredClimbStep(unittest.TestCase):
    def setUp(self):
        kick = stamp(NOW + timedelta(hours=3))
        self.games = {f'NFL-{i}': {'id': f'NFL-{i}', 'league': 'NFL', 'state': 'pre', 'kickoff': kick,
                                   'season': 2026, 'week': 14} for i in (1, 2)}
        self.ctx = SimpleNamespace(
            now=NOW, games=self.games, names={'11': 'Ann Able', '22': 'Ben Bell'}, first={}, latest={},
            prop_odds={'NFL-1': capture('Ann Able', 'rec', 4.5, -110, -110, [(1.5, -400)]),
                       'NFL-2': capture('Ben Bell', 'recYds', 40.5, -115, -105, [(19.5, -400)])})
        reason = 'He has cleared this lower number in every game in his current role.'
        self.spec = {'book': 'FanDuel', 'why': 'Two steady roles at low thresholds in different games.',
                     'risk': 'An early exit for either player ends the step.',
                     'legs': [{'gameId': 'NFL-1', 'athleteId': '11', 'market': 'rec', 'line': 1.5,
                               'direction': 'over', 'reason': reason},
                              {'gameId': 'NFL-2', 'athleteId': '22', 'market': 'recYds', 'line': 19.5,
                               'direction': 'over', 'reason': reason}]}

    def build(self):
        from unittest import mock
        with mock.patch.object(gates, 'admit', return_value=(True, [])), \
                mock.patch('ladder.reviewed_day_refusal', return_value=None):
            return t.build_climb(self.spec, self.ctx, NOW)

    def test_builds_the_next_step_from_stored_alternates(self):
        pick, held = self.build()
        self.assertIsNone(held)
        self.assertEqual(pick['parlayType'], 'ladder')
        self.assertEqual(pick['odds'], t.combined([-400, -400]))
        self.assertEqual(pick['selectionMethod'], t.METHOD)
        self.assertEqual(pick['ladder']['stake'], 50)
        self.assertIn('stored leg prices', pick['edge'])

    def test_main_lines_and_out_of_band_prices_are_refused(self):
        self.spec['legs'][0]['line'] = 4.5
        self.assertIn('leg range', self.build()[1])
        self.spec['legs'][0]['line'] = 1.5
        self.ctx.prop_odds['NFL-1']['books']['fanduel']['markets']['rec']['Ann Able']['alternates'][0]['over'] = -200
        self.assertIn('priced', self.build()[1])

    def test_climb_support_uses_this_route(self):
        import ladder
        pick, _ = self.build()
        self.assertIsNone(ladder.support_refusal(pick, self.ctx))
        self.assertTrue(ladder.reviewed_daily(pick, NOW))
        self.ctx.prop_odds['NFL-2']['books']['fanduel']['markets']['recYds']['Ben Bell']['alternates'][0]['over'] = -500
        self.assertIn('no longer holds', ladder.support_refusal(pick, self.ctx))

    def test_report_prose_keeps_the_desk_words(self):
        import run
        pick, _ = self.build()
        before = (pick['why'], pick['risk'])
        run.write_prose(pick, self.ctx, [])
        self.assertEqual((pick['why'], pick['risk']), before)


class OnePlayerOnePlace(unittest.TestCase):
    def test_a_ticket_cannot_reuse_a_straight_player_and_the_reverse(self):
        straight = {'id': 'NBA-reviewed-401910061-4433287-reb-under-dk', 'eventId': 'NBA-401910061',
                    'athleteId': '4433287', 'publishedAt': '2026-11-30T14:37:00Z'}
        ticket = {'id': 'NBA-2026-11-30-fun-x', 'legs': [{'gameId': 'NBA-401910061', 'athleteId': '4433287'},
                                                          {'gameId': 'NBA-401910064', 'athleteId': '3202'}]}
        ctx = SimpleNamespace(risk_external={straight['id']: straight}, first={}, latest={})
        self.assertIn('already has this player', t.overlap_refusal(ticket, ctx))
        ctx = SimpleNamespace(risk_external={ticket['id']: ticket}, first={}, latest={})
        self.assertIn('already has this player', t.overlap_refusal(straight, ctx))
        other = dict(straight, id='NBA-reviewed-401910062-1-pts-under-dk', eventId='NBA-401910062', athleteId='1')
        self.assertIsNone(t.overlap_refusal(other, ctx))
        # Two straights are the card's own business; a withdrawn ticket frees its players.
        ctx = SimpleNamespace(risk_external={straight['id']: straight}, first={}, latest={})
        self.assertIsNone(t.overlap_refusal(dict(straight, id='again'), ctx))
        ctx = SimpleNamespace(risk_external={ticket['id']: dict(ticket, withdrawn=True)}, first={}, latest={})
        self.assertIsNone(t.overlap_refusal(straight, ctx))

    def test_a_secret_santa_player_is_taken_but_never_reopens_a_ticket_slot(self):
        # Dec 2: John Collins went on the Daily Double at 7 AM and on Secret Santa at 10:15.
        with tempfile.TemporaryDirectory() as temp:
            ledger = Path(temp) / 'secret-santa.json'
            ledger.write_text(json.dumps([
                {'withdrawBeforeKickoff': '401826999', 'reason': 'old format', 'withdrawnAt': '2026-11-20T15:00:00Z'},
                {'league': 'NFL', 'eventId': '401873084', 'athleteId': '77'},
                {'legs': [{'eventId': '401910076', 'athleteId': '3908845'}]}]))
            straight = {'id': 'x', 'eventId': 'NBA-401910076', 'athleteId': '3908845'}
            ticket = {'id': 'y', 'legs': [{'gameId': 'NBA-401910076', 'athleteId': '3908845'}]}
            with mock.patch.object(t, 'SANTA', ledger):
                for row in (straight, ticket, {'id': 'z', 'gameIds': ['NFL-401873084'], 'athleteId': '77'}):
                    self.assertIn('Secret Santa already has', t.santa_refusal(row))
                self.assertIsNone(t.santa_refusal(dict(straight, athleteId='1')))
                self.assertIsNone(t.santa_refusal(dict(straight, eventId='NBA-401910099')))
                self.assertIsNone(t.overlap_refusal(ticket, SimpleNamespace(risk_external={}, first={}, latest={})))
            with mock.patch.object(t, 'SANTA', Path(temp) / 'missing.json'):
                self.assertIsNone(t.santa_refusal(straight))

    def test_every_admission_route_checks_it(self):
        root = Path(__file__).resolve().parents[1] / 'scripts'
        for name in ('nba_reviewed_props.py', 'football_reviewed_props.py'):
            source = (root / name).read_text(encoding='utf-8')
            self.assertIn('stored_ticket.overlap_refusal(', source)
            self.assertIn('stored_ticket.santa_refusal(', source)


class ReplacingAnOverlappingTicket(unittest.TestCase):
    def test_a_ticket_built_from_straights_does_not_use_up_the_day(self):
        now = datetime(2026, 11, 30, 18, 0, tzinfo=timezone.utc)
        straight = {'id': 'NBA-reviewed-401910061-4433287-reb-under-dk', 'eventId': 'NBA-401910061',
                    'athleteId': '4433287', 'publishedAt': '2026-11-30T14:37:00Z'}
        morning = {'id': 'NBA-2026-11-30-fun-old', 'family': 'NBA-alts', 'parlayStyle': 'stored-fun',
                   'publishedAt': '2026-11-30T14:39:00Z',
                   'legs': [{'gameId': 'NBA-401910061', 'athleteId': '4433287'},
                            {'gameId': 'NBA-401910064', 'athleteId': '3202'}]}
        fresh = {'id': 'NBA-2026-11-30-fun-new', 'parlayStyle': 'stored-fun', 'parlayType': 'longshot',
                 'legs': [{'gameId': 'NBA-401910063', 'athleteId': '4222252'}]}
        ctx = SimpleNamespace(now=now, first={}, latest={}, risk_external={straight['id']: straight, morning['id']: morning})
        self.assertTrue(gates.longshot_one_per_day(fresh, ctx).ok)
        clean = dict(morning, legs=[{'gameId': 'NBA-401910062', 'athleteId': '999'}])
        ctx.risk_external[morning['id']] = clean
        self.assertFalse(gates.longshot_one_per_day(fresh, ctx).ok)


class StoredNBATicketAtTheBetterBook(unittest.TestCase):
    """Owner, Dec 1: shop the line. FanDuel's Kris Murray over 5.5 was -182 while DraftKings' was -192."""

    def setUp(self):
        kick = stamp(NOW + timedelta(hours=4))
        self.games = {f'NBA-40191000{i}': {'id': f'NBA-40191000{i}', 'league': 'NBA', 'state': 'pre',
                                           'kickoff': kick} for i in (1, 2)}
        role = {'games': 6, 'medianMinutes': 30}
        fresh = stamp(NOW - timedelta(minutes=30))
        self.rows = [dict(eventId=f'NBA-40191000{i}', athleteId=str(i), stat='reb', book=book,
                          name=f'Player {i}', team=str(10 + i), line=7.5, over=over, under=-over - 20,
                          sourceAt=fresh, currentRole=role, hold=None)
                     for i in (1, 2) for book, over in (('DraftKings', -110), ('FanDuel', -105))]
        read = stamp(NOW - timedelta(minutes=20))
        ladder = lambda price: [dict(line=5.5, odds=price, side='over', sourceAt=read, retrievedAt=read,
                                     kind='alternate')]
        self.ctx = SimpleNamespace(now=NOW, games=self.games, names={}, prop_odds={}, nba_rows=self.rows,
                                   nba_alternates={('401910001', '1', 'reb', 'DraftKings'): ladder(-192),
                                                   ('401910001', '1', 'reb', 'FanDuel'): ladder(-182),
                                                   ('401910002', '2', 'reb', 'DraftKings'): ladder(-200),
                                                   ('401910002', '2', 'reb', 'FanDuel'): ladder(-210)})
        reason = 'Nine or more rebounds in five of his last six games as the starter.'
        self.legs = [{'gameId': f'NBA-40191000{i}', 'athleteId': str(i), 'market': 'reb', 'line': 5.5,
                      'direction': 'over', 'reason': reason} for i in (1, 2)]
        self.spec = {'book': 'best', 'why': 'Two starters whose rebound roles are steady tonight.',
                     'risk': 'A blowout benches either starter early.', 'legs': self.legs}

    def test_fanduel_legs_price_from_fanduel_rows_and_rungs(self):
        legs, held = t.price_legs(self.legs, 'FanDuel', self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual([(l['odds'], l['book'], l['alternate']) for l in legs],
                         [(-182, 'FanDuel', True), (-210, 'FanDuel', True)])
        main = [dict(leg, line=None) for leg in self.legs]
        self.assertEqual([l['odds'] for l in t.price_legs(main, 'FanDuel', self.ctx, NOW)[0]], [-105, -105])
        del self.ctx.nba_alternates[('401910001', '1', 'reb', 'FanDuel')]
        held = t.price_legs(self.legs, 'FanDuel', self.ctx, NOW)[1]
        self.assertIn('no stored FanDuel alternate at 5.5', held)
        self.assertIn('nba_alt_shop.py', held)

    def build(self, spec):
        with mock.patch.object(t, 'refusal', return_value=None), \
                mock.patch.object(gates, 'admit', return_value=(True, [])):
            return t.build(spec, self.ctx, NOW, 'daily-double')

    def test_best_takes_the_book_that_pays_more_for_the_whole_ticket(self):
        dk = t.combined([-192, -200])
        fd = t.combined([-182, -210])
        self.assertGreater(t.decimal(fd), t.decimal(dk))
        pick, held = self.build(self.spec)
        self.assertIsNone(held)
        self.assertEqual((pick['book'], pick['odds']), ('FanDuel', fd))
        self.assertEqual({leg['book'] for leg in pick['legs']}, {'FanDuel'})
        self.assertEqual(self.ctx.book_shop, {'DraftKings': dk, 'FanDuel': fd})
        named, _ = self.build(dict(self.spec, book='DraftKings'))
        self.assertEqual((named['book'], named['odds']), ('DraftKings', dk))

    def test_double_dip_is_three_team_or_points_legs_that_double_the_money(self):
        # Owner, Dec 19: "3 -400 ish to where we get double back."
        import daily_checklist, receipts, ticket_cards, x_post
        shape = t.STYLES['double-dip']
        self.assertEqual(shape['legs'], (3, 3))
        self.assertTrue(shape['price'][0] <= t.combined([-385] * 3) <= shape['price'][1])
        leg = lambda i, market, odds=-385: {'gameId': f'NBA-{i}', 'market': market, 'odds': odds, 'book': 'DraftKings', 'title': f'Leg {i}'}
        pick = {'id': 'NBA-2026-12-19-dip-1', 'parlayStyle': 'double-dip', 'selectionMethod': t.METHOD, 'book': 'DraftKings',
                'parlayType': 'longshot', 'riskUnits': t.STAKE, 'odds': t.combined([-385] * 3), 'why': '', 'risk': '',
                'legs': [leg(1, 'spread'), leg(2, 'moneyline'), leg(3, 'pts')]}
        self.assertIn('ticket reason', t.refusal(pick, self.ctx, NOW))           # the shape passes; the words are next
        self.assertIn('rebounds and assists', t.refusal(dict(pick, legs=[*pick['legs'][:2], leg(3, 'reb')]), self.ctx, NOW))
        self.assertIn('has 3 legs', t.refusal(dict(pick, legs=pick['legs'][:2]), self.ctx, NOW))
        self.assertTrue(gates.longshot_shape(pick, SimpleNamespace(now=NOW)).ok)
        self.assertFalse(gates.longshot_shape(dict(pick, odds=160), SimpleNamespace(now=NOW)).ok)
        self.assertFalse(gates.longshot_shape(dict(pick, selectionMethod='hand'), SimpleNamespace(now=NOW)).ok)
        self.assertEqual(daily_checklist.kind_of(pick), 'double-dip')
        self.assertEqual(receipts.label(pick), 'Double Dip')
        self.assertEqual(ticket_cards.SERIES['double-dip'], 'DOUBLE DIP')
        self.assertEqual(x_post.parlay_head(dict(pick, odds=100), 'NBA'), '🥣 Double Dip +100 (DraftKings)')

    def test_best_uses_the_book_that_can_price_every_leg(self):
        del self.ctx.nba_alternates[('401910002', '2', 'reb', 'FanDuel')]
        pick, held = self.build(self.spec)
        self.assertEqual(pick['book'], 'DraftKings')
        self.assertIn('no stored FanDuel alternate', self.ctx.book_shop['FanDuel'])
        del self.ctx.nba_alternates[('401910002', '2', 'reb', 'DraftKings')]
        pick, held = self.build(self.spec)
        self.assertIsNone(pick)
        self.assertIn('DraftKings: Leg 2', held)
        self.assertIn('FanDuel: Leg 2', held)

    def test_a_tie_stays_at_draftkings(self):
        make = lambda spec: ({'book': spec['book'], 'odds': 120}, None)
        ctx = SimpleNamespace()
        self.assertEqual(t.best_book({}, make, ctx)[0]['book'], 'DraftKings')

    def test_climb_steps_can_shop_too(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'stored_ticket.py').read_text(encoding='utf-8')
        self.assertIn('return best_book(spec, lambda one: build_climb(one, ctx, now), ctx)', source)

    def test_a_seven_am_nba_ticket_releases_before_its_price_expires(self):
        # Dec 1 and 2: tickets admitted near 7:05 AM waited for 9:30 and expired at 9:05, unposted.
        import post_windows
        admitted = datetime(2026, 12, 2, 12, 5, tzinfo=timezone.utc)
        kickoff = '2026-12-03T00:00:00Z'
        ticket = {'family': 'NBA-alts', 'selectionMethod': t.METHOD}
        target = post_windows.private_play_target('NBA', kickoff, ticket) + timedelta(minutes=6)  # latest jitter
        self.assertTrue(post_windows.public_release_open(admitted, target))
        self.assertLess(post_windows.play_due(admitted, target), admitted + t.HOLD)
        # A straight still waits for its own later window.
        straight = post_windows.private_play_target('NBA', kickoff, {'selectionMethod': 'sourced-nba-primary-prop-v1'})
        self.assertEqual(straight, post_windows.target('NBA', kickoff))

    def test_ledger_and_grader_take_a_fanduel_ticket(self):
        import nba_fun_record
        legs, _ = t.price_legs(self.legs, 'FanDuel', self.ctx, NOW)
        pick = {'id': 'NBA-2026-12-06-dd-abc', 'league': 'NBA', 'kind': 'parlays', 'family': 'NBA-alts',
                'title': 'Daily Double at FanDuel', 'selectionMethod': t.METHOD, 'parlayType': 'longshot',
                'parlayStyle': 'daily-double', 'book': 'FanDuel', 'odds': t.combined([l['odds'] for l in legs]),
                'riskUnits': .25, 'gameIds': [l['gameId'] for l in legs], 'firstKickoff': legs[0]['kickoff'],
                'quotedAt': legs[0]['observedAt'], 'expiresAt': stamp(NOW + timedelta(hours=2)),
                'propTicketFingerprint': None, 'publishedAt': stamp(NOW), 'legs': legs}
        self.assertEqual(nba_fun_record.original_row(pick)['book'], 'FanDuel')
        with self.assertRaises(ValueError):          # one book for every leg
            nba_fun_record.original_row(dict(pick, book='DraftKings'))
        seen = []

        def grade(play, final, now):
            seen.append(play['book'])
            return {'result': 'win', 'actual': 9, 'source': 'https://site.api.espn.com/x'}
        finals = {f'40191000{i}': {'season': 2027, 'players': [{'id': str(i), 'team': str(10 + i)}]} for i in (1, 2)}
        won = nba_fun_record.stored_revision(dict(pick), finals, NOW + timedelta(hours=8), grade)
        self.assertEqual(seen, ['FanDuel', 'FanDuel'])
        self.assertEqual(won['result'], 'win')
        self.assertIn('FanDuel NBA rules', won['settlementReason'])

    def test_fanduel_settlement_rules_grade_the_leg(self):
        import nba_prop_settlement
        play = {'book': 'FanDuel', 'league': 'NBA', 'stat': 'reb', 'direction': 'over', 'line': 5.5}
        self.assertEqual(nba_prop_settlement.evaluate(play, {}, NOW)['rulesSource'], nba_prop_settlement.FANDUEL_RULES)


class LowAndSlowStoredClimb(unittest.TestCase):
    """Owner, Dec 11: Low & Slow (run 7). One heavy favorite a day, -450 to -350, main lines welcome."""

    NOW7 = datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc)

    def setUp(self):
        now = self.NOW7
        kick = stamp(now + timedelta(hours=3))
        self.games = {gid: {'id': gid, 'league': 'NFL', 'state': 'pre', 'kickoff': kick, 'season': 2026, 'week': 15,
                            'home': {'id': hid, 'abbreviation': habbr, 'name': hname, 'short': hname},
                            'away': {'id': aid, 'abbreviation': aabbr, 'name': aname, 'short': aname}}
                      for gid, hid, habbr, hname, aid, aabbr, aname in (
                          ('NFL-501', '2', 'BUF', 'Bills', '20', 'NYJ', 'Jets'),
                          ('NFL-502', '8', 'DET', 'Lions', '9', 'CHI', 'Bears'))}

        def lines(home, away):
            return {'retrievedAt': stamp(now - timedelta(minutes=30)),
                    'books': {'fanduel': {'title': 'FanDuel', 'gameMarkets': {'schemaVersion': 1, 'moneyline': {
                        'homePrice': home, 'awayPrice': away, 'observedAt': stamp(now - timedelta(minutes=30))}}}}}
        self.ctx = gates.Context(now=now, games=self.games)
        self.ctx.prop_odds = {'NFL-501': lines(-420, 330), 'NFL-502': lines(-200, 170)}
        for run in range(1, 7):        # runs 1-5 and the Tasting Menu (run 6) all missed
            key = f'old-{run}'
            self.ctx.first[key] = dict(id=key, publishedAt=stamp(now - timedelta(days=20 - run)), parlayType='ladder',
                                       ladder={'run': run, 'step': 1, 'stake': 50, 'fullRollover': run >= 5})
            self.ctx.latest[key] = {'result': 'loss'}
        reason = 'The Bills have won five straight at home and the Jets start a backup quarterback.'
        self.spec = {'book': 'FanDuel', 'why': reason, 'risk': 'A short field turnover could flip a low-scoring game.',
                     'legs': [{'gameId': 'NFL-501', 'team': 'BUF', 'market': 'moneyline', 'reason': reason}]}

    def build(self, spec=None):
        with mock.patch.object(t, 'santa_refusal', return_value=None), \
                mock.patch('passed_today.refusal', return_value=None):
            return t.build_climb(spec or self.spec, self.ctx, self.NOW7)

    def test_a_single_main_line_moneyline_near_minus_420_is_hour_one(self):
        import ladder
        held = ladder.shape_refusal({'legs': [{'alternate': False}], 'odds': -420, 'fullRollover': True,
                                     'climbRun': 7})
        self.assertIsNone(held)
        pick, held = self.build()
        self.assertIsNone(held)
        self.assertEqual((pick['ladder']['run'], pick['ladder']['step'], pick['ladder']['course']), (7, 1, 'Hour 1'))
        self.assertEqual(pick['title'], 'Low & Slow, hour 1')
        self.assertEqual(pick['odds'], -420)
        self.assertEqual(pick['ladder']['payout'], 61.9)

    def test_a_two_leg_ticket_outside_the_band_is_refused(self):
        two = dict(self.spec, legs=[*self.spec['legs'], {'gameId': 'NFL-502', 'team': 'DET', 'market': 'moneyline',
                                                         'reason': 'Detroit is healthy and Chicago lost both tackles.'}])
        pick, held = self.build(two)      # -420 and -200 multiply to about -142
        self.assertIsNone(pick)
        self.assertIn('Low & Slow cook must be priced -450 to -250', held)


class StoredTicketStatRule(unittest.TestCase):
    """Owner, Dec 11: the official stats 48 hours after the game decide an NBA ticket, both ways."""
    KICK = '2026-12-13T00:30:00Z'

    def ledger(self, root, result='win'):
        import boxscores
        import nba_fun_record
        leg = {'gameId': 'NBA-401910001', 'athleteId': '1', 'player': 'Player 1', 'market': 'reb',
               'direction': 'over', 'line': 4.5, 'odds': -300, 'book': 'DraftKings', 'kickoff': self.KICK}
        ticket = {'id': 'NBA-fun-stat-rule', 'type': 'publish', 'selectionMethod': nba_fun_record.STORED,
                  'parlayType': 'longshot', 'book': 'DraftKings', 'odds': 300, 'riskUnits': .25,
                  'gameIds': ['NBA-401910001'], 'firstKickoff': self.KICK, 'quotedAt': '2026-12-12T20:00:00Z',
                  'publishedAt': '2026-12-12T21:00:00Z', 'legs': [leg]}
        rows = [ticket, {'id': ticket['id'], 'type': 'settle', 'result': result, 'units': .75,
                         'settledAt': '2026-12-13T04:00:00Z', 'actual': 'Player 1: 5 rebounds (win)'}]
        boxscores.append(Path(root) / nba_fun_record.PATH, rows)
        return ticket

    def test_a_settled_ticket_takes_a_dated_correction_from_the_48_hour_stats(self):
        import boxscores
        import nba_fun_record
        outcome = {'result': 'loss'}
        grade = lambda play, final, now: {'result': outcome['result'], 'actual': 4, 'source': 'https://site.api.espn.com/x'}
        finals = {'401910001': {'season': 2027, 'players': [{'id': '1', 'team': '11'}],
                                'teams': {'11': {'abbr': 'AAA', 'home': False}, '12': {'abbr': 'BBB', 'home': True}}}}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(nba_fun_record, 'delivery', return_value={'xAt': 'x'}):
            self.ledger(folder)
            kick = datetime(2026, 12, 13, 0, 30, tzinfo=timezone.utc)
            self.assertEqual(nba_fun_record.settle_stored(folder, [], finals, kick + timedelta(hours=30), grade), 0,
                             'no correction before the 48-hour read')
            at = kick + timedelta(hours=52)
            self.assertEqual(nba_fun_record.settle_stored(folder, [], finals, at, grade), 1)
            row = nba_fun_record.rows(folder, at)['NBA-fun-stat-rule']
            self.assertEqual((row['result'], row['units'], row['correctedAt']), ('loss', -.25, gates.stamp(at)))
            self.assertEqual(row['settlementCorrection']['previousResult'], 'win')
            self.assertEqual(len(boxscores.read_store(Path(folder) / nba_fun_record.PATH)), 3, 'append-only')
            self.assertEqual(nba_fun_record.settle_stored(folder, [], finals, at + timedelta(hours=1), grade), 0)
            outcome['result'] = 'win'
            self.assertEqual(nba_fun_record.settle_stored(folder, [], finals, kick + timedelta(hours=80), grade), 0,
                             'a day past the read the grade is final')

    def test_a_ticket_leg_carries_its_game_to_the_injury_check(self):
        import nba_fun_record
        import nba_prop_release
        seen = []
        final = {'season': 2027, 'source': 'https://site.api.espn.com/x', 'players': [{'id': '1', 'team': '11'}],
                 'teams': {'11': {'abbr': 'AAA', 'home': False}, '12': {'abbr': 'BBB', 'home': True}}}
        leg = {'gameId': 'NBA-401910001', 'kickoff': self.KICK}
        game = nba_fun_record.final_game(final, leg)
        self.assertEqual((game['teams']['away']['abbreviation'], game['teams']['home']['abbreviation']), ('AAA', 'BBB'))
        play = {'eventId': 'NBA-401910001', 'athleteId': '1', 'kickoff': self.KICK, 'season': 2027,
                'player': 'Player 1', 'game': game}
        def check(game, player, now):
            seen.append((game['away']['abbreviation'], game['home']['abbreviation'], player))
            return {'checked': True, 'facts': [], 'dropped': []}
        with tempfile.TemporaryDirectory() as folder:
            review = nba_prop_release.injury_review(play, final, datetime(2026, 12, 13, 4, tzinfo=timezone.utc),
                                                    root=Path(folder), check=check)
        self.assertEqual(seen, [('AAA', 'BBB', 'Player 1')])
        self.assertEqual(review['status'], 'no-injury')
        captured = []
        ticket = {'id': 't', 'legs': [dict(leg, athleteId='1', market='reb', direction='over', line=4.5, odds=-300,
                                           book='DraftKings', player='Player 1')],
                  'quotedAt': '2026-12-12T20:00:00Z', 'publishedAt': '2026-12-12T21:00:00Z', 'odds': -300}
        nba_fun_record.stored_revision(ticket, {'401910001': final}, datetime(2026, 12, 13, 4, tzinfo=timezone.utc),
                                       lambda play, final, now: captured.append(play) or None)
        self.assertEqual(captured[0]['game'], game)
