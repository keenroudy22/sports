"""One ticket with NBA legs and football legs (owner, Dec 3). It lives in the NBA ticket ledger; each football leg keeps
its own league's price, art, words and settlement."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gates
import nba_fun_record
import nba_trial_runtime
import pick_card
import receipts
import run
import slip_links
import stored_ticket as t
import ticket_card
import x_post

NOW = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)
LATER = NOW + timedelta(hours=9)
REASON = 'Cleared this number in five straight games in the same role.'


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


class MixedTicket(unittest.TestCase):
    def setUp(self):
        seen, team = stamp(NOW - timedelta(minutes=30)), lambda number, abbr, short: {
            'id': number, 'abbreviation': abbr, 'short': short, 'shortName': short, 'name': short}
        self.games = {
            'NFL-401000001': {'id': 'NFL-401000001', 'league': 'NFL', 'state': 'pre', 'kickoff': stamp(NOW + timedelta(hours=4)),
                              'home': team('14', 'LAR', 'Rams'), 'away': team('12', 'KC', 'Chiefs')},
            'CFB-401000002': {'id': 'CFB-401000002', 'league': 'CFB', 'state': 'pre', 'kickoff': stamp(NOW + timedelta(hours=4)),
                              'home': team('194', 'OSU', 'Ohio State'), 'away': team('130', 'MICH', 'Michigan')}}
        for i in (1, 2, 3):
            self.games[f'NBA-40191000{i}'] = {'id': f'NBA-40191000{i}', 'league': 'NBA', 'state': 'pre',
                                              'kickoff': stamp(NOW + timedelta(hours=5))}
        rows = [dict(eventId=f'NBA-40191000{i}', athleteId=str(i), stat='pts', book='DraftKings', name=f'Player {i}',
                     team=str(10 + i), line=12.5, over=-230, under=180, sourceAt=seen,
                     currentRole={'games': 6, 'medianMinutes': 30}, hold=None) for i in (1, 2, 3)]
        offer = lambda name, market, line, price: {name: {'line': line, 'over': price, 'under': 170, 'alternates': []}}
        book = lambda markets: {'retrievedAt': seen, 'books': {'draftkings': {'title': 'DraftKings', 'markets': markets}}}
        spread = {'home': 5.5, 'homePrice': -220, 'awayPrice': 180}
        self.ctx = SimpleNamespace(
            now=NOW, games=self.games, names={'77': 'Run Back'}, nba_rows=rows, nba_alternates={}, first={}, latest={},
            prop_odds={'NFL-401000001': book({'rushYds': offer('Run Back', 'rushYds', 49.5, -215)}),
                       'CFB-401000002': book({'rec': offer('Run Back', 'rec', 2.5, -210)})},
            odds={'NFL-401000001': {'books': {'draftkings': {'updatedAt': seen, 'spread': spread}}}})
        self.nba = [{'gameId': f'NBA-40191000{i}', 'athleteId': str(i), 'market': 'pts', 'direction': 'over',
                     'reason': REASON} for i in (1, 2, 3)]
        self.side = {'gameId': 'NFL-401000001', 'team': 'LAR', 'market': 'spread', 'reason': REASON}
        self.rusher = {'gameId': 'NFL-401000001', 'athleteId': '77', 'market': 'rushYds', 'line': 49.5,
                       'direction': 'over', 'reason': REASON}
        self.catches = dict(self.rusher, gameId='CFB-401000002', market='rec', line=2.5)

    def build(self, *legs, style='fun'):
        spec = {'book': 'DraftKings', 'why': 'Favorites from different games on one night.',
                'risk': 'One quiet night from any of them ends it.', 'legs': list(legs)}
        with mock.patch.object(gates, 'admit', return_value=(True, [])), mock.patch.object(t, 'SANTA', Path('/none')):
            return t.build(spec, self.ctx, NOW, style)

    def ticket(self, *legs):
        pick, held = self.build(*legs)
        self.assertIsNone(held)
        return dict(pick, publishedAt=stamp(NOW))

    # ------------------------------------------------------------------ admission

    def test_a_fun_ticket_and_a_daily_double_may_mix_nba_with_football(self):
        for football in (self.side, self.rusher, self.catches):
            pick = self.ticket(*self.nba, football)
            self.assertEqual((pick['league'], pick['family'], pick['kind']), ('NBA', 'NBA-alts', 'parlays'))
            self.assertTrue(pick['id'].startswith('NBA-2026-12-06-fun-'))
            self.assertEqual(pick['gameIds'][0], football['gameId'], 'the football game starts first here')
            self.assertEqual({leg['period'] for leg in pick['legs']}, {'full_game'})
            self.assertTrue(any('/nba/' in url for url in pick['sources']))
            self.assertTrue(any('/nfl/' in url or '/college-football/' in url for url in pick['sources']))
            self.assertIsNone(t.refusal(pick, self.ctx, NOW, send_recheck=True), 'the send recheck prices it the same way')
        double, held = self.build(self.nba[0], self.side, style='daily-double')
        self.assertIsNone(held)
        self.assertEqual((double['league'], double['parlayStyle']), ('NBA', 'daily-double'))

    def test_one_league_tickets_are_unchanged_and_football_only_mixes_stay_refused(self):
        nba = [dict(leg) for leg in self.nba]
        pick, held = self.build(nba[0], nba[1], style='daily-double')
        self.assertIsNone(held)
        self.assertEqual((pick['league'], pick['family']), ('NBA', 'NBA-alts'))
        football = SimpleNamespace(**dict(vars(self.ctx), games=dict(self.games, **{
            'NFL-401000003': dict(self.games['NFL-401000001'], id='NFL-401000003')})))
        football.prop_odds['NFL-401000003'] = football.prop_odds['NFL-401000001']
        self.ctx = football
        pick, held = self.build(self.side, dict(self.rusher, gameId='NFL-401000003'), style='daily-double')
        self.assertIsNone(held)
        self.assertTrue(pick['id'].startswith('NFL-'))
        self.assertFalse({'league', 'family', 'kind'} & set(pick))
        self.assertNotIn('period', next(leg for leg in pick['legs'] if leg.get('athleteId')))
        self.assertIn('one league', self.build(self.side, self.catches, style='daily-double')[1])

    def test_a_lotto_may_mix_too_and_the_ledger_takes_it(self):
        for number, price in ((4, 110), (5, 120)):
            self.games[f'NBA-40191000{number}'] = dict(self.games['NBA-401910001'], id=f'NBA-40191000{number}')
            self.ctx.nba_rows.append(dict(self.ctx.nba_rows[0], eventId=f'NBA-40191000{number}', athleteId=str(number),
                                          name=f'Player {number}', team=str(10 + number), over=price, under=-140))
        more = [dict(self.nba[0], gameId=f'NBA-40191000{n}', athleteId=str(n)) for n in (4, 5)]
        pick, held = self.build(*self.nba, *more, self.side, style='lotto')
        self.assertIsNone(held)
        self.assertGreaterEqual(pick['odds'], 1000)
        self.assertEqual((pick['league'], pick['parlayStyle'], len(pick['legs'])), ('NBA', 'stored-lotto', 6))
        self.assertEqual(nba_fun_record.original_row(dict(pick, publishedAt=stamp(NOW)))['parlayStyle'], 'stored-lotto')
        self.assertTrue(gates.longshot_shape(pick, self.ctx).ok)

    # ------------------------------------------------------------------ public ledger

    def test_the_ledger_takes_a_football_player_and_a_football_side(self):
        side = nba_fun_record.original_row(self.ticket(*self.nba, self.side))
        self.assertEqual(side['legs'][0]['title'], 'Rams +5.5')
        self.assertEqual((side['legs'][0]['gameId'], side['legs'][0]['team']), ('NFL-401000001', '14'))
        for football in (self.rusher, self.catches):
            row = nba_fun_record.original_row(self.ticket(*self.nba, football))
            self.assertEqual((row['legs'][0]['athleteId'], row['legs'][0]['market']), ('77', football['market']))
        pick = self.ticket(*self.nba, self.rusher)
        pick['legs'] = [dict(pick['legs'][0], market='pts'), *pick['legs'][1:]]
        with self.assertRaises(ValueError):
            nba_fun_record.original_row(pick)

    def test_only_nba_games_are_asked_of_the_nba_feeds(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / nba_fun_record.PATH
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps(nba_fun_record.original_row(self.ticket(*self.nba, self.side))) + '\n')
            (Path(folder) / 'data/nba-trial').mkdir()
            waiting = nba_trial_runtime.pending_final_games(LATER, Path(folder) / 'data/nba-trial')
        self.assertEqual({row['eventId'] for row in waiting}, {leg['gameId'] for leg in self.nba})

    # ------------------------------------------------------------------ settlement

    def settle(self, ticket, home=20, away=24, yards=60, final=True, nba='win', injury=None, gamelog=None):
        game = dict(self.games['NFL-401000001'], completed=final, state='post' if final else 'in',
                    home=dict(self.games['NFL-401000001']['home'], score=home),
                    away=dict(self.games['NFL-401000001']['away'], score=away))
        players = [{'id': '77', 'name': 'Run Back', 'rushYds': yards, 'car': 12}] if yards is not None else []
        record = {'league': 'NFL', 'eventId': '401000001', 'players': players}
        clear = lambda *_, **__: {'checked': True, 'facts': [], 'dropped': []}
        football = run.football_leg_grader(self.ctx, {game['id']: game}, [record], LATER, fetch=mock.Mock(side_effect=OSError),
                                           injury_check=injury or clear, gamelog=gamelog or (lambda *_: None))
        finals = {f'40191000{i}': {'season': 2027, 'players': [{'id': str(i), 'team': str(10 + i)}]} for i in (1, 2, 3)}
        grade = lambda play, final, now: nba and {'result': nba, 'actual': 15, 'source': 'https://site.api.espn.com/nba'}
        with mock.patch.object(run, 'log'):
            return nba_fun_record.stored_revision(nba_fun_record.original_row(ticket), finals, LATER, grade, football)

    def test_a_football_side_wins_loses_pushes_or_waits(self):
        ticket = self.ticket(*self.nba, self.side)
        won = self.settle(ticket)                                             # Rams +5.5 lose by 4
        self.assertEqual((won['result'], won['settledOdds']), ('win', None))
        self.assertEqual(won['units'], round(.25 * (t.decimal(ticket['odds']) - 1), 3))
        self.assertEqual((won['settlementLegResults'], won['settlementLegActuals'][0]), (['win'] * 4, -4))
        self.assertIn('Rams +5.5: lost by 4 (win)', won['actual'])
        self.assertIn('https://www.espn.com/nfl/boxscore/_/gameId/401000001', won['settlementReviewSources'])
        lost = self.settle(ticket, home=17, away=24)
        self.assertEqual((lost['result'], lost['units']), ('loss', -.25))
        self.assertIsNone(self.settle(ticket, final=False), 'a football game still being played leaves the ticket open')
        early = self.settle(ticket, final=False, nba='loss')
        self.assertEqual((early['result'], early['settlementLegResults'][0]), ('loss', None))
        self.assertIn('Rams +5.5: not needed', early['actual'])
        ticket['legs'] = [dict(ticket['legs'][0], market='moneyline', marketType='moneyline', line=0.0, title='Rams moneyline'),
                          *ticket['legs'][1:]]
        tied = self.settle(ticket, home=20, away=20)
        self.assertEqual((tied['result'], tied['settledOdds']), ('win', t.combined([-230] * 3)))
        self.assertIn('Rams moneyline: tied, removed from the ticket', tied['actual'])

    def test_a_football_player_grades_from_the_stored_final_stats_or_waits(self):
        ticket = self.ticket(*self.nba, self.rusher)
        won = self.settle(ticket)
        self.assertEqual((won['result'], won['settlementLegActuals'][0]), ('win', 60))
        self.assertIn('Run Back: 60 rushing yards (win)', won['actual'])
        self.assertEqual(self.settle(ticket, yards=40)['result'], 'loss')
        self.assertIsNone(self.settle(ticket, final=False))
        self.assertIsNone(self.settle(ticket, yards=None), 'no line for him in the final box is never a zero or a void')
        hurt = lambda *_, **__: {'checked': True, 'dropped': [], 'facts': [
            {'claim': 'Run Back left in the first quarter.', 'source': 'https://example.com/report'}]}
        self.assertIsNone(self.settle(ticket, yards=4, injury=hurt), 'the ordinary football injury review waits first')
        self.assertEqual(self.settle(ticket, yards=4, injury=hurt, nba='loss')['result'], 'loss')
        self.assertIsNone(nba_fun_record.stored_revision(nba_fun_record.original_row(ticket), {}, LATER, mock.Mock()),
                          'without the football desk the leg stays pending')

    def test_the_results_pass_hands_the_football_grader_to_the_nba_ledger(self):
        source = (Path(run.__file__)).read_text(encoding='utf-8')
        self.assertIn('football=football_leg_grader(ctx, games, settlement_records, nba_grade_now)', source)

    # ------------------------------------------------------------------ the last look, words, art and link

    def test_the_last_look_before_posting_reads_the_football_leg_as_football(self):
        pick = self.ticket(*self.nba, self.rusher)
        self.assertEqual([run.leg_single(leg, pick)['league'] for leg in pick['legs']], ['NFL', 'NBA', 'NBA', 'NBA'])
        self.assertEqual(run.leg_single({'id': 'x', 'market': 'rec'}, {'id': 'CFB-2026-1'})['league'], 'CFB', 'older legs name no game')

    def test_the_card_fetches_each_legs_own_league(self):
        asked = []
        art = lambda *legs: pick_card.ticket_art(self.ticket(*self.nba, *legs), self.games, {},
                                                 fetch=lambda url: asked.append(url) or url)
        self.assertIn('/nfl/', art(self.rusher)[0]['uri'])
        self.assertIn('/college-football/', art(self.catches)[0]['uri'])
        self.assertEqual(art(self.side)[0], {'kind': 'logos', 'uris': [pick_card.logo_url(self.games['NFL-401000001']['home'], 'NFL')]})
        self.assertTrue(all('/nba/' in item['uri'] for item in art(self.side)[1:]))

    def test_the_caption_names_every_leg_and_no_single_league(self):
        pick = self.ticket(*self.nba, self.side)
        self.assertEqual(pick['slateWindow'], 'midday')
        text = x_post.draft(pick, self.games[pick['gameIds'][0]], history=[])
        self.assertIn(f"{pick['odds']:+d} midday-slate Chef's Special (DraftKings)", text)
        self.assertIn('Rams +5.5\nPlayer 1 13+ points', text)
        self.assertNotRegex(text, r'NFL|NBA')

    def test_the_result_card_uses_football_words_for_the_football_leg(self):
        pick = self.ticket(*self.nba, self.rusher)
        row = dict(nba_fun_record.original_row(pick), **self.settle(pick, yards=40))
        seen = {}
        with mock.patch.object(ticket_card.ticket_cards, 'final_card', side_effect=lambda data: seen.update(data) or mock.Mock(
                svg=lambda: '<svg/>')), mock.patch.object(ticket_card.ticket_kit, 'qa', return_value=[]):
            ticket_card.fun_final_svg(row, self.games, {}, fetch=lambda _: None)
        self.assertEqual(seen['rows'][0]['detail'], 'Final: 40 rushing yards · missed by 9.5')
        self.assertIn('15 points', seen['rows'][1]['detail'])
        swept = dict(nba_fun_record.original_row(pick), **self.settle(pick))
        self.assertIn('HAD 60', ticket_card.fun_final_svg(swept, self.games, {}, fetch=lambda _: None))
        self.assertTrue(receipts.cooked_head(swept).startswith('COOKED'))

    def test_the_slip_link_reads_each_league_and_carries_every_leg(self):
        pick, calls = self.ticket(*self.nba, self.side), []

        def fetch(path, secret, **params):
            calls.append((params['league'], params['market'], params['is_main_line']))
            base = {'sportsbook': 'draftkings', 'league': params['league'], 'is_live': False, 'is_active': True}
            if params['league'] == 'nfl':
                return {'data': [dict(base, market_type='point_spread', selection_type='home', line=5.5, home_team='Los Angeles Rams',
                                      away_team='Kansas City Chiefs', event_start_time=pick['legs'][0]['kickoff'], event_id='f',
                                      external_event_id='35000000', selection_id='0HC1#1_1')]}
            return {'data': [dict(base, market_type='player_points', selection_type='over', line=12.5, player_name=f'Player {i}',
                                  event_start_time=leg['kickoff'], event_id=str(i), external_event_id=f'3500000{i}',
                                  selection_id=f'0QA{i}#1_1') for i, leg in enumerate(pick['legs'][1:], 1)]}
        url = slip_links.link(pick, fetch=fetch, sleep=lambda _: None, secret='k')
        self.assertEqual(url, 'https://sportsbook.draftkings.com/?outcomes=0HC1%231_1+0QA1%231_1+0QA2%231_1+0QA3%231_1')
        self.assertEqual(calls, [('nfl', 'point_spread', 'true'), ('nba', 'player_points', 'true')])
        missing = lambda *args, **params: {'data': []} if params['league'] == 'nfl' else fetch(*args, **params)
        self.assertIsNone(slip_links.link(pick, fetch=missing, sleep=lambda _: None, secret='k'), 'one leg missing is no link')


if __name__ == '__main__':
    unittest.main()
