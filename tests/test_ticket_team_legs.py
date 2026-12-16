"""Sides and moneylines on tickets, mixed with player props (owner, Dec 2)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import boxscores
import gates
import nba_alt_spreads as alt
import nba_fun_record
import parlay_caption
import slip_links
import stored_ticket as t

NOW = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)
REASON = 'Won nine of ten at home and the other side is missing both centers.'


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


class NBATeamLegs(unittest.TestCase):
    def setUp(self):
        kick = stamp(NOW + timedelta(hours=4))
        teams = {'home': {'id': '3', 'abbreviation': 'NO', 'name': 'New Orleans Pelicans', 'shortName': 'Pelicans'},
                 'away': {'id': '13', 'abbreviation': 'LAL', 'name': 'Los Angeles Lakers', 'shortName': 'Lakers'}}
        self.games = {f'NBA-40191000{i}': dict(id=f'NBA-40191000{i}', league='NBA', state='pre', kickoff=kick, **teams)
                      for i in (1, 2, 3)}
        row = {'eventId': '401910001', 'book': 'DraftKings', 'retrievedAt': stamp(NOW - timedelta(minutes=30)),
               'current': {'away': {'moneyline': -359, 'spreadLine': -8.5, 'spreadPrice': -107},
                           'home': {'moneyline': 286, 'spreadLine': 8.5, 'spreadPrice': -113}}}
        second = dict(row, eventId='401910002')
        props = [dict(eventId='NBA-401910003', athleteId='9', stat='ast', book='DraftKings', name='Player Nine',
                      team='13', line=6.5, over=-187, under=150, sourceAt=stamp(NOW - timedelta(minutes=30)),
                      currentRole={'games': 6, 'medianMinutes': 34}, hold=None)]
        self.ctx = SimpleNamespace(now=NOW, games=self.games, names={}, prop_odds={}, nba_rows=props, nba_game_lines={
            ('401910001', 'DraftKings'): (gates.when(row['retrievedAt']), row),
            ('401910002', 'DraftKings'): (gates.when(row['retrievedAt']), second)}, nba_alt_spreads={})
        self.legs = [{'gameId': 'NBA-401910001', 'team': 'LAL', 'market': 'moneyline', 'reason': REASON},
                     {'gameId': 'NBA-401910002', 'team': 'Lakers', 'market': 'spread', 'reason': REASON},
                     {'gameId': 'NBA-401910003', 'athleteId': '9', 'market': 'ast', 'direction': 'over', 'reason': REASON}]

    def price(self, *legs):
        return t.price_legs(list(legs) or self.legs, 'DraftKings', self.ctx, NOW)

    def test_a_ticket_mixes_a_moneyline_a_spread_and_a_player(self):
        legs, held = self.price()
        self.assertIsNone(held)
        self.assertEqual([leg['title'] for leg in legs], ['Lakers moneyline', 'Lakers -8.5', 'Player Nine 7+ assists'])
        self.assertEqual([leg['odds'] for leg in legs], [-359, -107, -187])
        self.assertEqual((legs[0]['direction'], legs[0]['team'], legs[0]['marketType']), ('away', '13', 'moneyline'))
        again, held = t.price_legs([dict(leg, odds=None) for leg in legs], 'DraftKings', self.ctx, NOW)
        self.assertIsNone(held, 'the send recheck prices the saved legs the same way')
        self.assertEqual(again, legs)

    def test_a_wrong_team_old_price_or_moved_spread_is_refused(self):
        self.assertIn('one of the two teams', self.price(dict(self.legs[0], team='BOS'))[1])
        self.assertIn('no alternates stored yet, run scripts/nba_alt_shop.py --spreads',
                      self.price(dict(self.legs[1], line=-7.5))[1])
        self.assertIn('specific reason', self.price(dict(self.legs[0], reason='Good team'))[1])
        self.assertIn('no stored FanDuel moneyline', t.price_legs(self.legs[:1], 'FanDuel', self.ctx, NOW)[1])
        seen, row = self.ctx.nba_game_lines[('401910001', 'DraftKings')]
        self.ctx.nba_game_lines[('401910001', 'DraftKings')] = (NOW - timedelta(hours=5), row)
        self.assertIn('needs renewal', self.price(self.legs[0])[1])

    def ladder(self, minutes=20, book='DraftKings'):
        seen = stamp(NOW - timedelta(minutes=minutes))
        spread = {'home': 8.5, 'homePrice': -113, 'awayPrice': -107, 'observedAt': seen, 'alternates': [
            {'home': 5.5, 'homePrice': 145, 'awayPrice': -190, 'observedAt': seen},
            {'home': 6.0, 'homePrice': 138, 'awayPrice': -180, 'observedAt': seen},
            {'home': 3.5, 'homePrice': 210, 'awayPrice': -277, 'observedAt': seen},
            {'home': 11.5, 'homePrice': -168, 'awayPrice': 130, 'observedAt': seen}]}
        self.ctx.nba_alt_spreads[('401910002', book)] = (gates.when(seen), {'eventId': '401910002', 'book': book,
                                                                           'spread': spread})

    def test_an_alternate_spread_uses_the_books_own_stored_price(self):
        self.ladder()
        legs, held = self.price(dict(self.legs[1], line=-3.5))
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds'], legs[0]['line'], legs[0]['alternate']),
                         ('Lakers -3.5', -277, -3.5, True))
        self.assertEqual(t.price_legs([dict(legs[0], odds=None)], 'DraftKings', self.ctx, NOW), (legs, None))
        self.assertEqual(self.price(dict(self.legs[1], team='Pelicans', line=11.5))[0][0]['odds'], -168)
        self.assertFalse(self.price(dict(self.legs[1], line=-8.5))[0][0]['alternate'], 'the main number is not an alternate')
        wanted = slip_links.wanted({'league': 'NBA', 'book': 'DraftKings', 'legs': legs})
        self.assertEqual((wanted[0]['line'], wanted[0]['alternate']), (-3.5, True))

    def test_an_alternate_that_is_missing_whole_old_or_off_the_main_line_is_refused(self):
        self.ladder()
        self.assertIn('-3.5 -277, -5.5 -190', self.price(dict(self.legs[1], line=-4.5))[1], 'the desk sees what is offered')
        self.assertIn('no stored DraftKings spread at -6', self.price(dict(self.legs[1], line=-6))[1])
        seen, row = self.ctx.nba_game_lines[('401910002', 'DraftKings')]
        moved = {'away': {'spreadLine': -2.5, 'spreadPrice': -110}, 'home': {'spreadLine': 2.5, 'spreadPrice': -110}}
        self.ctx.nba_game_lines[('401910002', 'DraftKings')] = (seen, dict(row, current=moved))
        self.assertIn('read the alternates again', self.price(dict(self.legs[1], line=-3.5))[1])
        self.ctx.nba_game_lines[('401910002', 'DraftKings')] = (seen, row)
        self.ladder(minutes=300)
        self.assertIn('alternate spread needs renewal', self.price(dict(self.legs[1], line=-3.5))[1])

    def test_fanduel_is_priced_from_its_own_read(self):
        self.ladder(book='FanDuel')
        price = lambda **leg: t.price_legs([dict(self.legs[1], **leg)], 'FanDuel', self.ctx, NOW)
        self.assertEqual(price()[0][0]['title'], 'Lakers -8.5')
        self.assertEqual(price(line=-5.5)[0][0]['odds'], -190)
        self.assertIn('no stored FanDuel spread', price(gameId='NBA-401910001')[1])

    def test_a_game_line_may_repeat_but_a_player_goes_in_one_place_a_day(self):
        legs, _ = self.price()
        ticket = {'id': 'new', 'legs': legs}
        self.assertEqual(t.exposures(ticket), {('NBA-401910001', 'line'), ('NBA-401910002', 'line'), ('NBA-401910003', '9')})
        other = {'id': 'old', 'legs': [dict(legs[1])]}
        ctx = SimpleNamespace(first={'old': other}, latest={})
        self.assertIsNone(t.overlap_refusal(ticket, ctx), 'owner, Dec 16: a game line may sit on two tickets')
        self.assertIn('this game line', t.overlap_refusal(ticket, ctx, lines=True), 'Secret Santa keeps its games')
        player = SimpleNamespace(first={'p': {'legs': [dict(legs[2])]}}, latest={})
        self.assertIn('this player', t.overlap_refusal(ticket, player))

    def pick(self, legs):
        return {'id': 'NBA-2026-12-06-fun-abc', 'league': 'NBA', 'kind': 'parlays', 'family': 'NBA-alts',
                'title': '3-leg fun ticket at DraftKings', 'selectionMethod': t.METHOD, 'parlayType': 'longshot',
                'parlayStyle': 'stored-fun', 'book': 'DraftKings', 'odds': t.combined([leg['odds'] for leg in legs]),
                'riskUnits': .25, 'gameIds': [leg['gameId'] for leg in legs], 'firstKickoff': legs[0]['kickoff'],
                'quotedAt': legs[0]['observedAt'], 'expiresAt': stamp(NOW + timedelta(hours=2)),
                'propTicketFingerprint': None, 'publishedAt': stamp(NOW), 'legs': legs}

    def final(self, lakers, pelicans):
        return {'season': 2027, 'source': 'https://site.api.espn.com/x', 'players': [{'id': '9', 'team': '13'}],
                'teams': {'13': {'abbr': 'LAL', 'home': False, 'score': lakers},
                          '3': {'abbr': 'NO', 'home': True, 'score': pelicans}}}

    def test_the_ledger_keeps_team_legs_and_grades_them_from_the_final_score(self):
        legs, _ = self.price()
        row = nba_fun_record.original_row(self.pick(legs))
        self.assertEqual((row['legs'][0]['team'], row['legs'][0]['title']), ('13', 'Lakers moneyline'))
        self.assertNotIn('athleteId', row['legs'][0])
        self.assertEqual(row['legs'][2]['athleteId'], '9')
        grade = lambda play, final, now: {'result': 'win', 'actual': 8, 'source': final['source']}
        later = NOW + timedelta(hours=8)
        ticket = dict(row, odds=self.pick(legs)['odds'])
        def settle(first, second):
            finals = {'401910003': self.final(110, 100)}
            finals.update({key: score for key, score in (('401910001', first), ('401910002', second)) if score})
            return nba_fun_record.stored_revision(ticket, finals, later, grade)
        self.assertIsNone(settle(self.final(110, 100), None), 'an unfinished game leaves the ticket open')
        won = settle(self.final(110, 100), self.final(110, 100))
        self.assertEqual((won['result'], won['settlementLegResults'], won['settlementLegActuals']),
                         ('win', ['win'] * 3, [10, 10, 8]))
        self.assertIn('Lakers moneyline: won by 10 (win); Lakers -8.5: won by 10 (win)', won['actual'])
        lost = settle(self.final(110, 100), self.final(108, 100))
        self.assertEqual((lost['result'], lost['units']), ('loss', -.25))
        self.assertIn('Lakers -8.5: won by 8 (loss)', lost['actual'])
        ticket['legs'] = [ticket['legs'][0], dict(ticket['legs'][1], line=-8.0, title='Lakers -8'), ticket['legs'][2]]
        pushed = settle(self.final(110, 100), self.final(108, 100))
        self.assertEqual((pushed['result'], pushed['settledOdds']), ('win', t.combined([-359, -187])))

    def test_a_scoreboard_that_disagrees_about_home_and_away_never_grades(self):
        legs, _ = self.price()
        flipped = self.final(110, 100)
        flipped['teams']['13']['home'], flipped['teams']['3']['home'] = True, False
        self.assertEqual(nba_fun_record.grade_team(legs[0], flipped), (None, None))

    def test_captions_and_the_slip_link_know_a_team_leg(self):
        legs, _ = self.price()
        self.assertEqual([parlay_caption.compact_prop(leg) for leg in legs],
                         ['Lakers ML', 'Lakers -8.5', 'Player Nine O6.5 ast'])
        wanted = slip_links.wanted({'league': 'NBA', 'book': 'DraftKings', 'legs': legs})
        self.assertEqual([(leg['market'], leg['side'], leg['name']) for leg in wanted[:2]],
                         [('moneyline', 'away', 'lakers'), ('point_spread', 'away', 'lakers')])
        row = {'sportsbook': 'draftkings', 'league': 'nba', 'is_live': False, 'is_active': True,
               'market_type': 'point_spread', 'selection_type': 'away', 'line': -8.5,
               'home_team': 'New Orleans Pelicans', 'away_team': 'Los Angeles Lakers',
               'event_start_time': legs[1]['kickoff']}
        self.assertTrue(slip_links.exact(row, wanted[1]))
        self.assertFalse(slip_links.exact(dict(row, line=-7.5), wanted[1]))
        self.assertFalse(slip_links.exact(dict(row, selection_type='home'), wanted[1]))
        hornets = dict(wanted[1], name='nets')
        self.assertFalse(slip_links.exact(dict(row, away_team='Charlotte Hornets'), hornets))


class FootballTeamLegs(unittest.TestCase):
    def setUp(self):
        game = {'id': 'NFL-1', 'league': 'NFL', 'state': 'pre', 'kickoff': stamp(NOW + timedelta(hours=3)),
                'home': {'id': '14', 'abbreviation': 'LAR', 'short': 'Rams', 'name': 'Los Angeles Rams'},
                'away': {'id': '6', 'abbreviation': 'DAL', 'short': 'Cowboys', 'name': 'Dallas Cowboys'},
                'market': {'provider': 'DraftKings', 'spread': '-2.5', 'homeML': '-140', 'awayML': '+118'},
                'marketRetrievedAt': stamp(NOW - timedelta(minutes=50))}
        books = {'fanduel': {'title': 'FanDuel', 'updatedAt': stamp(NOW - timedelta(hours=1)),
                             'spread': {'home': -2.5, 'homePrice': -112, 'awayPrice': -108}}}
        self.ctx = SimpleNamespace(now=NOW, games={'NFL-1': game}, names={}, prop_odds={},
                                   odds={'NFL-1': {'books': books}})

    def price(self, book, **leg):
        return t.price_legs([dict({'gameId': 'NFL-1', 'team': 'DAL', 'reason': REASON}, **leg)], book, self.ctx, NOW)

    def test_prices_the_stored_spread_and_moneyline(self):
        legs, held = self.price('FanDuel', market='spread')
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds'], legs[0]['line']), ('Cowboys +2.5', -108, 2.5))
        legs, held = self.price('DraftKings', market='moneyline', team='Rams')
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds']), ('Rams moneyline', -140))
        self.assertIn('no stored FanDuel moneyline', self.price('FanDuel', market='moneyline')[1])

    def test_a_fanduel_moneyline_comes_from_the_football_capture(self):
        seen = stamp(NOW - timedelta(minutes=30))
        markets = {'schemaVersion': 1, 'moneyline': {'homePrice': -142, 'awayPrice': 120, 'observedAt': seen}}
        self.ctx.prop_odds['NFL-1'] = {'retrievedAt': seen, 'books': {'fanduel': {'gameMarkets': markets}}}
        legs, held = self.price('FanDuel', market='moneyline', team='Rams')
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds'], legs[0]['book']), ('Rams moneyline', -142, 'FanDuel'))
        self.assertEqual(self.price('DraftKings', market='moneyline', team='Rams')[0][0]['odds'], -140)
        markets['moneyline']['observedAt'] = stamp(NOW - timedelta(hours=7))
        self.assertIn('needs renewal', self.price('FanDuel', market='moneyline', team='Rams')[1])
        self.ctx.games['NFL-1']['market'] = None             # a small-school game ESPN has no price for
        markets['moneyline']['observedAt'] = seen
        self.ctx.prop_odds['NFL-1']['books']['draftkings'] = {'gameMarkets': markets}
        self.assertEqual(self.price('DraftKings', market='moneyline', team='Rams')[0][0]['odds'], -142)

    def test_an_alternate_football_spread_comes_from_the_same_capture(self):
        seen = stamp(NOW - timedelta(minutes=30))
        self.ctx.prop_odds['NFL-1'] = {'retrievedAt': seen, 'books': {'fanduel': {'gameMarkets': {'schemaVersion': 1, 'spread': {
            'home': -2.5, 'homePrice': -112, 'awayPrice': -108, 'observedAt': seen, 'alternates': [
                {'home': -7.5, 'homePrice': 200, 'awayPrice': -255, 'observedAt': seen}]}}}}}
        legs, held = self.price('FanDuel', market='spread', line=7.5)
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds'], legs[0]['alternate']), ('Cowboys +7.5', -255, True))
        self.assertIn('main +2.5; alternates +7.5 -255', self.price('FanDuel', market='spread', line=9.5)[1])

    def test_a_game_only_the_prop_capture_prices_still_has_its_spreads(self):
        seen = stamp(NOW - timedelta(minutes=30))
        del self.ctx.odds['NFL-1']                          # the FCS playoffs, December 5
        self.ctx.prop_odds['NFL-1'] = {'retrievedAt': seen, 'books': {'draftkings': {'gameMarkets': {'schemaVersion': 1, 'spread': {
            'home': -7, 'homePrice': -115, 'awayPrice': -108, 'observedAt': seen, 'alternates': [
                {'home': -3.5, 'homePrice': -175, 'awayPrice': 135, 'observedAt': seen}]}}}}}
        legs, held = self.price('DraftKings', market='spread', team='Rams', line=-3.5)
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds']), ('Rams -3.5', -175))
        self.assertIn('half-point', self.price('DraftKings', market='spread', team='Rams')[1])
        self.assertIn('no stored FanDuel spread', self.price('FanDuel', market='spread')[1])

    def test_the_newer_of_the_two_reads_prices_a_main_spread(self):
        # Dec 5: the game-line read was from 4 PM the day before, the prop capture from 4 AM; the lotto was held.
        self.ctx.odds['NFL-1']['books']['fanduel']['updatedAt'] = stamp(NOW - timedelta(hours=14))
        self.assertIn('needs renewal', self.price('FanDuel', market='spread')[1])
        seen = stamp(NOW - timedelta(minutes=30))
        self.ctx.prop_odds['NFL-1'] = {'retrievedAt': seen, 'books': {'fanduel': {'gameMarkets': {'schemaVersion': 1, 'spread': {
            'home': -3.5, 'homePrice': -105, 'awayPrice': -115, 'observedAt': seen}}}}}
        legs, held = self.price('FanDuel', market='spread')
        self.assertIsNone(held)
        self.assertEqual((legs[0]['title'], legs[0]['odds'], legs[0]['observedAt']), ('Cowboys +3.5', -115, seen))
        # An older capture never replaces a newer game-line read.
        self.ctx.odds['NFL-1']['books']['fanduel']['updatedAt'] = stamp(NOW - timedelta(minutes=5))
        self.assertEqual(self.price('FanDuel', market='spread')[0][0]['title'], 'Cowboys +2.5')
        self.assertFalse(t.read_later(None, seen))
        self.assertTrue(t.read_later(seen, None))

    def test_a_whole_number_football_spread_could_push(self):
        self.ctx.odds['NFL-1']['books']['fanduel']['spread']['home'] = -3
        self.assertIn('half-point', self.price('FanDuel', market='spread')[1])

    def test_the_football_grader_reads_the_saved_leg(self):
        import run
        leg = self.price('FanDuel', market='spread')[0][0]
        game = {'home': {'short': 'Rams', 'score': 24}, 'away': {'short': 'Cowboys', 'score': 22}}
        self.assertEqual(run.grade_game_pick(run.leg_pick(leg), game)[0], 'win')
        self.assertEqual(run.grade_game_pick(run.leg_pick(self.price('DraftKings', market='moneyline')[0][0]), game)[0], 'loss')


class ReadingAlternateSpreads(unittest.TestCase):
    """scripts/nba_alt_shop.py --spreads, against rows shaped like the feed's on Dec 2."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root, self.calls = Path(self.folder.name), []
        self.kick = stamp(NOW + timedelta(hours=4))
        game = lambda event, home, away: {
            'providerId': event, 'id': f'NBA-{event}', 'kickoff': self.kick, 'status': 'scheduled', 'season': 2027,
            'seasonType': 'regular-season', 'teams': {'home': home, 'away': away}}
        team = lambda name, short, number: {'id': number, 'name': name, 'shortName': short, 'abbreviation': short[:3].upper()}
        (self.root / 'slate.json').write_text(json.dumps({'games': [
            game('1', team('Oklahoma City Thunder', 'Thunder', '25'), team('Brooklyn Nets', 'Nets', '17')),
            game('2', team('Charlotte Hornets', 'Hornets', '30'), team('LA Clippers', 'Clippers', '12'))]}))
        (self.root / 'alt-coverage.json').write_text(json.dumps({'events': {'1': {'sharpEventId': 'okc'}, '2': {'sharpEventId': 'cha'}}}))

    def rows(self, book, home, away, names, rungs, main, event):
        out = []
        for line, home_price, away_price in rungs:
            for side, price, number in (('home', home_price, line), ('away', away_price, -line)):
                out.append({'league': 'nba', 'sportsbook': book, 'event_id': event, 'market_type': 'point_spread',
                            'home_team': home, 'away_team': away, 'selection': names[side == 'away'], 'selection_type': side,
                            'odds_american': price, 'line': number, 'event_start_time': self.kick, 'is_live': False,
                            'is_active': True, 'is_main_line': line == main, 'timestamp': stamp(NOW - timedelta(minutes=1))})
        return out

    def test_both_books_are_stored_from_one_read_and_price_a_leg(self):
        okc = [(-12.5, -110, -110), (-9.5, -160, 125), (-5.5, -277, 210), (-4.5, -240, 190)]    # the last one is out of order
        rows = (self.rows('draftkings', 'Oklahoma City Thunder', 'Brooklyn Nets', ('OKC Thunder', 'BKN Nets'), okc, -12.5, 'okc')
                + self.rows('fanduel', 'Oklahoma City Thunder', 'Brooklyn Nets', ('Oklahoma City Thunder', 'Brooklyn Nets'),
                            okc[:3], -12.5, 'okc')
                + self.rows('draftkings', 'Charlotte Hornets', 'Los Angeles Clippers', ('CHA Hornets', 'LA Clippers'),
                            [(3.5, -110, -110), (7.5, -210, 160)], 3.5, 'cha'))

        def fetch(path, key, **params):
            self.calls.append(params)
            return {'data': rows, 'pagination': {}}
        result = alt.shop(['NBA-1', '2', '9'], NOW, self.root, fetch, lambda seconds: None, 'k')
        self.assertEqual((result['requests'], result['captured'], result['unread']), (1, 3, []))
        self.assertEqual(result['held'], {'9': 'not an upcoming NBA game on the stored slate'})
        self.assertEqual((self.calls[0]['event_id'], self.calls[0]['sportsbook']), ('okc,cha', 'draftkings,fanduel'))
        self.assertEqual(result['spreads']['1 DraftKings']['home'], '-5.5 -277, -9.5 -160, -12.5 -110')
        stored = alt.latest(self.root, NOW)
        self.assertEqual(set(stored), {('1', 'DraftKings'), ('1', 'FanDuel'), ('2', 'DraftKings')})
        self.assertEqual(boxscores.verify(self.root / alt.FOLDER), [])
        slate = json.loads((self.root / 'slate.json').read_text())['games'][0]
        ctx = SimpleNamespace(now=NOW, games={'NBA-1': dict(slate, league='NBA', **slate['teams'])}, nba_game_lines={},
                              nba_alt_spreads=stored)
        leg = {'gameId': 'NBA-1', 'team': 'OKC', 'direction': 'home', 'market': 'spread', 'line': -5.5, 'reason': REASON}
        self.assertEqual([t.price_legs([leg], book, ctx, NOW)[0][0]['title'] for book in t.BOOKS], ['Thunder -5.5'] * 2)

    def test_a_read_cut_short_drops_the_half_read_book(self):
        first = self.rows('draftkings', 'Oklahoma City Thunder', 'Brooklyn Nets', ('OKC Thunder', 'BKN Nets'),
                          [(-12.5, -110, -110), (-5.5, -277, 210)], -12.5, 'okc')
        second = self.rows('fanduel', 'Oklahoma City Thunder', 'Brooklyn Nets', ('Oklahoma City Thunder', 'Brooklyn Nets'),
                           [(-12.5, -110, -110), (-5.5, -277, 210)], -12.5, 'okc')

        def fetch(path, key, **params):
            self.calls.append(params)
            return {'data': first + second, 'pagination': {'has_more': True, 'next_cursor': str(len(self.calls))}}
        result = alt.shop(['1'], NOW, self.root, fetch, lambda seconds: None, 'k')
        self.assertEqual(result['requests'], alt.READS)
        self.assertEqual(list(result['spreads']), ['1 DraftKings'])
        self.assertEqual(alt.shop(['1'], NOW, self.root, fetch, lambda seconds: None, '')['requests'], 0)


if __name__ == '__main__':
    unittest.main()
