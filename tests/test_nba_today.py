import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import nba_capture,nba_today,boxscores
from test_espn_props import game,board,NOW

def unpack(shard):
 return [{key:value for key,value in zip(shard['columns'],row) if value is not None}
         for row in shard['values']]

class NBAEvidenceTests(unittest.TestCase):
 def test_lazy_public_props_preserve_all_rows_without_mutating_editorial_input(self):
  original={'generatedAt':'now','games':[{'id':'1'}], 'teamTrends':[{'team':'1'},{'team':'1'}],
   'playerProps':{'rows':[{'name':'A','line':10.5,'currentRole':{'minutes':[30],'note':'Repeated help text'}}], 'holds':[{'name':'B','reason':'Out'}], 'availabilityAt':'now'}}
  saved=json.dumps(original,sort_keys=True)
  overview,props=nba_today.public_payloads(original)
  self.assertNotIn('rows',overview['playerProps'])
  self.assertEqual(overview['playerPropsFile'],'nba-props.json')
  self.assertEqual(props['rows'],[{'name':'A','line':10.5,'currentRole':{'minutes':[30]}}])
  self.assertEqual(props['holds'],original['playerProps']['holds'])
  self.assertEqual(len(overview['teamTrends']),1)
  self.assertEqual(json.dumps(original,sort_keys=True),saved)
 def test_favorite_props_keep_only_compact_ranked_rows_per_game(self):
  rows=[{'eventId':'11','athleteId':str(n),'favorite':True,'line':10.5,'photo':'large URL'}
        for n in range(4)]
  rows.insert(0,{'eventId':'11','athleteId':'held','favorite':True,'hold':'Pending'})
  rows.append({'eventId':'12','athleteId':'comparison','favorite':False})
  overview,_=nba_today.public_payloads({'playerProps':{'rows':rows}})
  self.assertEqual(overview['favoriteProps'],{'11':[
   {'athleteId':str(n),'line':10.5} for n in range(3)]})
 def test_matchup_shards_reuse_exact_rows_in_original_order(self):
  rows=[{'eventId':'22','line':12.5},{'eventId':'11','line':4.5},
        {'eventId':22,'line':13.5},{'eventId':'../raw','line':2.5}]
  props={'generatedAt':'now','rows':rows,'holds':[{'reason':'Out'}]}
  shards=nba_today.matchup_prop_payloads(props)
  self.assertEqual(list(shards),['11','22'])
  self.assertEqual(shards['11']['generatedAt'],'now')
  self.assertEqual(unpack(shards['11']),[rows[1]])
  self.assertEqual(unpack(shards['22']),[rows[0],rows[2]])
  self.assertEqual(len(props['rows']),4)
 def test_matchup_coverage_survives_the_slate_board_limit(self):
  rows=[{'eventId':'11','kickoff':'2099-11-02T23:00Z','athleteId':str(n),'stat':'pts','line':12.5} for n in range(60)]
  rows.append({'eventId':'22','kickoff':'2099-11-03T23:00Z','athleteId':'61','stat':'ast','line':4.5})
  data={'generatedAt':'now','playerProps':{'rows':rows,'availableRows':61}}
  overview,board=nba_today.public_payloads(data)
  self.assertEqual(overview['playerProps']['availableRows'],61)
  self.assertEqual(board['rows'],rows[:60])
  self.assertEqual(unpack(nba_today.matchup_prop_payloads({'generatedAt':'now','rows':rows})['22']),rows[60:])
  self.assertEqual(len(data['playerProps']['rows']),61)
 def test_matchup_payload_keeps_public_quote_and_chart_fields(self):
  row = {'eventId':'11','athleteId':'22','stat':'ast','line':4.5,'side':'under','under':-114,'over':102,
         'book':'DraftKings','sourceAt':'checked','kickoff':'tip','hold':None,'favorite':True,
         'photo':'large URL','availabilitySource':'report URL',
         'projection':{'value':3.9,'minutes':29,'low':1,'high':7,'window':'Last season','rate':.13},
         'currentRole':{'games':3,'minutes':[29,26,31],'source':'box URL'},
         'last5':{'hits':2,'games':4,'values':[3,4,6,8]},'last10':{'hits':4,'games':9,'push':0}}
  copied = json.dumps(row, sort_keys=True)
  output = unpack(nba_today.matchup_prop_payloads({'generatedAt':'now','rows':[row]})['11'])[0]
  for key in ('eventId','athleteId','stat','line','side','under','over','book','sourceAt','kickoff','favorite'):
   self.assertEqual(output[key],row[key])
  self.assertEqual(output['projection'],{'value':3.9,'minutes':29,'low':1,'high':7,'window':'Last season'})
  self.assertEqual(output['currentRole'],{'games':3,'minutes':[29,26,31]})
  self.assertEqual(output['last5'],{'hits':2,'games':4})
  self.assertEqual(output['last10'],{'hits':4,'games':9})
  self.assertNotIn('photo',output)
  self.assertNotIn('availabilitySource',output)
  self.assertEqual(json.dumps(row,sort_keys=True),copied)
 def test_matchup_pairs_validate_independently_without_new_requests(self):
  q={'book':'DraftKings','retrievedAt':boxscores.stamp(NOW),'current':{
   'home':{'spreadLine':-3.5,'spreadPrice':-110,'moneyline':-150},
   'away':{'spreadLine':3.5,'spreadPrice':-110,'moneyline':130}}}
  pairs=nba_today.matchup_quotes(q,NOW)
  self.assertEqual(pairs['spreadQuote']['homeLine'],-3.5)
  self.assertEqual(pairs['moneylineQuote']['away'],130)
  self.assertEqual(pairs['spreadQuote']['retrievedAt'],q['retrievedAt'])
  q['current']['away']['spreadLine']=4.5
  self.assertNotIn('spreadQuote',nba_today.matchup_quotes(q,NOW))
  self.assertIn('moneylineQuote',nba_today.matchup_quotes(q,NOW))
  del q['current']['away']['moneyline']
  self.assertEqual(nba_today.matchup_quotes(q,NOW),{})
  self.assertEqual(nba_today.matchup_quotes(q,NOW+timedelta(hours=5)),{})
  self.assertEqual(nba_today.matchup_quotes(q,NOW-timedelta(minutes=1)),{})
 def test_opening_day_site_copy_does_not_depend_on_host_private_preview_file(self):
  moment=datetime(2026,10,20,13,tzinfo=timezone.utc)
  with tempfile.TemporaryDirectory() as folder, patch.object(nba_today.nba_trial_runtime,'review_ready',return_value=False):
   data=nba_today.build(moment,root=Path(folder),boxes=[])
  self.assertTrue(data['readiness']['readyForLiveTrial'])
  self.assertEqual(data['trial']['note'],'NBA Trial is open. No play has been released yet.')
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
 def test_public_schedule_includes_verified_upcoming_games_beyond_the_price_capture(self):
  g=game();g.update(id='NBA-1',seasonType='regular-season',teams={'home':{'id':'1'},'away':{'id':'2'}},scores={},timeConfirmed=True)
  (self.root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(NOW),'games':[g]}))
  tomorrow={**g,'id':'NBA-2','providerId':'2','kickoff':boxscores.stamp(NOW+timedelta(days=2))}
  scoreboard={'status':'ok','checkedAt':boxscores.stamp(NOW),'games':[dict(g,kickoff=tomorrow['kickoff']),tomorrow,
               dict(tomorrow,id='NBA-3',timeConfirmed=False)]}
  class Model:
   def predict(self,*args):return {'margin':4,'total':224}
  data=nba_today.build(NOW,root=self.root,boxes=[],model_factory=lambda *args:Model(),delivered=[],scoreboard=scoreboard)
  self.assertEqual([(r['id'],r['kickoff']) for r in data['games']],[(g['id'],g['kickoff']),(tomorrow['id'],tomorrow['kickoff'])])
  self.assertEqual(data['games'][1]['projection']['margin'],4)
  self.assertNotIn('spreadQuote',data['games'][1]);self.assertEqual(data['playerProps']['rows'],[])
  scoreboard['checkedAt']=boxscores.stamp(NOW-timedelta(hours=25))
  self.assertEqual(len(nba_today.build(NOW,root=self.root,boxes=[],delivered=[],scoreboard=scoreboard)['games']),1)
 def test_newer_live_scoreboard_stops_pregame_projection_even_at_an_early_tip(self):
  g = dict(game(), id='NBA-1', status='scheduled', seasonType='regular-season',
           teams={'away': {'id': '1'}, 'home': {'id': '2'}})
  (self.root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(NOW-timedelta(minutes=2)), 'games':[g]}))
  scoreboard = {'status':'ok', 'checkedAt':boxscores.stamp(NOW), 'games':[
      dict(g, status='in_progress', statusDetail='Q1', scores={'away':4,'home':2})]}
  data = nba_today.build(NOW, root=self.root, boxes=[], delivered=[], scoreboard=scoreboard)
  row, = data['games']
  self.assertEqual((row['status'], row['statusDetail'], row['scores']['away']), ('in_progress', 'Q1', 4))
  self.assertNotIn('projection', row)

 def test_saved_team_final_overlays_stale_live_score_without_player_box(self):
  tip=boxscores.stamp(NOW-timedelta(hours=3))
  g={**game(),'id':'NBA-1','kickoff':tip,'seasonType':'regular-season','status':'in_progress',
     'teams':{'away':{'id':'26'},'home':{'id':'10'}},'scores':{'away':16,'home':23}}
  (self.root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(NOW),'games':[g]}))
  final={'eventId':'1','state':'post','kickoff':tip,'retrievedAt':boxscores.stamp(NOW),
         'away':{'id':'26'},'home':{'id':'10'},'awayScore':118,'homeScore':125}
  def published(row):
   return nba_today.build(NOW,root=self.root,boxes=[],delivered=[],team_finals=[row])['games'][0]
  self.assertEqual(published(final),{k:v for k,v in dict(g,status='final',scores={'away':118,'home':125}).items()
                                   if k in ('id','providerId','season','seasonType','kickoff','status','teams','scores')})
  for wrong in ({'away':{'id':'11'}}, {'eventId':'2'}, {'kickoff':boxscores.stamp(NOW)},
                {'retrievedAt':boxscores.stamp(NOW+timedelta(seconds=1))}, {'state':'in'},
                {'homeScore':118}, {'awayScore':True}):
   with self.subTest(wrong=wrong):
    self.assertEqual(published(dict(final,**wrong))['status'],'in_progress')

 def test_today_shows_only_receipt_backed_plays_and_grades(self):
  play={'id':'delivered','season':2027,'seasonType':'regular-season','type':'publish',
        'kickoff':boxscores.stamp(NOW+timedelta(hours=1)),'publishedAt':boxscores.stamp(NOW),
        'game':{'teams':{}},'eventId':'NBA-1','result':'win','actual':9}
  private={**play,'id':'private'}
  with patch.object(nba_today.nba_trial_runtime,'rows',return_value=[play,private]), \
       patch.object(nba_today.nba_trial_runtime,'public_rows',return_value=[play,private]):
   result=nba_today.build(NOW,root=self.root,boxes=[],delivered=[{'id':'delivered','result':None,'actual':None}])
  self.assertEqual(result['trial']['plays'][0]['gameId'],'NBA-1')
  self.assertEqual([row['id'] for row in result['trial']['plays']],['delivered'])
  self.assertIsNone(result['trial']['plays'][0]['result'])
 def test_injury_id_comes_from_espn_link_and_comments_never_enter_store(self):
  payload={'injuries':[{'id':'1','injuries':[{'status':'Out','shortComment':'private prose','athlete':{'displayName':'Real Player','links':[{'href':'https://www.espn.com/nba/player/_/id/123/real-player'}]}}]}]}
  rows=nba_capture.injuries(payload,2027,'2026-10-09T00:00:00Z')
  self.assertEqual(rows[0]['athleteId'],'123');self.assertNotIn('shortComment',str(rows));self.assertNotIn('private prose',str(rows))
 def test_budget_stops_three_errors_and_has_domain_guard(self):
  def bad(url):raise OSError('offline')
  b=nba_capture.Budget(fetch=bad,sleep=lambda _:None)
  for _ in range(3):
   with self.assertRaises(OSError):b(nba_capture.INJURIES)
  with self.assertRaises(TimeoutError):b(nba_capture.INJURIES)
  self.assertEqual(b.requests,3)
  with self.assertRaises(ValueError):nba_capture.Budget(sleep=lambda _:None)('https://bad.example/')
 def test_last_good_slate_survives_failure(self):
  (self.root/'slate.json').write_text('{"games":[],"retrievedAt":"good"}')
  def bad(url):raise OSError('offline')
  result=nba_capture.step(NOW,root=self.root,budget=nba_capture.Budget(fetch=bad,sleep=lambda _:None),clock=lambda:NOW)
  self.assertEqual(json.loads((self.root/'slate.json').read_text())['retrievedAt'],'good')
  self.assertEqual(result['quotes'],0)
 def test_regular_box_only_historical_label_and_no_prep_from_old_season(self):
  boxes=[]
  for i in range(5):
   boxes.append({'eventId':str(i),'season':2026,'seasonType':2,'kickoff':f'2026-04-{10+i:02d}T00:00:00Z','players':[{'id':'1','name':'Real','team':'1','dnp':False,'stats':{'pts':20,'min':30}}]})
  boxes.append({'eventId':'post','season':2026,'seasonType':3,'kickoff':'2026-06-01T00:00:00Z','players':[{'id':'1','name':'Real','team':'1','dnp':False,'stats':{'pts':99,'min':30}}]})
  data=nba_today.build(NOW,root=self.root,boxes=boxes)
  self.assertEqual(data['trends'][0]['average'],20);self.assertEqual(data['trends'][0]['window'],'Last season · regular season');self.assertEqual(data['prep'],[])
 def test_missing_stat_and_dnp_never_inflate_history(self):
  boxes=[{'eventId':str(i),'season':2027,'seasonType':2,'kickoff':f'2026-10-{10+i:02d}T00:00:00Z','players':[{'id':'1','name':'Real','team':'1','dnp':i==0,'stats':{'pts':20} if i<2 else {}}]} for i in range(4)]
  self.assertEqual(nba_today.build(NOW,root=self.root,boxes=boxes)['trends'],[])
 def test_fresh_two_sided_quote_and_research_projection(self):
  g=game();g['id']='NBA-1';g['teams']={'home':{'id':'1'},'away':{'id':'2'}};g['seasonType']='regular-season';g['scores']={'home':None,'away':None}
  (self.root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(NOW),'games':[g]}))
  nba_capture.append_changed([{'eventId':'1','book':'DraftKings','season':2027,'retrievedAt':boxscores.stamp(NOW),'current':{'total':{'line':220.5,'over':-110,'under':-110}}}],self.root/'quotes',lambda r:r['eventId'])
  class Model:
   def predict(self,*args):return {'margin':4,'total':224,'sparse':True}
  data=nba_today.build(NOW,root=self.root,boxes=[],model_factory=lambda *args:Model())
  self.assertEqual(data['games'][0]['projection']['home'],114);self.assertEqual(data['games'][0]['totalQuote']['under'],-110)
  self.assertEqual(data['games'][0]['projection']['margin'],4)
  later=nba_today.build(NOW+timedelta(hours=5),root=self.root,boxes=[],model_factory=lambda *args:Model())
  self.assertNotIn('totalQuote',later['games'][0])
 def test_changed_store_and_ledger_refuse_tampering(self):
  rows=[{'eventId':'1','season':2027,'value':1,'retrievedAt':'a'}]
  root=self.root/'store';self.assertEqual(nba_capture.append_changed(rows,root,lambda r:r['eventId']),1)
  self.assertEqual(nba_capture.append_changed([{**rows[0],'retrievedAt':'b'}],root,lambda r:r['eventId']),0)
  p=root/'nba-2027.jsonl';p.write_text(p.read_text().replace('"value":1','"value":2'))
  with self.assertRaises(ValueError):nba_capture.append_changed(rows,root,lambda r:r['eventId'])
 def test_win_bar_uses_only_valid_model_probability_not_score_ratio(self):
  g=game();g.update(id='NBA-1',seasonType='regular-season',teams={'home':{'id':'1'},'away':{'id':'2'}},scores={'home':None,'away':None})
  (self.root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(NOW),'games':[g]}))
  for chance in (.73,0,1,None,True,-.1,1.1,float('nan')):
   class Model:
    def predict(self,*args):return {'margin':4,'total':224,'sparse':True,'homeWinProb':chance}
   projection=nba_today.build(NOW,root=self.root,boxes=[],model_factory=lambda *args:Model())['games'][0]['projection']
   if type(chance) in (int,float) and 0<=chance<=1:self.assertEqual(projection['winProb'],chance)
   else:self.assertNotIn('winProb',projection)
 def test_unchanged_rechecked_quote_stays_fresh_without_rewriting_history(self):
  g=game();g.update(id='NBA-1',seasonType='regular-season',teams={'home':{'id':'1'},'away':{'id':'2'}},scores={'home':None,'away':None})
  later=NOW+timedelta(hours=5)
  g['kickoff']=boxscores.stamp(later+timedelta(hours=2))
  (self.root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(later),'games':[g]}))
  quote={'eventId':'1','book':'DraftKings','season':2027,'retrievedAt':boxscores.stamp(NOW),'current':{'total':{'line':220.5,'over':-110,'under':-110}}}
  root=self.root/'quotes';key=lambda r:r['eventId']
  self.assertEqual(nba_capture.append_changed([quote],root,key,keep_observations=True),1)
  first=(root/'nba-2027.jsonl').read_bytes()
  rechecked={**quote,'retrievedAt':boxscores.stamp(later)}
  self.assertEqual(nba_capture.append_changed([rechecked],root,key,keep_observations=True),1)
  self.assertTrue((root/'nba-2027.jsonl').read_bytes().startswith(first))
  self.assertEqual(nba_capture.append_changed([rechecked],root,key,keep_observations=True),0)
  self.assertEqual(nba_capture.append_changed([{**quote,'current':{'total':{'line':200.5}}}],root,key,keep_observations=True),0)
  class Model:
   def predict(self,*args):return {'margin':4,'total':224}
  data=nba_today.build(later,root=self.root,boxes=[],model_factory=lambda *args:Model())
  self.assertEqual(data['games'][0]['totalQuote']['retrievedAt'],boxscores.stamp(later))
  self.assertEqual(boxscores.verify(root),[])
 def test_hosted_writer_is_schedule_only_and_existing_sports_unchanged(self):
  workflow=(Path(__file__).resolve().parents[1]/'.github/workflows/publish.yml').read_text()
  part=workflow.split('Collect NBA final player boxes')[1].split('- name:')[0]
  self.assertIn("if: github.event_name == 'schedule'",part)
  import market_lab
  self.assertEqual(market_lab.LEAGUES,('MLB','NHL'))

 def test_nba_capture_is_free_draftkings_market_only_without_prop_requests(self):
  source=Path(nba_capture.__file__).read_text()
  self.assertIn("for book in ('DraftKings',):",source)
  self.assertIn("'reason': 'NBA free feed has no player props'",source)
  self.assertNotIn("for book in ('DraftKings','FanDuel')",source)

class NBAPrepRoleTests(unittest.TestCase):
 def test_current_team_and_extreme_main_price_holds(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);moment=datetime(2026,11,20,14,tzinfo=timezone.utc)
   g=game();g.update(id='NBA-1',seasonType='regular-season',kickoff='2026-11-20T23:00:00Z',teams={'home':{'id':'2'},'away':{'id':'3'}},scores={'home':None,'away':None})
   (root/'slate.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(moment),'games':[g]}))
   (root/'injuries-current.json').write_text(json.dumps({'retrievedAt':boxscores.stamp(moment),'rows':[],
    'official':{'reportedAt':'2026-11-20T13:45:00Z','retrievedAt':boxscores.stamp(moment),'season':2027,
     'source':'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-11-20_08_45AM.pdf'},
    'gameAvailability':{'1':{'kickoff':g['kickoff'],'rows':[],'teamHolds':{}}}}))
   row={'eventId':'1','athleteId':'1','stat':'pts','kind':'main','line':14.5,'over':-110,'under':-115,'book':'DraftKings','season':2027,'sideVerified':True,'retrievedAt':boxscores.stamp(moment),'kickoff':g['kickoff']}
   nba_capture.append_changed([row],root/'props',lambda r:r['athleteId'])
   boxes=[{'eventId':str(i),'season':2027,'seasonType':2,'kickoff':f'2026-11-{10+i:02d}T00:00:00Z','players':[{'id':'1','name':'Fixture Player','team':'2','dnp':False,'stats':{'pts':20,'min':30}}]} for i in range(5)]
   class Model:
    def predict(self,*a):return {'margin':0,'total':220}
   build=lambda:nba_today.build(moment,root=root,boxes=boxes,model_factory=lambda *a:Model())
   self.assertEqual(len(build()['prep']),1)
   boxes[0]['players'][0]['team']='1';boxes[1]['players'][0]['team']='1'
   self.assertEqual(build()['prep'],[])
   for b in boxes:b['players'][0]['team']='2'
   nba_capture.append_changed([{**row,'over':-800,'under':800}],root/'props',lambda r:r['athleteId'])
   self.assertEqual(build()['prep'],[])

if __name__=='__main__':unittest.main()


class GameBoardFieldTests(unittest.TestCase):
    """The Games board's NBA extras: the first line we recorded and rotation players who are out."""

    def quote(self, at, spread, total):
        return {'book': 'DraftKings', 'retrievedAt': at, 'current': {'home': {'spreadLine': spread}, 'away': {'spreadLine': -spread},
                                                                      'total': {'line': total}}}

    def test_first_seen_keeps_only_the_numbers_that_moved(self):
        first, latest = self.quote('2026-12-01T02:00:00Z', -2.5, 237.5), self.quote('2026-12-01T16:00:00Z', -3.5, 237.5)
        self.assertEqual(nba_today.first_seen(first, latest),
                         {'book': 'DraftKings', 'retrievedAt': '2026-12-01T02:00:00Z', 'homeLine': -2.5})
        self.assertIsNone(nba_today.first_seen(latest, latest), 'one capture is no move')
        self.assertIsNone(nba_today.first_seen(self.quote('2026-12-01T02:00:00Z', -3.5, 237.5), latest), 'nothing moved')
        self.assertIsNone(nba_today.first_seen(None, latest))

    def test_missing_rotation_lists_out_and_doubtful_regulars_by_minutes(self):
        game_ = {'teams': {'home': {'id': '5'}, 'away': {'id': '11'}}}
        rows = [{'athleteId': 'a', 'name': 'Starter', 'status': 'Out', 'team': '5'},
                {'athleteId': 'b', 'name': 'Bench', 'status': 'Out', 'team': '5'},
                {'athleteId': 'c', 'name': 'Wing', 'status': 'Doubtful', 'team': '11'},
                {'athleteId': 'd', 'name': 'Maybe', 'status': 'Questionable', 'team': '11'},
                {'athleteId': 'e', 'name': 'Elsewhere', 'status': 'Out', 'team': '9'}]
        history = lambda team, minutes: [{'team': team, 'stats': {'min': m}} for m in minutes]
        logs = {(2027, 'a'): history('5', [32, 30, 34]), (2027, 'b'): history('5', [8, 6, 9]),
                (2027, 'c'): history('11', [20, 22, 24]), (2027, 'd'): history('11', [30, 30, 30]),
                (2027, 'e'): history('9', [36, 36, 36])}
        with patch.object(nba_capture, 'availability_for_game', return_value=(rows, {})):
            out = nba_today.missing_rotation(game_, {}, logs, 2027, NOW)
        self.assertEqual(out, {'5': [{'name': 'Starter', 'status': 'Out', 'minutes': 32}],
                               '11': [{'name': 'Wing', 'status': 'Doubtful', 'minutes': 22}]},
                         'fringe minutes, questionable tags and other teams stay off the board')

    def test_missing_rotation_lists_a_regular_hurt_before_his_third_game(self):
        game_ = {'teams': {'home': {'id': '11'}, 'away': {'id': '19'}}}
        rows = [{'athleteId': 'p', 'name': 'Star', 'status': 'Out', 'team': '19'},
                {'athleteId': 'q', 'name': 'Deep bench', 'status': 'Out', 'team': '19'},
                {'athleteId': 'r', 'name': 'Rookie', 'status': 'Out', 'team': '19'}]
        history = lambda minutes, n: [{'team': '19', 'stats': {'min': minutes}} for _ in range(n)]
        logs = {(2027, 'p'): history(33, 2), (2026, 'p'): history(35, 60), (2026, 'q'): history(12, 60),
                (2027, 'r'): history(30, 1)}
        with patch.object(nba_capture, 'availability_for_game', return_value=(rows, {})):
            out = nba_today.missing_rotation(game_, {}, logs, 2027, NOW)
        self.assertEqual(out, {'19': [{'name': 'Star', 'status': 'Out', 'minutes': 35, 'lastSeason': True}]})
