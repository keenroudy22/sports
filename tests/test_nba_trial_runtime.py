import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import nba_trial_runtime as rt
import nba_trial as nt
import nba_capture,boxscores
from test_nba_trial import offer,NOW

class TrialRuntimeTests(unittest.TestCase):
 def test_regular_nba_uses_current_activation_without_an_old_preview_approval_file(self):
  moment=datetime(2026,10,28,19,tzinfo=timezone.utc)
  self.assertTrue(rt.review_ready(moment,readiness=True))
  self.assertFalse(rt.review_ready(moment,readiness=False))
  with patch.dict('os.environ',{'KEENROUDY_NBA_TRIAL':'0'}):
   self.assertFalse(rt.review_ready(moment,readiness=True))
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def review(self):return {'delivered':True,'vetoed':False,'sentAt':'2026-10-09T22:00:00Z','pngSHA256':hashlib.sha256((rt.ROOT/'design/final/nba-trial-preview.png').read_bytes()).hexdigest()}
 def test_opening_review_hash_and_veto_fail_closed(self):
  self.assertTrue(rt.review_ready(NOW,self.review(),readiness=True))
  self.assertFalse(rt.review_ready(NOW,self.review(),readiness=False))
  self.assertFalse(rt.review_ready(NOW-timedelta(days=11),self.review(),readiness=True))
  r=self.review();r['vetoed']=True;self.assertFalse(rt.review_ready(NOW,r,readiness=True))
  r=self.review();r['pngSHA256']='wrong';self.assertFalse(rt.review_ready(NOW,r,readiness=True))
  with patch.dict('os.environ',{'KEENROUDY_NBA_TRIAL':'0'}):self.assertFalse(rt.review_ready(NOW,self.review(),readiness=True))
 def test_integer_line_excludes_push_and_unknown_variance_holds(self):
  self.assertLess(rt.total_chance(220,20,220,'under'),.5)
  self.assertAlmostEqual(rt.total_chance(220,20,220.5,'under')+rt.total_chance(220,20,220.5,'over'),1)
  with self.assertRaises(ValueError):rt.total_chance(220,0,220.5,'under')
 def test_support_uses_actual_regular_season_and_never_opposing_numbers(self):
  game={'season':2027,'teams':{'home':{'id':'1','abbreviation':'A'},'away':{'id':'2','abbreviation':'B'}}}
  history=[{'season':2026,'type':2,'kickoff':f'2026-04-{10+i:02d}T00:00:00Z','home':{'id':'1'},'away':{'id':'2'},'homeScore':100,'awayScore':100} for i in range(5)]
  self.assertEqual(len(rt.support(game,220.5,'under',history,NOW)),2)
  self.assertEqual(rt.support(game,220.5,'over',history,NOW),[])
 def test_publication_keeps_game_metadata_and_grades_only_known_matching_final(self):
  play={**offer(),'eventId':'NBA-1','direction':'under','game':{'teams':{}},'reasons':['Source 1','Source 2'],'projection':210.,'model':'hoops-v1'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  self.assertEqual(rt.public_rows(self.root)[0]['eventId'],'NBA-1')
  boxes=self.root/'boxes';boxes.mkdir()
  final={'eventId':'NBA-1','seasonType':2,'kickoff':play['kickoff'],'teams':{'1':{'score':100},'2':{'score':101}},'source':'https://site.api.espn.com/nba/summary'}
  boxscores.append(boxes/'nba-2027.jsonl',[final])
  self.assertEqual(rt.grade(NOW+timedelta(days=1),self.root,boxes),1)
  self.assertEqual(rt.grade(NOW+timedelta(days=1),self.root,boxes),0)
  self.assertEqual(nt.snapshot(rt.rows(self.root))['win'],1)
  boxscores.append(boxes/'nba-2027.jsonl',[{**final,'teams':{'1':{'score':120},'2':{'score':121}}}])
  self.assertEqual(rt.grade(NOW+timedelta(days=2),self.root,boxes),1)
  self.assertEqual(nt.snapshot(rt.rows(self.root))['loss'],1)
 def test_settlement_refresh_targets_only_ended_published_games_without_boxes(self):
  play={**offer(),'eventId':'NBA-1','direction':'under','game':{'teams':{}},'reasons':['Source 1','Source 2'],'projection':210.,'model':'hoops-v1'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  boxes=self.root/'boxes';boxes.mkdir()
  kickoff=boxscores.instant(play['kickoff'])
  with patch('sport_box.refresh_events',return_value={'captured':1}) as refresh:
   self.assertEqual(rt.refresh_published_finals(kickoff+timedelta(hours=2),self.root,boxes),
                    {'captured':0,'errors':0,'requests':0,'events':[]})
   refresh.assert_not_called()
   self.assertEqual(rt.refresh_published_finals(kickoff+timedelta(hours=4),self.root,boxes),{'captured':1})
   self.assertEqual(refresh.call_args.args[0],['NBA-1'])
  boxscores.append(boxes/'nba-2027.jsonl',[{'eventId':'NBA-1'}])
  with patch('sport_box.refresh_events') as refresh:
   rt.refresh_published_finals(kickoff+timedelta(hours=5),self.root,boxes)
   refresh.assert_not_called()
 def test_multigame_ticket_finals_use_each_tip_and_share_the_straight_budget(self):
  import nba_fun_record
  trial=self.root/'data/nba-trial';trial.mkdir(parents=True)
  boxes=self.root/'data/sport-box';boxes.mkdir()
  first=NOW+timedelta(hours=1);late=first+timedelta(hours=3)
  path=self.root/nba_fun_record.PATH
  legs=[{'gameId':'NBA-1','kickoff':first.isoformat()},
        {'gameId':'NBA-1','kickoff':first.isoformat()},
        {'gameId':'NBA-2','kickoff':late.isoformat()}]
  ticket={'type':'publish','id':'ticket','publishedAt':NOW.isoformat(),
          'firstKickoff':first.isoformat(),'legs':legs}
  boxscores.append(path,[ticket])
  self.assertEqual(rt.pending_final_games(NOW-timedelta(seconds=1),trial),[])
  with patch('sport_box.refresh_events') as refresh:
   rt.refresh_published_finals(first+timedelta(hours=2),trial,boxes)
   refresh.assert_not_called()
   rt.refresh_published_finals(first+timedelta(hours=3),trial,boxes)
   self.assertEqual(refresh.call_args.args[0],['NBA-1'])
   self.assertEqual(refresh.call_args.kwargs['limit'],5)
   boxscores.append(boxes/'nba-2027.jsonl',[{'eventId':'NBA-1'}])
   rt.refresh_published_finals(late+timedelta(hours=3),trial,boxes)
   self.assertEqual(refresh.call_args.args[0],['NBA-2'])
   settled=late+timedelta(hours=4)
   boxscores.append(path,[{'type':'settle','id':'ticket','settledAt':settled.isoformat(),'result':'win'}])
   refresh.reset_mock()
   rt.refresh_published_finals(settled,trial,boxes)
   refresh.assert_not_called()
 def test_candidates_require_known_variance_support_and_clear_current_injuries(self):
  root=self.root/'capture';root.mkdir()
  game={'id':'NBA-1','providerId':'1','league':'NBA','season':2027,'seasonType':'regular-season','kickoff':'2026-10-20T23:00:00Z','status':'scheduled','timeConfirmed':True,'teams':{'home':{'id':'1','abbreviation':'A'},'away':{'id':'2','abbreviation':'B'}}}
  (root/'slate.json').write_text(json.dumps({'games':[game]}))
  snapshot={'retrievedAt':'2026-10-20T13:00:00Z','season':2027,'rows':[]}
  (root/'injuries-current.json').write_text(json.dumps(snapshot))
  quote={'eventId':'1','book':'DraftKings','season':2027,'retrievedAt':'2026-10-20T13:00:00Z','source':'https://sports.core.api.espn.com/nba/odds','current':{'total':{'line':221.5,'over':-110,'under':-110}}}
  nba_capture.append_changed([quote],root/'quotes',lambda r:r['eventId'])
  history=[{'season':2026,'type':2,'kickoff':f'2026-04-{10+i:02d}T00:00:00Z','home':{'id':'1'},'away':{'id':'2'},'homeScore':100,'awayScore':100} for i in range(5)]
  class Model:
   def predict(self,*a):return {'total':210,'sdTotal':20}
  result=rt.candidates(NOW,root,lambda *a:Model(),history)
  self.assertEqual(len(result),1);self.assertFalse(nt.evaluate(result[0],[],NOW,preview_sent='2026-10-09T22:00:00Z'))
  snapshot['rows']=[{'team':'1','status':'Out'}]
  (root/'injuries-current.json').write_text(json.dumps(snapshot))
  coverage={}
  self.assertEqual(rt.candidates(NOW,root,lambda *a:Model(),history,diagnostics=coverage),[])
  self.assertEqual(coverage['holds'],{'unresolved team injury status':1})
  self.assertEqual((coverage['games'],coverage['eligibleGames'],coverage['offers']),(1,0,0))
  for status in ('Available','Active'):
   snapshot['rows']=[{'team':'1','status':status}]
   (root/'injuries-current.json').write_text(json.dumps(snapshot))
   self.assertEqual(len(rt.candidates(NOW,root,lambda *a:Model(),history)),1)
  snapshot['rows']=[{'team':'1','status':'Questionable'}]
  (root/'injuries-current.json').write_text(json.dumps(snapshot))
  self.assertEqual(rt.candidates(NOW,root,lambda *a:Model(),history),[])
 def test_candidates_include_draftkings_moneyline_and_spread_but_no_fanduel_or_props(self):
  root=self.root/'capture';root.mkdir()
  game={'id':'NBA-1','providerId':'1','league':'NBA','season':2027,'seasonType':'regular-season','kickoff':'2026-10-20T23:00:00Z','status':'scheduled','timeConfirmed':True,'teams':{'home':{'id':'1','abbreviation':'A'},'away':{'id':'2','abbreviation':'B'}}}
  (root/'slate.json').write_text(json.dumps({'games':[game]}));(root/'injuries-current.json').write_text(json.dumps({'retrievedAt':'2026-10-20T13:30:00Z','season':2027,'rows':[]}))
  current={'home':{'moneyline':-110,'spreadLine':-1.5,'spreadPrice':-110},'away':{'moneyline':-110,'spreadLine':1.5,'spreadPrice':-110},'total':{'line':221.5,'over':-110,'under':-110}}
  for book in ('DraftKings','FanDuel'):
   nba_capture.append_changed([{'eventId':'1','book':book,'season':2027,'retrievedAt':'2026-10-20T13:30:00Z','source':'https://sports.core.api.espn.com/nba/odds','current':current}],root/'quotes',lambda r:(r['eventId'],r['book']))
  history=[{'season':2026,'type':2,'kickoff':f'2026-04-{10+i:02d}T00:00:00Z','home':{'id':'1'},'away':{'id':'2'},'homeScore':110,'awayScore':100} for i in range(5)]
  class Model:
   def predict(self,*a):return {'total':230,'sdTotal':20,'margin':8,'sdMargin':10,'homeWinProb':.79}
  found=rt.candidates(NOW,root,lambda *a:Model(),history)
  self.assertEqual({row['marketType'] for row in found},{'moneyline','spread'})
  self.assertEqual({row['book'] for row in found},{'DraftKings'})
  self.assertTrue(all(len(row['reasons'])==2 for row in found))
  self.assertTrue(all(nt.model_agreement(row) for row in found if row['marketType']=='moneyline'))
  bad=json.loads(json.dumps(current));bad['away']['spreadLine']=2.5
  nba_capture.append_changed([{'eventId':'1','book':'DraftKings','season':2027,'retrievedAt':'2026-10-20T13:31:00Z','source':'https://sports.core.api.espn.com/nba/odds','current':bad}],root/'quotes',lambda r:(r['eventId'],r['book']))
  coverage={};found=rt.candidates(NOW,root,lambda *a:Model(),history,diagnostics=coverage)
  self.assertEqual({row['marketType'] for row in found},{'moneyline'})
  self.assertEqual(coverage['holds']['spread pair has different thresholds'],1)
 def test_verified_deleted_private_delivery_retries_once_preserving_original(self):
  import x_post
  play={**offer(),'eventId':'NBA-1','direction':'under'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  text='Original checked pick'
  entry=dict(id=play['id'],kind='buffer:nba-trial',nbaPick=True,bufferPostId='deleted-private',
   cancelledAt=boxscores.stamp(NOW-timedelta(minutes=2)),dueAt=boxscores.stamp(NOW+timedelta(minutes=5)),
   nbaHold='Official source unavailable',queuedText=text,textHash=x_post.text_hash(text),
   discord=dict(state='sent',sentAt=boxscores.stamp(NOW-timedelta(minutes=20))))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root,cancelled=entry))
  entry['nbaCancellation']=dict(state='deleted-before-due',priorState='scheduled',postId='deleted-private',
   verifiedAt=boxscores.stamp(NOW),deletedAt=entry['cancelledAt'],textHash=entry['textHash'])
  self.assertTrue(rt.retryable_cancelled(entry,NOW))
  proof=dict(entry['nbaCancellation'],deletedAt=boxscores.stamp(NOW-timedelta(minutes=1)))
  self.assertTrue(rt.retryable_cancelled(dict(entry,nbaCancellation=proof),NOW))
  proof['deletedAt']=entry['dueAt']
  self.assertFalse(rt.retryable_cancelled(dict(entry,nbaCancellation=proof),NOW))
  for changes in ({'link':'https://x.com/me/status/123'}, {'sentAt':boxscores.stamp(NOW)},
                  {'deletedAt':boxscores.stamp(NOW)}, {'error':'unknown create'}, {'queuedText':'Different bet'}):
   self.assertFalse(rt.retryable_cancelled(dict(entry,**changes),NOW))
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root,cancelled=entry))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root,cancelled=entry))
  self.assertEqual(len([r for r in rt.rows(self.root) if r['type']=='publish']),1)

 def test_reserve_delivery_is_once_even_without_buffer_ack(self):
  play={**offer(),'eventId':'NBA-1','direction':'under'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root))

 def test_explicit_past_due_rejection_allows_one_retry(self):
  play={**offer(),'eventId':'NBA-1','direction':'under'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertFalse(rt.record_past_due_rejection(play['id'],NOW-timedelta(seconds=1),self.root))
  rejected_at=NOW+timedelta(seconds=10)
  self.assertTrue(rt.record_past_due_rejection(play['id'],rejected_at,self.root))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertTrue(rt.reserve_delivery(play['id'],rejected_at,self.root))
  self.assertFalse(rt.reserve_delivery(play['id'],rejected_at,self.root))
  self.assertEqual([row['type'] for row in rt.rows(self.root)],
                   ['publish','send-attempt','send-rejected','send-attempt'])

 def test_confirmed_caption_rejection_can_retry_once(self):
  play={**offer(),'eventId':'NBA-1','direction':'under'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertFalse(rt.record_past_due_rejection(play['id'],NOW,self.root,source='timeout'))
  self.assertTrue(rt.record_past_due_rejection(play['id'],NOW,self.root,source=rt.LENGTH_REJECTION))
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertTrue(rt.rows(self.root)[-1]['retryOf'].startswith('caption-length:'))

 def test_a_post_proven_missing_from_buffer_can_retry_once(self):
  play={**offer(),'eventId':'NBA-1','direction':'under'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertTrue(rt.record_past_due_rejection(play['id'],NOW,self.root,source=rt.NOT_IN_BUFFER))
  self.assertTrue(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertFalse(rt.reserve_delivery(play['id'],NOW,self.root))
  self.assertTrue(rt.rows(self.root)[-1]['retryOf'].startswith('not-in-buffer:'))

 def test_render_restores_a_confirmed_current_attachment_before_enforcing_history(self):
  play={'id':'NBA-Reviewed-Player','publishedAt':boxscores.stamp(NOW),'marketType':'player'}
  book={'posts':[{'id':play['id'],'cardKey':'nba-reviewed-player','sentAt':boxscores.stamp(NOW)}]}
  restored=[]
  def restore(folder,keys):
   restored.extend(keys)
   Path(folder).mkdir(parents=True,exist_ok=True)
   (Path(folder)/'nba-reviewed-player.png').write_bytes(b'published attachment')
  with patch.object(rt,'current_plays',return_value=[play]),patch.object(rt,'public_rows',return_value=[play]), \
       patch('x_post.load_log',return_value=book):
   rt.render_due(NOW,self.root,restore=restore)
  self.assertEqual(restored,['nba-reviewed-player'])
 def test_admission_is_one_per_day_and_respects_football_queue_reserve(self):
  play={**offer(),'eventId':'NBA-1','direction':'under','game':{'teams':{}},'reasons':['Source 1','Source 2'],'projection':210.,'model':'hoops-v1'}
  # Admission advances to the real post-capture clock. Freeze that clock too:
  # this queue test must not age its fixed morning quote as the real day passes.
  with patch.dict('os.environ',{'BUFFER_TOKEN':'fixture-token'}),patch.object(rt,'candidates',return_value=[play]),patch.object(rt.nba_readiness,'live_ready',return_value=True),patch.object(rt,'datetime') as clock:
   clock.now.return_value=NOW
   result=rt.admission(NOW,root=self.root,review=self.review(),log_book={'posts':[]},capture=False)
   self.assertEqual(result['state'],'admitted')
   self.assertEqual(rt.admission(NOW,root=self.root,review=self.review(),log_book={'posts':[]},capture=False)['reason'],'one NBA Trial per day')
  other=self.root/'other';other.mkdir()
  busy={'posts':[{'bufferPostId':str(i),'dueAt':'2026-10-20T15:00:00Z'} for i in range(7)]}
  with patch.dict('os.environ',{'BUFFER_TOKEN':'fixture-token'}),patch.object(rt,'candidates',side_effect=AssertionError('No candidate call under pressure')),patch.object(rt.nba_readiness,'live_ready',return_value=True):
   self.assertEqual(rt.admission(NOW,root=other,review=self.review(),log_book=busy,capture=False)['reason'],'football queue reserve')
 def test_trial_audit_catches_missing_public_play_and_wrong_units(self):
  import nba_trial_audit
  play={**offer(),'eventId':'NBA-1','direction':'under','game':{'teams':{}},'reasons':['Source 1','Source 2'],'projection':210.,'model':'hoops-v1'}
  nt.record_publish(play,NOW,self.root,preview_sent='2026-10-09T22:00:00Z')
  record=nt.snapshot(rt.rows(self.root))
  good={'trial':{'record':record,'plays':[{'id':play['id']}]}}
  self.assertEqual(nba_trial_audit.audit(good,self.root,delivered=good['trial']['plays'])['issues'],[])
  self.assertIn('public NBA Trial IDs differ',nba_trial_audit.audit(good,self.root,delivered=[])['issues'])
  good['trial']['plays']=[];self.assertTrue(nba_trial_audit.audit(good,self.root,delivered=[{'id':play['id']}])['issues'])
  good['trial']['record']['units']=4;self.assertTrue(nba_trial_audit.audit(good,self.root,delivered=[])['issues'])
 def test_regular_nba_audit_accepts_distinct_games_without_recounting_football(self):
  import nba_trial_audit
  plays=[]
  for i in range(2):
   plays.append(dict(offer(),id=f'NBA-pick-{i}',eventId=f'NBA-{i}',type='publish',series='NBA Picks',
       publishedAt='2026-10-28T19:00:00Z',kickoff='2026-10-28T23:00:00Z',
       riskUnits=.5,stakingPolicy=nt.staking.VERSION,game={'teams':{}}))
  nba_capture.append_changed(plays,self.root,lambda r:(r['type'],r['id']))
  good={'trial':{'record':nt.snapshot(plays),'plays':plays}}
  self.assertEqual(nba_trial_audit.audit(good,self.root,delivered=plays)['issues'],[])
  self.assertEqual((good['trial']['record']['graded'],good['trial']['record']['units']),(0,0))
  with patch.object(rt,'rows',return_value=[plays[0],dict(plays[1],eventId=plays[0]['eventId'])]):
   self.assertIn('more than one NBA pick per game',nba_trial_audit.audit(good,self.root,delivered=plays)['issues'])
 def test_nba_audit_allows_only_the_owner_approved_replacements(self):
  import nba_trial_audit
  plays=[dict(offer(),id=f'NBA-pick-{i}',eventId=f'NBA-{i}',type='publish',series='NBA Picks',
              publishedAt='2026-10-28T19:00:00Z',kickoff='2026-10-28T23:00:00Z',
              riskUnits=.5,stakingPolicy=nt.staking.VERSION,game={'teams':{}}) for i in range(6)]
  plays.append(dict(plays[0],id='NBA-pick-replacement',publishedAt='2026-10-28T20:00:00Z'))
  nba_capture.append_changed(plays,self.root,lambda r:(r['type'],r['id']))
  good={'trial':{'record':nt.snapshot(plays),'plays':plays}}
  with patch.object(rt,'rows',return_value=plays):
   issues=nba_trial_audit.audit(good,self.root,delivered=plays)['issues']
   self.assertIn('more than one NBA pick per game',issues)
   self.assertIn('NBA daily pick cap exceeded',issues)
   with patch.dict(nt.nba_pick_policy.REPLACED,{'2026-10-28':frozenset({'NBA-pick-0','NBA-pick-1'})}):
    issues=nba_trial_audit.audit(good,self.root,delivered=plays)['issues']
    self.assertNotIn('more than one NBA pick per game',issues)
    self.assertNotIn('NBA daily pick cap exceeded',issues)
   with patch.dict(nt.nba_pick_policy.REPLACED,{'2026-10-28':frozenset({'NBA-pick-1'})}):
    self.assertIn('more than one NBA pick per game',nba_trial_audit.audit(good,self.root,delivered=plays)['issues'],
                  'only a replaced play opens its own game')
 def test_no_network_or_admission_before_opening(self):
  with patch.object(nba_capture,'step',side_effect=AssertionError('no call')):
   self.assertEqual(rt.admission(NOW-timedelta(days=11),root=self.root,review=self.review())['state'],'held')
 def test_precheck_does_not_delete_public_or_unknown_provider_state(self):
  import buffer_post
  for status in ({'status':'sent','sentAt':NOW.isoformat(),'externalLink':'https://x.com/me/status/123'},
                 {'status':'unknown'}):
   book={'posts':[{'id':'NBA-1','kind':'buffer:nba-trial','bufferPostId':'123','dueAt':'2026-10-20T14:30:00Z'}]}
   calls=[]
   with patch.object(rt,'public_rows',return_value=[{'id':'NBA-1'}]),patch.object(rt,'review_ready',return_value=True), \
        patch.object(rt,'current_match',return_value=False),patch.object(buffer_post,'graphql',return_value={'post':status}):
    if status['status']=='sent':
     rt.precheck(NOW,book,refresh=False,delete=calls.append)
     self.assertEqual(book['posts'][0]['tweetId'],'123')
    else:
     with self.assertRaises(buffer_post.BufferError):rt.precheck(NOW,book,refresh=False,delete=calls.append)
   self.assertEqual(calls,[])
   self.assertNotIn('cancelledAt',book['posts'][0])

 def test_slow_delete_after_due_is_not_a_retry_receipt(self):
  book={'posts':[{'id':'NBA-1','kind':'buffer:nba-trial','bufferPostId':'123','dueAt':'2026-10-20T14:30:00Z'}]}
  with patch.object(rt,'public_rows',return_value=[{'id':'NBA-1'}]),patch.object(rt,'review_ready',return_value=True), \
       patch.object(rt,'current_match',return_value=False),patch('buffer_post.graphql',return_value={'post':{'status':'scheduled'}}), \
       patch.object(rt,'datetime',wraps=datetime) as clock:
   clock.now.return_value=datetime(2026,10,20,14,31,tzinfo=timezone.utc)
   rt.precheck(NOW,book,refresh=False,delete=lambda *_:None)
  self.assertEqual(book['posts'][0]['nbaCancellation']['state'],'deleted')
  self.assertEqual(book['posts'][0]['cancelledAt'],'2026-10-20T14:31:00Z')

 def test_precheck_price_or_role_hold_cancels_without_erasing_record(self):
  book={'posts':[{'id':'NBA-1','kind':'buffer:nba-trial','bufferPostId':'123','dueAt':'2026-10-20T14:30:00Z'}]}
  calls=[]
  with patch.object(rt,'public_rows',return_value=[{'id':'NBA-1'}]),patch.object(rt,'review_ready',return_value=True),patch.object(rt,'current_match',return_value=False),patch('buffer_post.graphql',return_value={'post':{'status':'scheduled'}}):
   self.assertTrue(rt.precheck(NOW,book,refresh=False,delete=calls.append))
  self.assertEqual(calls,['123']);self.assertIn('cancelledAt',book['posts'][0])
 def test_late_send_uses_reserved_football_slots_and_has_no_discord_payload(self):
  import buffer_post
  play={**offer(),'publishedAt':'2026-10-20T13:00:00Z','eventId':'NBA-1','direction':'under','projection':210.,'reasons':['Last season, A scored 100.0 a game across its last five recorded regular-season games.'],'game':{'teams':{'home':{'abbreviation':'A'},'away':{'abbreviation':'B'}}}}
  # social_plans advances to the post-capture clock; keep this fixed-date
  # queue fixture on its game day on developer machines and hosted runners.
  with patch.object(rt,'public_rows',return_value=[play]),patch.object(rt,'review_ready',return_value=True),patch.object(rt,'current_match',return_value=True),patch.object(nba_capture,'step',return_value={}),patch.object(rt,'datetime',wraps=datetime) as clock:
   clock.now.return_value=NOW
   plans=rt.social_plans(NOW,{'posts':[]},root=self.root,reserved=[('football','play','text',NOW+timedelta(minutes=15),'card')])
   clock.now.return_value=NOW+timedelta(days=1)
   self.assertEqual(rt.social_plans(NOW,{'posts':[]},root=self.root),[])
  self.assertEqual(plans[0][1],'nba-trial');self.assertGreaterEqual(plans[0][3],NOW+timedelta(minutes=25))
  self.assertIn('NBA Trial',plans[0][2]);self.assertNotIn('1u',plans[0][2])
  self.assertNotIn('I have the total at',plans[0][2]);self.assertIn('UNDER 221.5',plans[0][2]);self.assertNotIn('1u',plans[0][2])

if __name__=='__main__':unittest.main()
