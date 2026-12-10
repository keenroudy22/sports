import sys
import unittest
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import staking
import gates
import run
import nba_trial
import release_queue

NOW = datetime(2026, 10, 23, 18, tzinfo=timezone.utc)


def pick(key='new', units=.5, **extra):
    return dict(id=key, kickoff='2026-10-23T23:00:00Z', riskUnits=units, **extra)


def context(**extra):
    return SimpleNamespace(now=NOW, games={}, first={}, risk_external={}, risk_games={}, **extra)


class StakingTests(unittest.TestCase):
    def test_cbb_hold_blocks_pending_mixed_ticket_but_preserves_other_sports(self):
        now = staking.CBB_REVIEW_HOLD_FROM
        mixed = dict(league='NBA', legs=[{'gameId': 'NBA-1'}, {'gameId': 'CBB-2'}])
        ctx = SimpleNamespace(now=now)
        self.assertIsNone(staking.cbb_review_hold(mixed, now - timedelta(seconds=1)))
        self.assertEqual(staking.check(mixed, ctx), staking.CBB_REVIEW_HOLD)
        row = dict(league='NBA', pick=mixed, discordSentAt='already sent')
        self.assertEqual(run.private_release_refusal(row, ctx, now), staking.CBB_REVIEW_HOLD)
        self.assertIsNone(staking.cbb_review_hold({'league': 'CFB', 'gameIds': ['CFB-1']}, now))

    def test_owner_cancellation_releases_nba_fun_slot_only_after_discord_deletion(self):
        import json
        import nba_fun_record
        now = datetime(2026, 11, 20, 19, tzinfo=timezone.utc)
        key = 'cancelled-nba-fun'
        original = {'id': key, 'family': 'NBA-alts', 'parlayStyle': 'short',
                    'publishedAt': '2026-11-20T18:55:00Z'}
        post = {'id': key, 'kind': 'buffer:play', 'cancelledAt': '2026-11-20T18:56:00Z',
                'doNotRepost': True, 'discord': {'state': 'sent'}}
        candidate = {'id': 'replacement', 'parlayStyle': 'short'}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(nba_fun_record, 'rows', return_value={key: original}):
            root = Path(tmp)
            (root / 'data').mkdir()
            log = root / 'data/x-posted.json'
            ctx = context()
            ctx.now, ctx.latest = now, {}
            for state, x_sent, blocked in [('sent', False, True), ('deleted', False, False), ('deleted', True, True)]:
                with self.subTest(state=state, x_sent=x_sent):
                    post['discord'].update(state=state, deletedAt='2026-11-20T18:58:00Z')
                    post['sentAt'] = '2026-11-20T18:57:00Z' if x_sent else None
                    log.write_text(json.dumps({'posts': [post]}))
                    ctx.risk_external, _ = staking.external(root, now)
                    self.assertEqual(key in ctx.risk_external, blocked)
                    self.assertEqual(gates.longshot_one_per_day(candidate, ctx).ok, not blocked)

    def test_climb_is_separately_funded_from_owner_cutover(self):
        ctx = context()
        ctx.now = staking.SEPARATE_CLIMB
        kickoff = '2026-11-20T01:15:00Z'
        rung = dict(id='rung', kickoff=kickoff, parlayType='ladder', ladder={'stake': 95})
        straight = dict(id='fifth', kickoff=kickoff, riskUnits=1)
        ctx.first = {str(i): dict(straight, id=str(i)) for i in range(4)}
        ctx.first['rung'] = rung
        self.assertEqual(staking.units(rung), 3.8)
        self.assertIsNone(staking.check(straight, ctx))
        self.assertIsNone(staking.check(rung, ctx))
        self.assertIsNotNone(staking.check(dict(rung, ladder={}), ctx))
        ctx.now -= timedelta(seconds=1)
        self.assertIn('exceeds', staking.check(straight, ctx))
        self.assertIn('exceeds', staking.check(rung, ctx))
        ctx.games = {str(i): dict(league='CBB', kickoff=kickoff) for i in range(8)}
        self.assertEqual(staking.limit(ctx.now.date(), ctx.games, ctx.now), 5)
        self.assertEqual(staking.limit(ctx.now.date(), ctx.games, staking.SEPARATE_CLIMB), 8)

    def test_owner_daily_five_target_and_big_slate_capacity_are_prospective(self):
        now=datetime(2026,11,9,15,tzinfo=timezone.utc)
        self.assertEqual(staking.limit(now.date(),{},now),5)
        sunday=now.date()-timedelta(days=1)
        self.assertEqual(staking.limit(sunday,{},now),8)
        games={str(i):dict(league='NBA',kickoff='2026-11-09T23:00:00Z') for i in range(8)}
        self.assertEqual(staking.limit(now.date(),games,now),8)
        before=staking.CAP_EFFECTIVE-timedelta(seconds=1)
        self.assertEqual(staking.limit(sunday,{},before),5)
        self.assertEqual(staking.limit(datetime(2026,10,23).date(),{},now),3)

    def test_same_day_step4_requires_step3_win_and_exact_banked_rollover(self):
        ctx = context();ctx.now=datetime(2026,11,8,21,tzinfo=timezone.utc)
        start='2026-11-08T18:00:00Z'
        ctx.first={str(i):dict(pick(str(i),1),kickoff=start) for i in range(4)}
        prior='NFL-2026-W9-ladder-1108-c4s3-fd'
        ctx.first[prior]=dict(pick(prior),kickoff=start,parlayType='ladder',ladder=dict(stake=76,nextStake=95))
        rung=dict(pick('NFL-2026-W9-ladder-1108-c4s4-fd'),kickoff='2026-11-09T01:20:00Z',
                  parlayType='ladder',ladder=dict(run=4,step=4,stake=95))
        self.assertIsNotNone(staking.check(rung,ctx))
        ctx.latest={prior:dict(result='loss')}
        self.assertIsNotNone(staking.check(rung,ctx))
        ctx.latest={prior:dict(result='win')}
        self.assertIsNone(staking.check(rung,ctx))
        for stake in (96,50):
            self.assertIsNotNone(staking.check(dict(rung,ladder=dict(run=4,step=4,stake=stake)),ctx))
        self.assertIsNotNone(staking.check(dict(rung,id='NFL-2026-W9-ladder-1108-c4s5-fd'),ctx))
        ctx.first['extra']=dict(pick('extra',.01),kickoff=start)
        self.assertIn('exceeds 10.84u',staking.check(rung,ctx))

    def test_nov8_owner_exception_is_exact_step_and_date_only(self):
        ctx = context()
        ctx.now = datetime(2026, 11, 8, 13, tzinfo=timezone.utc)
        start = '2026-11-08T14:30:00Z'
        ctx.first = {str(i): dict(pick(str(i), 1), kickoff=start) for i in range(4)}
        rung = dict(pick('NFL-2026-W9-ladder-1108-c4s3-fd'), kickoff=start,
                    parlayType='ladder', ladder=dict(run=4, step=3, stake=76))
        self.assertIsNone(staking.check(rung, ctx))
        for changed in (dict(rung, id='other'),
                        dict(rung, ladder=dict(run=4, step=4, stake=76)),
                        dict(rung, ladder=dict(run=4, step=3, stake=77))):
            self.assertIn('exceeds 5u', staking.check(changed, ctx))
        ctx.first['extra'] = dict(pick('extra', .01), kickoff=start)
        self.assertIn('exceeds 7.04u', staking.check(rung, ctx))
        ctx.first.pop('extra')
        ctx.first[rung['id']] = dict(rung, result='win')
        self.assertIn('exceeds 5u', staking.check(dict(pick('new', 1), kickoff=start), ctx))
        ctx.now = datetime(2026, 11, 9, 13, tzinfo=timezone.utc)
        ctx.first['extra'] = dict(pick('extra', 1), kickoff=start)
        self.assertIn('exceeds 8u', staking.check(rung, ctx))

    def test_regular_nba_and_football_share_the_straight_count_ceiling(self):
        ctx=context();ctx.now=datetime(2026,10,28,19,tzinfo=timezone.utc)
        make=lambda key,league:dict(pick(key,league=league),kickoff='2026-10-28T23:00:00Z')
        ctx.games={str(i):make(str(i),'NBA') for i in range(12)}
        ctx.first={str(i):make(str(i),'CFB') for i in range(8)}
        self.assertIn('straight-count cap is 8',staking.check(make('NBA-new','NBA'),ctx))
        ctx.risk_external={'NBA-open':make('NBA-open','NBA')}
        ctx.first.pop('7')
        self.assertIn('straight-count cap is 8',staking.check(make('CFB-new','CFB'),ctx))
        ctx.first.pop('6')
        self.assertIsNone(staking.check(make('NBA-new','NBA'),ctx))
        ctx.games={};ctx.first={str(i):make(str(i),'CFB') for i in range(4)}
        self.assertIn('straight-count cap is 5',staking.check(make('NBA-new','NBA'),ctx))
        ctx.risk_external={'personal':dict(make('personal','NBA'),personalTicket=True, riskUnits=.25)}
        self.assertIsNone(staking.check(make('NBA-new','NBA'),ctx))
        unstaked=dict(make('personal','NBA'),personalTicket=True)
        unstaked['riskUnits']=None
        ctx.risk_external={'personal':unstaked}
        self.assertIsNone(staking.check(make('NBA-new','NBA'),ctx))
    def test_prospective_stakes_and_legacy_results(self):
        for lane, old, new in [('best_bet', 1, .5), ('chef_pick', 2, 1)]:
            row = pick(lane=lane, units=old)
            self.assertEqual(staking.expected(row), old)
            self.assertEqual(staking.apply(dict(row), NOW)['riskUnits'], new)
            self.assertEqual(staking.apply(dict(row), NOW.replace(day=22)), row)
            self.assertEqual(row['riskUnits'], old)

    def test_shared_cap_counts_settled_and_private_rows_without_recycling(self):
        ctx = context()
        ctx.first = {'old': pick('old', 1, result='win'), 'pending': pick('pending', 1, _pendingRelease=True)}
        ctx.risk_external = {'nba': pick('nba', .5), 'fun': pick('fun', .25, result='cashout')}
        self.assertIn('exceeds 3u', staking.check(pick(), ctx))
        self.assertIsNone(staking.check(pick(units=.25), ctx))

    def test_self_and_duplicate_reservations_not_double_counted(self):
        ctx = context()
        ctx.first = {'new': pick(), 'old': pick('old', 2.5)}
        ctx.risk_external = {'old': pick('old', 2.5)}
        self.assertIsNone(staking.check(pick(), ctx))

    def test_previous_day_and_withdrawn_private_do_not_consume(self):
        ctx = context()
        ctx.first = {'yesterday': dict(pick('yesterday', 9), kickoff='2026-10-23T02:00:00Z'),
                     'held': pick('held', 9, _pendingRelease=True, held=True)}
        self.assertIsNone(staking.check(pick(), ctx))

    def test_climb_actual_dollars_and_unknown_stakes(self):
        self.assertEqual(staking.units(pick(parlayType='ladder', ladder={'stake': 50})), 2)
        ctx = context()
        ctx.first = {'climb': pick('climb', parlayType='ladder', ladder={'stake': 75})}
        self.assertIn('exceeds 3u', staking.check(pick(), ctx))
        for value in (None, '50', True, float('nan'), -1):
            self.assertIsNone(staking.units(pick(parlayType='ladder', ladder={'stake': value})))
        ctx.first = {'personal': pick('personal', None)}
        self.assertIn('stake unknown', staking.check(pick(), ctx))

    def test_big_slate_includes_nba_and_weekends(self):
        on = NOW.date()
        games = {str(i): dict(pick(), league='NBA') for i in range(8)}
        self.assertEqual(staking.limit(on, games), 5)
        games.pop('0')
        self.assertEqual(staking.limit(on, games), 3)
        self.assertEqual(staking.limit(on.replace(day=24), {}), 5)

    def test_missing_day_is_not_a_budget_bypass(self):
        self.assertIn('missing game day', staking.check({'riskUnits': .5}, context()))

    def test_pending_art_is_regenerated_but_already_sent_stake_is_immutable(self):
        row = {'id': 'new', 'pick': pick(units=1, lane='best_bet'), 'caption': 'old',
               'card': 'old.png', 'precheckedAt': '2026-10-23T14:00:00Z'}
        ctx = context(latest={})
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(run, 'CONF', Path(folder)):
            release_queue.save(Path(folder), {'plays': [row]})
            updated = run.normalize_private_stake(row, ctx, NOW)
            self.assertEqual(updated['pick']['riskUnits'], .5)
            self.assertIsNone(updated['caption'])
            self.assertIsNone(updated['precheckedAt'])
            self.assertTrue(updated['card'].endswith('-staking-v1.png'))
            self.assertEqual(ctx.first['new']['riskUnits'], .5)
            sent = dict(row, discordSentAt='2026-10-23T14:00:00Z')
            self.assertEqual(run.normalize_private_stake(sent, ctx, NOW), sent)

    def test_nba_publication_cannot_bypass_football_exposure(self):
        offer = pick(league='NBA', season=2027, seasonType=2, marketType='total',
            line=221.5, odds=-110, oppositeOdds=-110, book='DraftKings',
            retrievedAt='2026-10-23T17:00:00Z', rawChance=.60,
            source='https://www.espn.com/nba/', sideVerified=True,
            exactLineVerified=True, roleChecked=True, stakingPolicy=staking.VERSION)
        ctx = context()
        ctx.first = {'football': pick('football', 3)}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(gates, 'Stores') as stores, \
                mock.patch.object(release_queue, 'merge_context'):
            stores.return_value.as_of.return_value = ctx
            root = Path(folder) / 'data' / 'nba-trial'
            with self.assertRaisesRegex(ValueError, 'shared exposure:'):
                nba_trial.record_publish(offer, NOW, root, preview_sent='2026-10-23T12:00:00Z')
            self.assertFalse(root.exists())

    def test_nba_grading_uses_each_original_stake(self):
        rows = [{'id': 'old', 'type': 'publish', 'odds': 100, 'riskUnits': 1},
                {'id': 'new', 'type': 'publish', 'odds': 100, 'riskUnits': .5},
                {'id': 'old', 'type': 'settle', 'result': 'win', 'source': 'ESPN'},
                {'id': 'new', 'type': 'settle', 'result': 'loss', 'source': 'ESPN'}]
        self.assertEqual(nba_trial.snapshot(rows)['units'], .5)

    def test_pending_release_requires_latest_exact_price(self):
        row = {'league': 'CFB', 'pick': pick(book='DraftKings', odds=-108,
               quotedAt='2026-10-23T14:25:00Z', expiresAt='2026-10-23T21:30:00Z')}
        with mock.patch.object(gates, 'totals_policy', return_value=gates.Decision(True, 'test', 'ok')), \
                mock.patch.object(gates, 'exact_price_pairs', return_value=[{'book': 'DraftKings', 'side': -110}]):
            self.assertIn('latest capture', run.private_release_refusal(row, context(), NOW))
        with mock.patch.object(gates, 'totals_policy', return_value=gates.Decision(True, 'test', 'ok')), \
                mock.patch.object(gates, 'exact_price_pairs', return_value=[{'book': 'DraftKings', 'side': -108}]):
            self.assertIsNone(run.private_release_refusal(row, context(), NOW))


if __name__ == '__main__':
    unittest.main()

class October29StakesTests(unittest.TestCase):
    def test_dated_best_and_chef_stakes_preserve_old_policy(self):
        before=staking.CURRENT_EFFECTIVE.replace(second=40)
        now=staking.CURRENT_EFFECTIVE
        for lane,old,new in [('best_bet',.5,1),('chef_pick',1,2)]:
            original={'lane':lane,'stakingPolicy':staking.VERSION,'riskUnits':old}
            self.assertEqual(staking.apply(dict(original),before),original)
            revised=staking.apply(dict(original),now)
            self.assertEqual(revised['riskUnits'],new)
            self.assertEqual(revised['stakingPolicy'],staking.CURRENT_VERSION)
            self.assertEqual(staking.expected(original),old)
            self.assertEqual(original['riskUnits'],old)
        self.assertEqual(staking.apply({'lane':'gut_call','riskUnits':.5},now)['riskUnits'],.5)
        ticket={'legs':[{'id':'one'}],'riskUnits':.25}
        self.assertEqual(staking.apply(dict(ticket),now),ticket)
        self.assertEqual(staking.apply({'league':'NBA'},now)['riskUnits'],1)

    def test_new_size_uses_existing_caps_without_recycling(self):
        ctx=context();ctx.now=staking.CURRENT_EFFECTIVE
        ctx.first={'old':dict(pick('old',2,result='win'),kickoff='2026-10-29T23:00:00Z')}
        ordinary=staking.apply(dict(pick('new',lane='best_bet'),kickoff='2026-10-29T23:00:00Z'),ctx.now)
        chef=staking.apply(dict(pick('chef',lane='chef_pick'),kickoff='2026-10-29T23:00:00Z'),ctx.now)
        self.assertIsNone(staking.check(ordinary,ctx))
        self.assertIn('exceeds 3u',staking.check(chef,ctx))

    def test_frozen_prop_proof_is_separate_from_stake_authorization(self):
        now=staking.CURRENT_EFFECTIVE
        offer=staking.apply(dict(marketType='player',stat='pts',riskUnits=.5),now)
        proof=staking.prop_research_copy(offer,now)
        self.assertEqual(offer['riskUnits'],1)
        self.assertEqual(proof['riskUnits'],.5)
        self.assertEqual(proof['stat'],'pts')
        for value in (True,2,.5,None):
            changed=dict(offer,riskUnits=value)
            self.assertEqual(staking.prop_research_copy(changed,now),changed)

    def test_never_public_pending_card_gets_new_stake_and_art_version(self):
        now=staking.CURRENT_EFFECTIVE
        row={'id':'private','pick':dict(pick(lane='best_bet'),stakingPolicy=staking.VERSION),
             'caption':'old half-unit copy','card':'old.png','precheckedAt':'2026-10-29T12:00:00Z'}
        ctx=context(latest={});ctx.now=now
        with tempfile.TemporaryDirectory() as folder,mock.patch.object(run,'CONF',Path(folder)):
            release_queue.save(Path(folder),{'plays':[row]})
            changed=run.normalize_private_stake(row,ctx,now)
            self.assertEqual(changed['pick']['riskUnits'],1)
            self.assertIsNone(changed['caption'])
            self.assertTrue(changed['card'].endswith('-staking-v2.png'))
            public=dict(row,publicPath='research/already-public.json')
            self.assertEqual(run.normalize_private_stake(public,ctx,now),public)
