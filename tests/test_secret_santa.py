import json
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import secret_santa


class SecretSantaTests(unittest.TestCase):
    def setUp(self):
        self.play, = json.loads((ROOT / 'data/secret-santa.json').read_text())[:1]
        self.start = self.play['startsAt']
        self.now = datetime(2026, 11, 25, 4, tzinfo=timezone.utc)
        self.game = dict(
            league='CFB', eventId='401866471', kickoff=self.start,
            home={'id': '2711', 'score': 17}, away={'id': '193', 'score': 20},
            retrievedAt='2026-11-25T02:55:00Z',
            sources={'page': 'https://www.espn.com/college-football/boxscore/_/gameId/401866471'},
        )

    def test_stored_nba_final_grades_with_canonical_provider_receipt(self):
        play=dict(self.play,league='NBA',eventId='401909323',homeId='10',awayId='21',
                  market='moneyline',side='home',line=0,odds=-424)
        game=dict(eventId='401909323',kickoff=self.start,home={'id':'10'},away={'id':'21'},
                  homeScore=116,awayScore=104,state='post',type=2,retrievedAt='2026-11-25T02:55:00Z')
        view=secret_santa.build([play],[],{'NBA':[game]},self.now)
        self.assertIsNone(view['current'])
        self.assertEqual(view['balance'],2472)
        self.assertEqual(view['history'][0]['resultUrl'],
                         'https://www.espn.com/nba/boxscore/_/gameId/401909323')
        for change in [dict(home={'id':'11'}),dict(type=1),dict(kickoff='2026-11-25T01:00Z')]:
            self.assertIsNotNone(secret_santa.build([play],[],{'NBA':[dict(game,**change)]},self.now)['current'])

    def test_open_step_uses_paper_balance_and_half_up_payout(self):
        view = secret_santa.build([self.play], [], {}, self.now)
        self.assertEqual(view['balance'], 2000)
        self.assertEqual(view['current']['winReturn'], 2460)
        self.assertEqual(view['history'], [])

    def test_later_step_uses_settled_full_return(self):
        later = dict(self.play, eventId='2', startsAt='2026-11-25T03:50:00Z', checkedAt='2026-11-25T03:05:00Z')
        view = secret_santa.build([self.play, later], [self.game], {}, self.now)
        self.assertEqual(view['wins'], 1)
        self.assertEqual(view['current']['balance'], 2460)
        too_soon = dict(later, checkedAt='2026-11-25T02:50:00Z')
        self.assertIsNone(secret_santa.build([self.play, too_soon], [self.game], {}, self.now)['current'])

    def test_loss_ends_run_and_unverified_fixture_stays_open(self):
        loss = dict(self.game, away={'id': '193', 'score': 21})
        view = secret_santa.build([self.play], [loss], {}, self.now)
        self.assertTrue(view['closed'])
        self.assertEqual(view['balance'], 0)
        for unverified in (dict(loss, away={'id': '194', 'score': 21}), dict(loss, retrievedAt='2026-11-25T06:00:00Z')):
            self.assertIsNotNone(secret_santa.build([self.play], [unverified], {}, self.now)['current'])

    def test_push_keeps_the_balance(self):
        play = dict(self.play, line=3)
        view = secret_santa.build([play], [self.game], {}, self.now)
        self.assertEqual(view['pushes'], 1)
        self.assertEqual(view['balance'], 2000)

    def test_receiving_alt_uses_the_exact_player_stat_and_official_final(self):
        play = dict(self.play, market='player', side='over', line=24.5, stat='recYds',
                    athleteId='5127885', teamId=self.play['homeId'])
        player = dict(id=play['athleteId'], team=play['teamId'], recYds=25)
        def build(rows, **changes):
            return secret_santa.build([dict(play, **changes)], [dict(self.game, players=rows)], {}, self.now)
        for yards, result in [(25, 'win'), (24, 'loss'), (0, 'loss')]:
            view = build([dict(player, recYds=yards)])
            self.assertEqual((view['history'][0]['result'], view['history'][0]['score']),
                             (result, f'{yards} receiving yards'))
        self.assertEqual(build([player], line=25, side='under')['pushes'], 1)
        for rows in [[], [dict(player, id='2')], [dict(player, team=play['awayId'])],
                     [dict(player, dnp=True)], [dict(player, recYds=None)], [player, player]]:
            self.assertIsNotNone(build(rows)['current'])
        for changes in [dict(teamId='0'), dict(stat='yards'), dict(league='NBA'), dict(athleteId='')]:
            with self.assertRaises(ValueError):
                build([player], **changes)

    def test_owner_restart_preserves_the_loss_and_funds_a_new_step(self):
        restart = {'restartAfter': self.play['eventId']}
        loss = dict(self.game, away={'id': '193', 'score': 21})
        view = secret_santa.build([self.play, restart], [loss], {}, self.now)
        self.assertEqual((view['run'], view['balance'], view['losses']), (2, 2000, 0))
        self.assertFalse(view['closed'])
        self.assertIsNone(view['current'])
        self.assertEqual([(row['run'], row['step'], row['result']) for row in view['history']], [(1, 1, 'loss')])

        later = dict(self.play, eventId='2', startsAt='2026-11-25T03:50:00Z', checkedAt='2026-11-25T03:05:00Z')
        view = secret_santa.build([self.play, restart, later], [loss], {}, self.now)
        self.assertEqual((view['current']['run'], view['current']['step'], view['current']['balance']), (2, 1, 2000))

    def test_unchanged_final_recheck_preserves_original_settlement_time(self):
        loss = dict(self.game, away={'id': '193', 'score': 21})
        recheck = dict(loss, retrievedAt='2026-11-25T03:45Z')
        later = dict(self.play, eventId='2', startsAt='2026-11-25T03:50Z', checkedAt='2026-11-25T03:05Z')
        entries = [self.play, {'restartAfter': self.play['eventId']}, later]
        view = secret_santa.build(entries, [recheck], {}, self.now, football_revisions=[loss, recheck])
        self.assertEqual(view['current']['step'], 1)
        changed = secret_santa.build(entries, [recheck], {}, self.now, football_revisions=[self.game, recheck])
        self.assertIsNone(changed['current'])

    def test_restart_requires_the_named_official_loss(self):
        restart = {'restartAfter': self.play['eventId']}
        self.assertEqual(secret_santa.build([self.play, restart], [], {}, self.now)['run'], 1)
        self.assertEqual(secret_santa.build([self.play, restart], [self.game], {}, self.now)['run'], 1)
        loss = dict(self.game, away={'id': '193', 'score': 21})
        self.assertTrue(secret_santa.build([self.play, {'restartAfter': '999'}], [loss], {}, self.now)['closed'])

    def test_espn_hoops_final_without_source_field_settles_houston_step(self):
        entries = json.loads((ROOT / 'data/secret-santa.json').read_text())[:3]
        loss = dict(self.game, away={'id': '193', 'score': 21})
        final = dict(eventId='401909323', kickoff='2026-11-26T01:30Z',
                     retrievedAt='2026-11-26T04:34:23Z', state='post', type=2,
                     home={'id': '10'}, away={'id': '21'}, homeScore=116, awayScore=104)
        now = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
        view = secret_santa.build(entries, [loss], {'NBA': [final]}, now)
        self.assertEqual((view['run'], view['wins'], view['balance']), (2, 1, 2472))
        self.assertIsNone(view['current'])
        self.assertEqual(view['history'][-1]['resultUrl'],
                         'https://www.espn.com/nba/boxscore/_/gameId/401909323')
        scheduled = dict(final, state='pre')
        self.assertEqual(secret_santa.build(entries, [loss], {'NBA': [scheduled]}, now)['wins'], 0)

    def test_pregame_withdrawal_preserves_original_and_does_not_consume_a_step(self):
        action = dict(withdrawBeforeKickoff=self.play['eventId'],
                      withdrawnAt='2026-11-24T23:00:00Z', reason='The original price did not qualify.')
        before = datetime(2026, 11, 24, 22, tzinfo=timezone.utc)
        self.assertEqual(secret_santa.build([self.play, action], [], {}, before)['current']['step'], 1)
        view = secret_santa.build([self.play, action], [self.game], {}, self.now)
        self.assertEqual((view['balance'], view['wins'], view['losses'], view['pushes']), (2000, 0, 0, 0))
        self.assertIsNone(view['current'])
        self.assertEqual(view['passToday'], action['reason'])
        self.assertEqual(view['history'][0]['result'], 'withdrawn')
        self.assertEqual(view['history'][0]['odds'], self.play['odds'])
        new_play = dict(self.play, eventId='2', startsAt='2026-11-25T02:00:00Z', checkedAt='2026-11-24T23:15:00Z')
        replacement = secret_santa.build([self.play, action, new_play], [self.game], {}, self.now)
        self.assertEqual(replacement['current']['step'], 1)
        self.assertIsNone(replacement['passToday'])
        with self.assertRaises(ValueError):
            secret_santa.build([self.play, dict(action, withdrawnAt=self.start)], [], {}, self.now)


class SecretSantaPairTests(unittest.TestCase):
    def setUp(self):
        SecretSantaTests.setUp(self)
        self.gilmer_loss = dict(self.game, away={'id': '193', 'score': 21})
        self.marker = {'format': secret_santa.PAIR_FORMAT, 'restartAfter':self.play['eventId'],
                       'openedAt':'2026-11-25T03:00:00Z'}
        self.prefix = [self.play, self.marker]
        self.now = datetime(2026, 11, 26, 5, tzinfo=timezone.utc)
        self.check = '2026-11-25T12:00:00Z'
        self.start = '2026-11-25T20:00:00Z'
        book_url = 'https://sportsbook.fanduel.com/football/example'
        src = 'https://www.espn.com/example'
        review = dict(checkedAt=self.check, workload='16 carries', availability='starting and active',
                      matchup='opponent conceded 90 on 18 carries', countercase='late substitution',
                      roleSource=src, availabilitySource=src, matchupSource=src)
        fb = dict(league='CFB',eventId='500',awayId='1',homeId='2',athleteId='3',teamId='1',
                  startsAt=self.start,stat='rushYds',side='over',line=39.5,odds=-400,book='FanDuel',
                  selection='Runner 40+ rushing',matchup='Away at Home',quoteUrl=book_url,review=review)
        nba = dict(fb,league='NBA',eventId='600',athleteId='4',stat='reb',line=3.5,
                   selection='Center 4+ rebounds')
        self.pair = dict(legs=[fb,nba],checkedAt=self.check,book='FanDuel',odds=-178,unboosted=True,
                         quoteVerified=True,quoteUrl=book_url,reason='Both have the reviewed workload.')
        self.fb_game = dict(self.game,eventId='500',kickoff=self.start,away={'id':'1','score':21},
                            home={'id':'2','score':28},retrievedAt='2026-11-25T23:20Z',
                            players=[dict(id='3',team='1',rushYds=45)])
        self.nba_game = dict(self.fb_game,league='NBA',eventId='600',state='post',type=2,homeScore=110,awayScore=100)
        self.box = dict(league='NBA',eventId='NBA-600',kickoff=self.start,teams={'1':{},'2':{}},
                        players=[dict(id='4',team='1',stats={'reb':4})],retrievedAt='2026-11-25T23:30Z',source=src)

    def view(self, plays=None, boxes=None):
        return secret_santa.build(self.prefix + ([self.pair] if plays is None else plays),
                                  [self.gilmer_loss,self.fb_game],{'NBA':[self.nba_game]},
                                  self.now,[self.box] if boxes is None else boxes)

    def test_only_a_draftkings_betslip_address_becomes_the_button(self):
        url = 'https://sportsbook.draftkings.com/event/35122501?outcomes=0QA394818582%232391553968_13L42648Q1Q20'
        self.assertEqual(self.view([dict(self.pair, slipUrl=url)], boxes=[])['current']['slipUrl'], url)
        for bad in (None, 'https://example.com/?outcomes=1', url + '"><script>'):
            self.assertNotIn('slipUrl', self.view([dict(self.pair, slipUrl=bad)], boxes=[])['current'])

    def test_a_late_stat_correction_keeps_the_step_that_followed(self):
        follow = '2026-11-26T00:30:00Z'
        review = dict(self.pair['legs'][0]['review'], checkedAt=follow)
        leg = dict(self.pair['legs'][0], eventId='700', startsAt='2026-11-26T02:00:00Z', odds=-200, review=review)
        second = dict(self.pair, format='single-player-rollover-v1', legs=[leg], checkedAt=follow, odds=-200)
        entries = self.prefix + [self.pair, second]
        fixed = dict(self.fb_game, retrievedAt='2026-11-26T04:00Z', players=[dict(id='3', team='1', rushYds=47)])
        football, nba = [self.gilmer_loss, fixed], {'NBA': [self.nba_game]}

        def view(first):
            return secret_santa.build(entries, football, nba, self.now, [self.box], [first, fixed, self.nba_game, self.box])
        self.assertEqual((view(self.fb_game)['current']['step'], view(self.fb_game)['wins']), (2, 1))
        with self.assertRaises(ValueError):                 # it read as a loss until the correction
            view(dict(self.fb_game, players=[dict(id='3', team='1', rushYds=39)]))
        with self.assertRaises(ValueError):                 # nothing shows the earlier final
            secret_santa.build(entries, football, nba, self.now, [self.box], [fixed])

    def test_a_step_pulled_before_it_starts_is_replaced_without_costing_a_step(self):
        pull = {'withdrawStep': self.check, 'withdrawnAt': '2026-11-25T17:45:00Z', 'reason': 'The book cut the line.'}
        swap = '2026-11-25T17:45:01Z'
        again = dict(self.pair, checkedAt=swap, odds=-200, legs=[
            dict(leg, review=dict(leg['review'], checkedAt=swap)) for leg in self.pair['legs']])
        open_ = self.view([self.pair, pull, again], boxes=[])
        self.assertEqual((open_['current']['step'], open_['current']['odds'], open_['balance']), (1, -200, 2000))
        original = open_['history'][-1]
        self.assertEqual((original['result'], original['odds'], original['after'], original['withdrawalReason']),
                         ('withdrawn', -178, 2000, 'The book cut the line.'))
        self.assertEqual([step['kind'] for step in open_['route']['steps']][0], 'open')
        done = self.view([self.pair, pull, again])
        self.assertEqual((done['wins'], done['balance'], done['current']), (1, 3000, None))
        self.assertEqual([p['checkedAt'] for p in secret_santa.standing([self.pair, pull, again])], [swap])
        before = secret_santa.build(self.prefix + [self.pair, pull], [self.gilmer_loss], {}, datetime(2026, 11, 25, 17, tzinfo=timezone.utc))
        self.assertEqual(before['current']['odds'], -178)
        for bad in (dict(pull, withdrawnAt=self.start), dict(pull, reason=' '), dict(pull, withdrawStep='2026-11-25T11:00:00Z')):
            with self.assertRaises(ValueError):
                self.view([self.pair, bad, again])

    def test_a_fresh_run_follows_the_graded_loss_that_ended_the_last(self):
        lost = dict(self.fb_game, players=[dict(id='3', team='1', rushYds=30)])
        restart = {'restartAfterStep': self.check, 'openedAt': '2026-11-26T01:00:00Z'}
        check, start = '2026-11-26T12:00:00Z', '2026-11-26T20:00:00Z'
        again = dict(self.pair, checkedAt=check, legs=[
            dict(leg, eventId=event, startsAt=start, review=dict(leg['review'], checkedAt=check))
            for leg, event in zip(self.pair['legs'], ('501', '601'))])
        football, nba = [self.gilmer_loss, lost], {'NBA': [self.nba_game]}
        view = lambda plays, now: secret_santa.build(self.prefix + plays, football, nba, now, [self.box])
        ended = view([self.pair], self.now)
        self.assertEqual((ended['balance'], ended['closed'], ended['losses']), (0, True, 1))
        later = datetime(2026, 11, 26, 13, tzinfo=timezone.utc)
        fresh = view([self.pair, restart, again], later)
        self.assertEqual((fresh['run'], fresh['balance'], fresh['current']['step'], fresh['current']['run']),
                         (ended['run'] + 1, 2000, 1, ended['run'] + 1))
        self.assertEqual((fresh['losses'], fresh['closed'], fresh['route']['steps'][0]['kind']), (0, False, 'open'))
        self.assertEqual(fresh['history'][-1]['result'], 'loss')         # the run that ended stays in the history
        waiting = view([self.pair, restart], datetime(2026, 11, 26, 0, 30, tzinfo=timezone.utc))
        self.assertEqual((waiting['run'], waiting['balance']), (ended['run'], 0))
        for bad in (dict(restart, restartAfterStep='2026-11-25T11:00:00Z'), dict(restart, openedAt='2026-11-25T21:00:00Z')):
            with self.assertRaises(ValueError):
                view([self.pair, bad, again], later)
        with self.assertRaises(ValueError):                 # a winning run cannot be restarted
            secret_santa.build(self.prefix + [self.pair, restart, again], [self.gilmer_loss, self.fb_game], nba, later, [self.box])

    def test_a_cash_out_carries_the_stake_and_the_run_goes_on(self):
        lost = dict(self.fb_game, players=[dict(id='3', team='1', rushYds=30)])
        carry = {'restartAfterStep': self.check, 'openedAt': '2026-11-26T01:00:00Z', 'carryCents': 2000,
                 'reason': 'The owner cashed out before the miss.'}
        check, start = '2026-11-26T12:00:00Z', '2026-11-26T20:00:00Z'
        again = dict(self.pair, checkedAt=check, legs=[
            dict(leg, eventId=event, startsAt=start, review=dict(leg['review'], checkedAt=check))
            for leg, event in zip(self.pair['legs'], ('501', '601'))])
        later = datetime(2026, 11, 26, 13, tzinfo=timezone.utc)
        view = lambda plays: secret_santa.build(self.prefix + plays, [self.gilmer_loss, lost], {'NBA': [self.nba_game]},
                                                later, [self.box])
        ended = view([self.pair])
        going = view([self.pair, carry, again])
        self.assertEqual((going['run'], going['balance'], going['current']['step'], going['losses'], going['closed']),
                         (ended['run'], 2000, 2, 0, False))
        cashed = going['history'][-1]
        self.assertEqual((cashed['result'], cashed['after'], cashed['cashoutReason']),
                         ('cashout', 2000, 'The owner cashed out before the miss.'))
        self.assertEqual([s['kind'] for s in going['route']['steps'][:2]], ['cashout', 'open'])
        for bad in (dict(carry, carryCents=2001), dict(carry, reason=' '), dict(carry, carryCents=0)):
            with self.assertRaises(ValueError):
                view([self.pair, bad, again])

    def test_pair_plan_and_legacy_history(self):
        v=self.view([]); self.assertEqual((v['balance'],v['run'],v['history'][0]['result']), (2000,2,'loss'))
        balance=v['balance']
        for _ in range(v['planWins']):
            balance=secret_santa.return_on_win(balance,v['targetOdds'])
        self.assertEqual(balance, 1090971)
        self.assertEqual(self.view([dict(self.pair, odds=-270)])['balance'], 2741)
        self.assertEqual(secret_santa.return_on_win(2000,120),4400)

    def test_route_plans_to_the_goal_near_minus_200_and_ends_christmas(self):
        route = self.view(boxes=[])['route']
        open_, plan = route['steps'][0], route['steps'][1:]
        self.assertEqual((open_['kind'], open_['after'], open_['day']), ('open', 3124, '2026-11-25'))
        self.assertTrue(plan and all(s['kind'] == 'plan' for s in plan))
        self.assertTrue(all(s['odds'] == secret_santa.PLAN_ODDS for s in plan[:-1]))
        self.assertGreaterEqual(plan[-1]['after'], secret_santa.GOAL_CENTS)
        self.assertLess(plan[-2]['after'], secret_santa.GOAL_CENTS)
        self.assertLessEqual(plan[-1]['odds'], secret_santa.PLAN_ODDS)   # the finish only needs a shorter price
        self.assertEqual((plan[0]['day'], plan[-1]['day']), ('2026-11-26', '2026-12-25'))
        self.assertEqual(route['planWins'], len(plan))
        self.assertEqual(route['passDays'], 30 - len(plan))
        for a, b in zip(route['steps'], route['steps'][1:]):
            self.assertEqual(b['before'], a['after'])
        lost = dict(self.fb_game, players=[dict(id='3', team='1', rushYds=39)])
        closed = secret_santa.build(self.prefix + [self.pair], [self.gilmer_loss, lost], {'NBA': [self.nba_game]},
                                    self.now, [self.box])
        self.assertTrue(closed['closed'])
        self.assertEqual([s['kind'] for s in closed['route']['steps']], ['loss'])

    def test_finishing_odds_land_on_the_goal(self):
        for cents in (842200, 720827, 990000, 500000, 300000):
            odds = secret_santa.finishing_odds(cents)
            self.assertGreaterEqual(secret_santa.return_on_win(cents, odds), secret_santa.GOAL_CENTS)
            shorter = odds - 1 if odds < 0 else (odds - 1 if odds > 100 else -101)
            self.assertLess(secret_santa.return_on_win(cents, shorter), secret_santa.GOAL_CENTS)
        self.assertIsNone(secret_santa.finishing_odds(secret_santa.GOAL_CENTS))

    def test_only_a_finishing_step_may_be_shorter_than_minus_270(self):
        day = date(2026, 11, 25)
        heavy = dict(self.pair, odds=-400)
        self.assertEqual(secret_santa.pair_ticket(heavy, day, 900000, 3, 16)['winReturn'], 1125000)
        with self.assertRaises(ValueError):
            secret_santa.pair_ticket(heavy, day, 700000, 3, 16)
        with self.assertRaises(ValueError):
            secret_santa.pair_ticket(dict(self.pair, odds=-1200), day, 990000, 3, 16)

    def test_settles_both_official_fixtures_once(self):
        v=self.view();self.assertEqual((v['wins'],v['balance'],v['current']),(1,3124,None))
        self.assertEqual([g['score'] for g in v['history'][-1]['legs']],['45 rushing yards','4 rebounds'])
        self.assertEqual(self.view(boxes=[])['current']['winReturn'],3124)
        self.box['players'][0]['dnp']=True
        self.assertEqual(self.view()['balance'],2500)
        self.fb_game['players'][0]['dnp']=True
        self.assertEqual(self.view()['pushes'],1)
        self.fb_game['players']=[dict(id='3',team='1',rushYds=39)]
        self.assertTrue(self.view()['closed'])

    def test_explicit_single_uses_its_own_price_and_voids_cleanly(self):
        leg = dict(self.pair['legs'][0], odds=-247)
        single = dict(self.pair, format='single-player-rollover-v1', legs=[leg], odds=-247)
        self.assertEqual(self.view([single])['balance'], 2810)
        self.fb_game['players'][0]['dnp'] = True
        self.assertEqual(self.view([single])['balance'], 2000)
        with self.assertRaises(ValueError):
            self.view([dict(single, odds=-200)])

    def test_research_and_quote_validation(self):
        for changes in [dict(legs=self.pair['legs'][:1]),dict(odds=-271),dict(quoteVerified=False),
                        dict(unboosted=False),dict(quoteUrl='https://example.com/')]:
            with self.assertRaises(ValueError):
                self.view([dict(self.pair,**changes)])
        for changes in [dict(book='DraftKings'),dict(startsAt=self.check),
                        dict(review=dict(self.pair['legs'][0]['review'],availabilitySource='')),
                        dict(review=dict(self.pair['legs'][0]['review'],checkedAt='2026-11-25T09:00Z'))]:
            with self.assertRaises(ValueError):
                self.view([dict(self.pair,legs=[dict(self.pair['legs'][0],**changes),self.pair['legs'][1]])])
        with self.assertRaises(ValueError):
            self.view([dict(self.pair,legs=[self.pair['legs'][0],dict(self.pair['legs'][0],athleteId='5')])])
        with self.assertRaises(ValueError):
            self.view([self.pair,self.pair])
