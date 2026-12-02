"""Sides and moneylines on tickets, mixed with player props (owner, Dec 2)."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gates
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
            ('401910002', 'DraftKings'): (gates.when(row['retrievedAt']), second)})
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
        self.assertIn('-8.5 now, not -7.5', self.price(dict(self.legs[1], line=-7.5))[1])
        self.assertIn('specific reason', self.price(dict(self.legs[0], reason='Good team'))[1])
        self.assertIn('no stored FanDuel moneyline', t.price_legs(self.legs[:1], 'FanDuel', self.ctx, NOW)[1])
        seen, row = self.ctx.nba_game_lines[('401910001', 'DraftKings')]
        self.ctx.nba_game_lines[('401910001', 'DraftKings')] = (NOW - timedelta(hours=5), row)
        self.assertIn('needs renewal', self.price(self.legs[0])[1])

    def test_one_game_line_goes_in_one_place_a_day(self):
        legs, _ = self.price()
        ticket = {'id': 'new', 'legs': legs}
        self.assertEqual(t.exposures(ticket), {('NBA-401910001', 'line'), ('NBA-401910002', 'line'), ('NBA-401910003', '9')})
        other = {'id': 'old', 'legs': [dict(legs[1])]}
        ctx = SimpleNamespace(first={'old': other}, latest={})
        self.assertIn('this game line', t.overlap_refusal(ticket, ctx))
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

    def test_a_whole_number_football_spread_could_push(self):
        self.ctx.odds['NFL-1']['books']['fanduel']['spread']['home'] = -3
        self.assertIn('half-point', self.price('FanDuel', market='spread')[1])

    def test_the_football_grader_reads_the_saved_leg(self):
        import run
        leg = self.price('FanDuel', market='spread')[0][0]
        game = {'home': {'short': 'Rams', 'score': 24}, 'away': {'short': 'Cowboys', 'score': 22}}
        self.assertEqual(run.grade_game_pick(run.leg_pick(leg), game)[0], 'win')
        self.assertEqual(run.grade_game_pick(run.leg_pick(self.price('DraftKings', market='moneyline')[0][0]), game)[0], 'loss')


if __name__ == '__main__':
    unittest.main()
