import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import secret_santa_ticket as s

NOW = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def capture(name, market, line, over, under, alternates=()):
    return {'retrievedAt': stamp(NOW - timedelta(minutes=30)),
            'books': {'draftkings': {'markets': {market: {name: {
                'line': line, 'over': over, 'under': under,
                'alternates': [{'line': a, 'over': p} for a, p in alternates]}}}}}}


REVIEW = {'workload': 'Nineteen or more carries in each of his last three games in this role.',
          'availability': 'No designation on the final injury report.', 'matchup': 'Indoors against a soft run defense.',
          'countercase': 'An early deficit could cut his carries.', 'roleSource': 'https://www.espn.com/nfl/depth',
          'matchupSource': 'https://www.espn.com/nfl/stats', 'availabilitySource': 'https://www.espn.com/nfl/injuries'}


def ranked_finals(teams=16):
    """Finals in why_facts' shape where team i gives up 100 - i rushing yards and 50 - i catches a game: team 0 the
    most, the last the least. The fixture opponents (2 and 4) sit in the middle; 8 to 15 are the 8 stingiest."""
    games = []
    for round_ in range(3):
        for i in range(teams // 2):
            a, b = str(i), str(teams // 2 + (i + round_) % (teams // 2))
            row = lambda me, them: {'id': f'p{me}', 'team': me, 'group': '',
                                    'stats': {'rushYds': 100 - int(them), 'rec': 50 - int(them)}}
            games.append({'kickoff': f'2026-11-0{round_ + 1}T18:00Z', 'season': 2026, 'teams': {a: a, b: b},
                          'players': [row(a, b), row(b, a)]})
    return games


class SecretSantaTicket(unittest.TestCase):
    def setUp(self):
        import pick_check
        finals = mock.patch.object(pick_check, 'league_finals', return_value=ranked_finals())
        finals.start()
        self.addCleanup(finals.stop)
        kick = stamp(NOW + timedelta(hours=3))
        self.ctx = SimpleNamespace(
            now=NOW, names={'11': 'Ann Able', '22': 'Ben Bell'}, player_team={'11': '1', '22': '3'},
            games={'NFL-101': {'id': 'NFL-101', 'league': 'NFL', 'state': 'pre', 'kickoff': kick,
                               'home': {'id': '1', 'name': 'Falcons'}, 'away': {'id': '2', 'name': 'Vikings'}},
                   'NFL-102': {'id': 'NFL-102', 'league': 'NFL', 'state': 'pre', 'kickoff': kick,
                               'home': {'id': '3', 'name': 'Jets'}, 'away': {'id': '4', 'name': 'Dolphins'}}},
            prop_odds={'NFL-101': capture('Ann Able', 'rushYds', 74.5, -115, -105, [(59.5, -500)]),
                       'NFL-102': capture('Ben Bell', 'rec', 4.5, -110, -110, [(2.5, -600)])})
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.built = Path(temp.name) / 'secret-santa.json'
        self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': None, 'closed': False}))
        patcher = mock.patch.object(s, 'BUILT', self.built)
        patcher.start()
        self.addCleanup(patcher.stop)

    def spec(self, legs):
        return {'book': 'DraftKings', 'reason': 'Two featured roles at numbers well under what they usually reach.',
                'legs': legs}

    def leg(self, game, athlete, stat, line):
        return {'gameId': game, 'athleteId': athlete, 'stat': stat, 'side': 'over', 'line': line, 'review': REVIEW}

    def test_an_over_into_one_of_the_eight_stingiest_defenses_is_refused(self):
        spec = self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)])
        self.assertIsNone(s.build(spec, self.ctx, NOW)[1])            # the Vikings (2) rank 3rd most allowed
        self.ctx.games['NFL-101']['away']['id'] = '15'                # 16th of 16: one of the 8 stingiest
        entry, held = s.build(spec, self.ctx, NOW)
        self.assertIsNone(entry)
        self.assertIn('Leg 1: An over into a stingy defense', held)
        under = dict(self.leg('NFL-101', '11', 'rushYds', 74.5), side='under')
        self.assertIsNone(s.build(self.spec([under]), self.ctx, NOW)[1], 'unders pass')

    def test_two_players_multiply_their_stored_prices(self):
        entry, held = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5),
                                         self.leg('NFL-102', '22', 'rec', 2.5)]), self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual(entry['odds'], -250)                 # 1.2 x 1.1667 = 1.4 across two games
        self.assertNotIn('format', entry)
        self.assertEqual([leg['selection'] for leg in entry['legs']], ['Ann Able 60+ rushing yards', 'Ben Bell 3+ receptions'])
        self.assertEqual(entry['legs'][0]['teamId'], '1')
        self.assertTrue(entry['quoteVerified'] and entry['unboosted'])
        self.assertIn('multiplied', entry['quoteSource'])

    def test_the_step_carries_the_same_line_at_draftkings_as_a_button(self):
        entry, _ = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5),
                                      self.leg('NFL-102', '22', 'rec', 2.5)]), self.ctx, NOW)
        url, asked = 'https://sportsbook.draftkings.com/?outcomes=0QA1%232_13L4Q1Q20+0QA3%234_13L4Q1Q20', []

        def link(play):
            asked.append(play)
            return url
        self.assertEqual(s.with_button(entry, link)['slipUrl'], url)
        self.assertEqual([(leg['player'], leg['stat'], leg['line']) for leg in asked[0]['legs']],
                         [('Ann Able', 'rushYds', 59.5), ('Ben Bell', 'rec', 2.5)])
        import slip_links
        self.assertEqual([leg['name'] for leg in slip_links.wanted(asked[0])], ['annable', 'benbell'])
        self.assertIs(s.with_button(entry, lambda play: None, lambda play: (None, None, None)), entry)

    def test_a_single_and_the_price_floor(self):
        entry, held = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5)]), self.ctx, NOW)
        self.assertIn('-270 or better', held)                 # -500 alone is too short
        entry, held = s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)]), self.ctx, NOW)
        self.assertIsNone(held)
        self.assertEqual((entry['format'], entry['odds']), ('single-player-rollover-v1', -115))

    def test_a_player_already_on_the_daily_card_is_refused(self):
        ticket = {'id': 'NFL-dd', 'legs': [{'gameId': 'NFL-101', 'athleteId': '11'}]}
        spec = self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)])
        self.ctx.risk_external = {'NFL-dd': ticket}
        entry, held = s.build(spec, self.ctx, NOW)
        self.assertIsNone(entry)
        self.assertIn('Ann Able: NFL-dd already has this player today', held)
        straight = {'id': 'NFL-single', 'gameIds': ['NFL-101'], 'athleteId': '11'}
        self.ctx.risk_external, self.ctx.first = {}, {'NFL-single': straight}
        self.assertIn('pick a different player for Secret Santa', s.build(spec, self.ctx, NOW)[1])
        self.ctx.first = {}
        self.assertIsNone(s.build(spec, self.ctx, NOW)[1])

    def test_open_step_same_game_and_unlisted_line_hold(self):
        self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': {'odds': -250}}))
        self.assertIn('still open', s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)]), self.ctx, NOW)[1])
        self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': None}))
        self.assertIn('different games', s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5)] * 2),
                                                 self.ctx, NOW)[1])
        self.assertIn('no stored price', s.build(self.spec([self.leg('NFL-101', '11', 'rushYds', 49.5)]), self.ctx, NOW)[1])

    def test_only_an_open_step_that_has_not_started_can_be_replaced(self):
        spec = self.spec([self.leg('NFL-101', '11', 'rushYds', 74.5)])
        state = lambda starts: self.built.write_text(json.dumps({'run': 3, 'balance': 3851, 'current': starts and {
            'odds': -250, 'startsAt': stamp(starts)}}))
        state(NOW + timedelta(hours=1))
        self.assertIn('still open', s.build(spec, self.ctx, NOW)[1])
        self.assertIsNone(s.build(spec, self.ctx, NOW, swap=True)[1])
        for starts in (NOW - timedelta(minutes=1), None):
            state(starts)
            self.assertIn('has not started', s.build(spec, self.ctx, NOW, swap=True)[1])
        old = {'legs': [{}], 'checkedAt': '2026-12-04T16:20:00Z'}
        self.assertEqual(s.withdrawal([old], ' The line moved. ', NOW), {
            'withdrawStep': old['checkedAt'], 'withdrawnAt': stamp(NOW - timedelta(seconds=1)), 'reason': 'The line moved.'})
        with self.assertRaises(ValueError):
            s.withdrawal([old], '', NOW)

    def test_a_fresh_run_starts_only_after_a_loss_ended_the_last(self):
        spec = self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5), self.leg('NFL-102', '22', 'rec', 2.5)])
        self.assertIn('Only a run that ended', s.build(spec, self.ctx, NOW, restart=True)[1])   # run 3 still going
        self.built.write_text(json.dumps({'run': 3, 'balance': 0, 'current': None, 'closed': True}))
        self.assertIn('closed', s.build(spec, self.ctx, NOW)[1])
        entry, held = s.build(spec, self.ctx, NOW, restart=True)
        self.assertIsNone(held)
        self.assertEqual(entry['odds'], -250)
        old = {'legs': [{}], 'checkedAt': '2026-12-04T16:20:00Z'}
        pull = {'withdrawStep': old['checkedAt'], 'withdrawnAt': '2026-12-04T17:00:00Z', 'reason': 'x'}
        kept = {'legs': [{}], 'checkedAt': '2026-12-04T18:05:34Z'}
        self.assertEqual(s.restarted([old, pull, kept], NOW),
                         {'restartAfterStep': kept['checkedAt'], 'openedAt': stamp(NOW - timedelta(seconds=1))})

    def test_a_cash_out_goes_on_from_the_stake_the_lost_step_rode_with(self):
        spec = self.spec([self.leg('NFL-101', '11', 'rushYds', 59.5), self.leg('NFL-102', '22', 'rec', 2.5)])
        self.built.write_text(json.dumps({'run': 3, 'balance': 0, 'current': None, 'closed': True, 'history': [
            {'run': 3, 'step': 7, 'result': 'loss', 'balance': 17727}]}))
        self.assertIsNone(s.build(spec, self.ctx, NOW, cashout=True)[1])
        self.assertEqual(s.lost_stake(json.loads(self.built.read_text())), 17727)
        kept = {'legs': [{}], 'checkedAt': '2026-12-04T18:05:34Z'}
        self.assertEqual(s.restarted([kept], NOW, 17727, ' Cashed out. '), {
            'restartAfterStep': kept['checkedAt'], 'openedAt': stamp(NOW - timedelta(seconds=1)),
            'carryCents': 17727, 'reason': 'Cashed out.'})
        with self.assertRaises(ValueError):
            s.restarted([kept], NOW, 17727, '')

    def test_a_team_to_win_is_a_leg_and_grades_from_the_final_score(self):
        import secret_santa
        self.ctx.games['NFL-101'].update(marketRetrievedAt=stamp(NOW - timedelta(minutes=30)),
                                         home={'id': '1', 'name': 'Falcons', 'short': 'Falcons'})
        moneyline = {'book': 'DraftKings', 'homeML': -205, 'awayML': 170}
        team = {'gameId': 'NFL-101', 'team': 'Falcons', 'market': 'moneyline', 'review': REVIEW}
        with mock.patch('build_site.market', return_value=moneyline):
            entry, held = s.build(self.spec([team]), self.ctx, NOW)
            self.assertIsNone(held)
            self.assertEqual((entry['odds'], entry['legs'][0]['selection'], entry['legs'][0]['teamId']),
                             (-205, 'Falcons moneyline', '1'))
            pair, held = s.build(self.spec([team, self.leg('NFL-102', '22', 'rec', 2.5)]), self.ctx, NOW)
            self.assertIsNone(held)
            self.assertEqual(secret_santa.pair_ticket(pair, s.gates.eastern_date(NOW), 2000, 3, 1)['selection'], 'Two-leg parlay')
            self.ctx.first = {'NFL-ml': {'id': 'NFL-ml', 'gameIds': ['NFL-101'], 'marketType': 'moneyline'}}
            self.assertIn('pick a different game', s.build(self.spec([team]), self.ctx, NOW)[1])
        leg, kick = entry['legs'][0], NOW + timedelta(hours=3)
        game = {'kickoff': stamp(kick), 'home': {'id': '1', 'score': 24}, 'away': {'id': '2', 'score': 20},
                'retrievedAt': stamp(kick + timedelta(hours=4)),
                'sources': {'page': 'https://www.espn.com/nfl/boxscore/_/gameId/101'}}
        late = kick + timedelta(hours=5)
        grade = lambda home, away: secret_santa.pair_leg_final(leg, {('NFL', '101'): dict(
            game, home={'id': '1', 'score': home}, away={'id': '2', 'score': away})}, {}, late)
        self.assertEqual((grade(24, 20)['result'], grade(24, 20)['score']), ('win', 'Won 24–20'))
        self.assertEqual((grade(17, 20)['result'], grade(17, 20)['score']), ('loss', 'Lost 20–17'))
        self.assertEqual(grade(20, 20)['result'], 'push')
        self.assertIsNone(grade(None, 20))
        ticket = lambda **change: secret_santa.pair_ticket(dict(entry, legs=[{**leg, **change}]), s.gates.eastern_date(NOW), 2000, 3, 1)
        self.assertEqual(ticket()['selection'], 'Falcons moneyline')
        for change in ({'side': 'away'}, {'teamId': '9'}, {'line': 3.5}, {'league': 'CBB'}):
            with self.assertRaises(ValueError):
                ticket(**change)
        asked = []
        s.with_button(entry, lambda play: asked.append(play) or 'x')
        import slip_links
        self.assertEqual([(leg['market'], leg['side'], leg['name']) for leg in slip_links.wanted(asked[0])],
                         [('moneyline', 'home', 'falcons')])

    def test_an_nba_team_to_win_grades_from_the_box_score(self):
        import secret_santa
        kick = NOW + timedelta(hours=3)
        leg = {'league': 'NBA', 'eventId': '9', 'homeId': '1', 'awayId': '2', 'teamId': '2', 'market': 'moneyline',
               'side': 'away', 'startsAt': stamp(kick)}
        when = stamp(kick + timedelta(hours=3))
        final = {'kickoff': stamp(kick), 'home': {'id': '1'}, 'away': {'id': '2'}, 'state': 'post', 'type': 2, 'retrievedAt': when}
        box = {'kickoff': stamp(kick), 'teams': {'1': {'score': 101}, '2': {'score': 110}}, 'players': [],
               'source': 'https://www.espn.com/nba/boxscore/_/gameId/9', 'retrievedAt': when}
        found = secret_santa.pair_leg_final(leg, {('NBA', '9'): final}, {('NBA', '9'): box}, kick + timedelta(hours=4))
        self.assertEqual((found['result'], found['score']), ('win', 'Won 110–101'))


if __name__ == '__main__':
    unittest.main()
