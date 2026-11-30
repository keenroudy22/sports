import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import cbb_picks as cbb
import boxscores
import staking

NOW=datetime(2026,11,3,15,tzinfo=timezone.utc)

def fixture():
    g=dict(id='CBB-123',status='scheduled',seasonType='regular-season',timeConfirmed=True,neutral=False,
        kickoff='2026-11-04T00:00:00Z',season=2027,teams={
            'home':dict(id='1',abbreviation='HOME',name='Home Team'),
            'away':dict(id='2',abbreviation='AWAY',name='Away Team')})
    terms=dict(marketType='total',direction='under',line=150.5,odds=-110,oppositeOdds=-110)
    return dict(id='CBB-20261103-123-under-150-5-dk',eventId=g['id'],game=g,league='CBB',
        selectionMethod=cbb.METHOD,period='full_game',alternate=False,riskUnits=1,
        stakingPolicy=staking.CURRENT_VERSION,**terms,
        quote=dict(**terms,book='DraftKings',verified=True,source='https://sportsbook.draftkings.com/event/test/123',
            receipt='/private/quote.png',checkedAt=boxscores.stamp(NOW)),
        review=dict(reviewer='kookn-desk',approved=True,checkedAt=boxscores.stamp(NOW),why='Current rotation supports a slower matchup.',
            countercase='Hot shooting can beat this total.',availability='Both current team reports reviewed.',sources=[
                dict(teamId=t,url='https://team.example/preview',fact='Current role verified.',checkedAt=boxscores.stamp(NOW)) for t in ('1','2')]))

def context():
    return SimpleNamespace(now=NOW,games={},first={},latest={},risk_external={},risk_games={'CBB-123':fixture()['game']})

class CBBPicksTests(unittest.TestCase):
    def test_selection_pause_holds_new_picks_without_suppressing_existing_grades(self):
        now = staking.CBB_REVIEW_HOLD_FROM
        play = fixture()
        self.assertEqual(cbb.refusal(play, now), staking.CBB_REVIEW_HOLD)
        self.assertFalse(cbb.current_match(play, now))
        with patch.object(cbb, 'public_rows', return_value=[play]):
            self.assertEqual(cbb.plans(now, {'posts': []}, for_discord=True), [])
            self.assertFalse(cbb.discord_delivery_due(now, {'posts': []}))
        play.update(result='win', actual=2, book='DraftKings')
        self.assertIn('CBB FINAL', cbb.result_text(play))

    def test_recap_dates_and_labels_actual_market_without_changing_grade(self):
        p=fixture();p.update(result='win',actual=2,book='DraftKings',marketType='spread',direction='away',line=11.5)
        before=copy.deepcopy(p)
        text=cbb.result_text(p)
        self.assertIn('CBB FINAL · Nov 03',text)
        self.assertIn('AWAY scoring margin: +2',text)
        self.assertNotIn('Actual:',text)
        self.assertEqual(p,before)
        p.update(marketType='total',actual=155)
        self.assertEqual(cbb.result_detail(p),'Game total: 155')

    def test_owner_deleted_result_is_not_planned_again(self):
        p=fixture();p.update(result='win',actual=2,book='DraftKings',settledAt=boxscores.stamp(NOW))
        entry=dict(id=cbb.result_key(p),deletedAt=boxscores.stamp(NOW),doNotRepost=True)
        with patch.object(cbb,'public_rows',return_value=[p]),patch.object(cbb,'current_match',return_value=False):
            self.assertEqual(cbb.plans(NOW,{'posts':[entry]}),[])

    def test_discord_plans_do_not_book_their_own_x_slots(self):
        a, b = fixture(), fixture()
        b['id'] += '-second'
        entries = [dict(id=p['id'], cbbDiscordOnly=True,
                        dueAt=boxscores.stamp(NOW+timedelta(minutes=m)))
                   for p, m in ((a, 10), (b, 30))]
        with patch.object(cbb,'public_rows',return_value=[a,b]):
            plans = cbb.plans(NOW, {'posts':entries})
            self.assertEqual([p[0] for p in plans],[a['id'],b['id']])
            self.assertGreaterEqual(plans[1][3]-plans[0][3],timedelta(minutes=10))
            entries[0]['bufferAttemptAt'] = boxscores.stamp(NOW)
            plans = cbb.plans(NOW, {'posts':entries})
            self.assertEqual([p[0] for p in plans],[b['id']])
            self.assertGreaterEqual(plans[0][3],NOW+timedelta(minutes=20))   # ten minutes after the first play (Nov 30)

    def test_individual_final_fits_between_reserved_posts_at_result_spacing(self):
        pick=fixture()
        pick.update(result='win',actual=144,book='DraftKings',settledAt=boxscores.stamp(NOW))
        original=dict(id=pick['id'],sentAt=boxscores.stamp(NOW-timedelta(hours=2)),tweetId='123456789')
        reserved=[('one','receipt','text',NOW+timedelta(minutes=5),'one'),
                  ('two','receipt','text',NOW+timedelta(minutes=26),'two')]
        with patch.object(cbb,'public_rows',return_value=[pick]):
            plans=cbb.plans(NOW,{'posts':[original]},reserved=reserved)
        self.assertEqual(len(plans),1)
        self.assertEqual(plans[0][3],NOW+timedelta(minutes=15))

    def test_long_college_names_render_without_rewriting_fixture(self):
        import nba_trial,pick_card
        p=fixture();p['marketType']='spread';p['direction']='away';p['line']=11.5
        p['game']['teams']['away'].update(name='South Dakota State Jackrabbits',shortName='S Dakota St')
        p['game']['teams']['home'].update(name='Kansas State Wildcats',shortName='Kansas St')
        with tempfile.TemporaryDirectory() as d, patch.object(cbb,'public_rows',return_value=[p]), patch.object(pick_card,'render') as output:
            cbb.render(Path(d))
            svg=output.call_args.args[0]
            self.assertIn('DAKOTA ST',svg)
            self.assertNotIn('SOUTH DAKOTA STATE JACKRABBITS',svg)
            self.assertEqual(p['game']['teams']['away']['name'],'South Dakota State Jackrabbits')

    def test_settled_art_has_result_label_and_complete_team_palette(self):
        import pick_card,ticket_kit
        p=fixture();p.update(result='loss',actual=160,book='DraftKings')
        p['game']['teams']['away'].update(name='South Dakota State Jackrabbits',shortName='S Dakota St')
        with tempfile.TemporaryDirectory() as d, patch.object(pick_card,'render') as output:
            cbb.render_result(p,Path(d))
            svg=output.call_args.args[0]
            self.assertIn('FINAL',svg);self.assertIn('CBB PICK · FINAL',svg);self.assertIn('BURNT',svg)
            self.assertIn('DAKOTA ST',svg)
            self.assertNotIn('SOUTH DAKOTA STATE JACKRABBITS',svg)

    def test_source_review_is_distinct_from_probability_approval(self):
        p=fixture();self.assertIsNone(cbb.refusal(p,NOW))
        for k in ('chance','rawChance','fairOdds','expectedValue','calibrated'):
            with self.subTest(k=k):self.assertIsNotNone(cbb.refusal(dict(p,**{k:.6}),NOW))

    def test_stale_wrong_side_missing_team_and_unsupported_market_hold(self):
        for change in ('stale','side','source','team','market','stake','tip'):
            p=fixture()
            if change=='stale':p['quote']['checkedAt']=boxscores.stamp(NOW-timedelta(hours=2))
            if change=='side':p['quote']['direction']='over'
            if change=='source':p['quote']['source']='https://draftkings.com.evil.example/quote'
            if change=='team':p['review']['sources'].pop()
            if change=='market':p['marketType']='player'
            if change=='stake':p['riskUnits']=2
            if change=='tip':p['game']['kickoff']=boxscores.stamp(NOW+timedelta(minutes=5))
            with self.subTest(change=change):self.assertIsNotNone(cbb.refusal(p,NOW))

    def test_original_terms_grade_and_private_quote_stay_separate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();self.assertEqual(cbb.admit(p,context(),NOW,root),1)
            with self.assertRaises(ValueError):cbb.admit(p,context(),NOW,root)
            self.assertEqual(cbb.payload(root,delivered=[])['plays'],[])
            payload=lambda: cbb.payload(root,delivered=cbb.public_rows(root))
            public=json.dumps(payload());self.assertNotIn('/private/',public)
            final=dict(eventId='123',type=2,season=2027,kickoff=p['game']['kickoff'],home={'id':'1'},away={'id':'2'},
                       homeScore=80,awayScore=75,source='https://www.espn.com/final',retrievedAt='2026-11-04T03:00:00Z')
            later=datetime(2026,11,4,4,tzinfo=timezone.utc)
            self.assertEqual(cbb.grade(later,root,[final]),1)
            self.assertEqual(cbb.grade(later,root,[final]),0)
            self.assertEqual(payload()['loss'],1)
            self.assertEqual(payload()['units'],-1)
            final['awayScore']=65
            self.assertEqual(cbb.grade(later,root,[final]),1)
            self.assertEqual(payload()['win'],1)
            self.assertEqual(len([r for r in cbb.rows(root) if r['type']=='settle']),2)
            self.assertEqual(cbb.public_rows(root)[0]['odds'],-110)

    def test_real_hoops_store_final_without_source_grades_once(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();cbb.admit(p,context(),NOW,root)
            final=dict(eventId='123',type=2,state='post',season=2027,
                kickoff=p['game']['kickoff'],home={'id':'1'},away={'id':'2'},
                homeScore=66,awayScore=68,retrievedAt='2026-11-04T03:00:00Z')
            later=datetime(2026,11,4,4,tzinfo=timezone.utc)
            self.assertEqual(cbb.grade(later,root,[final]),1)
            self.assertEqual(cbb.grade(later,root,[final]),0)
            row=cbb.public_rows(root)[0]
            self.assertEqual(row['resultSource'],
                'https://www.espn.com/mens-college-basketball/boxscore/_/gameId/123')
            self.assertEqual(row['odds'],p['odds'])
            self.assertEqual(row['riskUnits'],1)

    def test_neutral_designation_reversal_grades_original_selected_team(self):
        later=datetime(2026,11,4,4,tzinfo=timezone.utc)
        for market, direction, line, expected in [('spread','away',7.5,1), ('spread','home',-7.5,-1), ('total','under',150.5,135)]:
            with self.subTest(market=market,direction=direction), tempfile.TemporaryDirectory() as d:
                p=fixture();p['game']['neutral']=True
                p.update(marketType=market,direction=direction,line=line)
                p['quote'].update(marketType=market,direction=direction,line=line)
                root=Path(d);ctx=context();ctx.risk_games['CBB-123']=p['game'];cbb.admit(p,ctx,NOW,root)
                final=dict(eventId='123',type=2,season=2027,kickoff=p['game']['kickoff'],
                    home={'id':'2'},away={'id':'1'},homeScore=68,awayScore=67,retrievedAt='2026-11-04T03:00:00Z')
                for field, value in [('season',2026),('kickoff','2026-11-04T00:01:00Z'),('eventId','456'),('away',{'id':'3'})]:
                    self.assertEqual(cbb.grade(later,root,[dict(final,**{field:value})]),0)
                self.assertEqual(cbb.grade(later,root,[final]),1)
                self.assertEqual(cbb.grade(later,root,[final]),0)
                settled=cbb.public_rows(root)[0]
                self.assertEqual(settled['actual'],expected)
                self.assertEqual(settled['line'],line)
                self.assertEqual(settled['game'],p['game'])

    def test_non_neutral_designation_reversal_stays_held(self):
        with tempfile.TemporaryDirectory() as d:
            p=fixture();root=Path(d);cbb.admit(p,context(),NOW,root)
            final=dict(eventId='123',type=2,season=2027,kickoff=p['game']['kickoff'],
                home={'id':'2'},away={'id':'1'},homeScore=68,awayScore=67,retrievedAt='2026-11-04T03:00:00Z')
            self.assertEqual(cbb.grade(datetime(2026,11,4,4,tzinfo=timezone.utc),root,[final]),0)

    def test_neutral_session_delay_preserves_original_terms_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=fixture();p['game']['neutral']=True
            ctx=context();ctx.risk_games[p['eventId']]=p['game']
            root=Path(d);cbb.admit(p,ctx,NOW,root)
            f=dict(eventId='123',type=2,season=2027,neutral=True,
                kickoff='2026-11-04T01:43:00Z',home={'id':'1'},away={'id':'2'},
                homeScore=88,awayScore=83,retrievedAt='2026-11-04T03:00:00Z')
            later=datetime(2026,11,4,4,tzinfo=timezone.utc)
            for change in [dict(eventId='456'),dict(season=2026),dict(home={'id':'3'}),
                           dict(neutral=False),dict(kickoff='2026-11-04T03:01:00Z')]:
                self.assertEqual(cbb.grade(later,root,[dict(f,**change)]),0)
            self.assertEqual(cbb.grade(later,root,[f]),1)
            self.assertEqual(cbb.grade(later,root,[f]),0)
            row=cbb.public_rows(root)[0]
            self.assertEqual(row['kickoff'],p['game']['kickoff'])
            self.assertEqual(row['odds'],p['odds'])
            self.assertEqual(row['actual'],171)

    def test_future_final_is_not_graded(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();cbb.admit(p,context(),NOW,root)
            f=dict(eventId='123',type=2,season=2027,kickoff=p['game']['kickoff'],home={'id':'1'},away={'id':'2'},
                homeScore=70,awayScore=60,source='https://example.com',retrievedAt='2026-11-04T04:00:00Z')
            self.assertEqual(cbb.grade(NOW,root,[f]),0)

    def test_shared_cap_includes_cbb_and_never_replenishes_after_loss(self):
        with tempfile.TemporaryDirectory() as d:
            ctx=context();ctx.risk_external={'old':dict(id='old',league='NBA',kickoff='2026-11-03T23:00:00Z',riskUnits=3,result='loss')}
            with self.assertRaisesRegex(ValueError,'shared exposure'):cbb.admit(fixture(),ctx,NOW,Path(d))

    def test_delivery_reservation_blocks_ambiguous_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();cbb.admit(p,context(),NOW,root)
            self.assertTrue(cbb.reserve_delivery(p['id'],NOW,root))
            self.assertFalse(cbb.reserve_delivery(p['id'],NOW,root))
            cbb.delivery_failed(p['id'],NOW,root)
            self.assertTrue(cbb.reserve_delivery(p['id'],NOW,root))

    def test_caption_keeps_exact_terms_units_playbook_and_age(self):
        text=cbb.caption(dict(fixture(),book='DraftKings'))
        self.assertIn('UNDER 150.5',text);self.assertIn('@Playbook',text)
        self.assertIn('21+ only',text);self.assertNotIn('/private/',text)

    def test_san_diego_caption_and_result_use_the_school_name(self):
        import social_style

        play = dict(fixture(), book='DraftKings')
        play['game']['teams']['home'].update(abbreviation='USD', name='San Diego Toreros', shortName='San Diego')
        text = cbb.caption(play)
        self.assertIn('AWAY at San Diego', text)
        self.assertFalse(social_style.privacy_issues(text))

        final = dict(play, marketType='spread', direction='home', line=-4.5, result='win', actual=8)
        text = cbb.result_text(final)
        self.assertIn('San Diego -4.5', text)
        self.assertFalse(social_style.privacy_issues(text))

    def test_san_diego_card_recovers_before_send_without_replacing_posted_art(self):
        import daily_potd
        import social_style

        play = dict(fixture(), book='DraftKings')
        play['game']['teams']['home'].update(abbreviation='USD', name='San Diego Toreros', shortName='San Diego')
        key = daily_potd.card_key(play)
        with tempfile.TemporaryDirectory() as folder, patch.object(cbb, 'public_rows', return_value=[play]), \
                patch('pick_card.render') as render:
            target = Path(folder)/(key+'.png')
            target.write_bytes(b'old render without the current social marker')
            cbb.render(folder, posted_keys={key})
            render.assert_not_called()
            cbb.render(folder)
            svg, output = render.call_args.args
            self.assertEqual(output, target)
            self.assertTrue('SAN DIEGO' in svg.upper(), 'The native card should spell out San Diego')
            self.assertFalse(social_style.issues(svg, graphic=True))

    def test_discord_queue_requires_live_art_and_preserves_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();cbb.admit(p,context(),NOW,root);log={'posts':[]}
            with patch('buffer_post.live_card_url',return_value=None):self.assertEqual(cbb.queue_discord(NOW,log,root),0)
            with patch('buffer_post.live_card_url',return_value='https://keenroudy.com/card.png'),patch('buffer_post.ticket_art_live',return_value=True),patch('buffer_post.plain_art_live',return_value=True):
                self.assertEqual(cbb.queue_discord(NOW,log,root),1)
                self.assertEqual(cbb.queue_discord(NOW,log,root),0)
            self.assertEqual(log['posts'][0]['discord']['destination'],'plays')
            self.assertNotIn('sentAt',log['posts'][0])

    def test_current_discord_pick_can_arrive_when_x_slots_outlast_the_quote(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            cbb.admit(fixture(),context(),NOW,root)
            log={'posts':[]}
            with patch('buffer_post.free_slot',return_value=NOW+timedelta(hours=2)), \
                 patch('buffer_post.live_card_url',return_value='https://keenroudy.com/card.png'), \
                 patch('buffer_post.ticket_art_live',return_value=True), \
                 patch('buffer_post.plain_art_live',return_value=True):
                self.assertFalse(cbb.plans(NOW,log,root))
                self.assertEqual(cbb.queue_discord(NOW,log,root),1)
                self.assertIsNone(log['posts'][0]['dueAt'])
                self.assertEqual(cbb.queue_discord(NOW,log,root),0)
                self.assertFalse(cbb.queue_discord(NOW+timedelta(hours=1),{'posts':[]},root))

    def test_canonical_fixture_prevents_wrong_matchup(self):
        with tempfile.TemporaryDirectory() as d:
            p=fixture();p['game']['teams']['home']['id']='other';p['review']['sources'][0]['teamId']='other'
            with self.assertRaisesRegex(ValueError,'fixture'):
                cbb.admit(p,context(),NOW,Path(d))

    def test_result_uses_same_original_discord_destination_once(self):
        import discord_post
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();cbb.admit(p,context(),NOW,root)
            final=dict(eventId='123',type=2,season=2027,kickoff=p['game']['kickoff'],home={'id':'1'},away={'id':'2'},
                homeScore=80,awayScore=75,source='https://www.espn.com/final',retrievedAt='2026-11-04T03:00:00Z')
            later=datetime(2026,11,4,4,tzinfo=timezone.utc);cbb.grade(later,root,[final])
            log={'posts':[dict(id=p['id'],kind='buffer:cbb-pick',cbbPick=True,discord={'state':'sent','destination':'plays'})]}
            self.assertEqual(cbb.queue_results(log,later,root),1)
            sent=[]
            with patch('discord_post.send_message',side_effect=lambda url,text,**kw:sent.append((url,text))):
                discord_post.mirror_sent(log,later,url='plays',wins_url='wins',research_url='research')
                self.assertEqual(cbb.queue_results(log,later,root),0)
                discord_post.mirror_sent(log,later,url='plays',wins_url='wins',research_url='research')
            self.assertEqual(len(sent),1);self.assertEqual(sent[0][0],'plays')
            self.assertIn('Game total: 155',sent[0][1])
            self.assertIn('CBB FINAL · Nov 03',sent[0][1])
            self.assertIn('21+ only',sent[0][1])

    def test_expired_queued_play_cancels_without_removing_original(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=fixture();cbb.admit(p,context(),NOW,root)
            later=NOW+timedelta(hours=2);cancel=[]
            e=dict(id=p['id'],kind='buffer:cbb-pick',bufferPostId='post',dueAt=boxscores.stamp(later+timedelta(minutes=10)))
            self.assertTrue(cbb.precheck(later,{'posts':[e]},root,delete=cancel.append))
            self.assertEqual(cancel,['post']);self.assertEqual(len(cbb.public_rows(root)),1)

if __name__=='__main__':unittest.main()
