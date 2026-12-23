"""Guarded NBA Trial totals runtime. Free stored ESPN evidence; never football's record.

No feed or social action before opening day or a delivered first-card preview.
Unresolved team injuries hold totals; player props wait for a verified player model.
"""
import daily_potd
import json
import math
import os
from datetime import datetime,timedelta,timezone
from pathlib import Path

import boxscores
import nba_capture
import post_windows
import nba_trial
import paper
import hoops_store
import nba_readiness
import nba_roster_runtime
import nba_pick_policy

ROOT=Path(__file__).resolve().parents[1]
CONF=Path(os.environ.get('KEENROUDY_CONF') or Path.home()/'.config/keenroudy')
REVIEW=CONF/'nba-trial-review.json'
DISCORD_FIRST_FROM=datetime(2026,10,30,14,2,tzinfo=timezone.utc)


def rows(root=nba_trial.STORE):
 # Owner-withdrawn originals stay in the append-only files but leave the record (nba_pick_policy.OWNER_WITHDRAWN).
 withdrawn=nba_trial.nba_pick_policy.OWNER_WITHDRAWN
 return [r for p in root.glob('*.jsonl') for r in boxscores.read_store(p) if r.get('id') not in withdrawn]


def review_ready(now,review=None,readiness=None):
 if review is None and datetime.now(timezone.utc).astimezone(nba_trial.EASTERN).date()<nba_trial.OPENING:return False
 if os.environ.get('KEENROUDY_NBA_TRIAL','1')=='0' or os.environ.get('KEENROUDY_SPORTS_CAPTURE','1')=='0':return False
 if now.astimezone(nba_trial.EASTERN).date()<nba_trial.OPENING:return False
 if nba_pick_policy.active(now):
  return (nba_readiness.live_ready(now) if readiness is None else readiness) is True
 if review is None:
  try:review=json.loads(REVIEW.read_text())
  except (OSError,ValueError):return False
 try:
  import hashlib
  expected=hashlib.sha256((ROOT/'design/final/nba-trial-preview.png').read_bytes()).hexdigest()
  evidence_ready = nba_readiness.live_ready(now) if readiness is None else readiness
  return (evidence_ready is True and review.get('delivered') is True and not review.get('vetoed')
          and review.get('pngSHA256')==expected
          and now-boxscores.instant(review['sentAt'])>=timedelta(hours=2))
 except (KeyError,ValueError,TypeError,OSError):return False


def total_chance(mean,sd,line,side):
 if not all(isinstance(n,(float,int)) and not isinstance(n,bool) and math.isfinite(n) for n in (mean,sd,line)) or sd<=0:raise ValueError('No probability evidence')
 # Full-game scores are integers: at an integer line exclude the push from wins.
 cutoff=line-.5 if line%1==0 and side=='under' else line+.5 if line%1==0 else line
 cdf=.5*(1+math.erf((cutoff-mean)/(sd*math.sqrt(2))))
 return cdf if side=='under' else 1-cdf


def normal_chance(mean,sd,threshold,side='over'):
 if not all(isinstance(n,(float,int)) and not isinstance(n,bool) and math.isfinite(n) for n in (mean,sd,threshold)) or sd<=0:
  raise ValueError('No probability evidence')
 cdf=.5*(1+math.erf((threshold-mean)/(sd*math.sqrt(2))))
 return 1-cdf if side=='over' else cdf


def price_pair(block,key):
 """The selected and opposite side of one exact, two-sided ESPN market."""
 first,second=block.get('home',{}).get(key),block.get('away',{}).get(key)
 if first is None or second is None:return None
 try:
  first,second=__import__('espn_props').price(first),__import__('espn_props').price(second)
  total=__import__('espn_props').implied(first)+__import__('espn_props').implied(second)
  return (first,second) if .99<=total<=1.15 else None
 except (TypeError,ValueError):return None


def support(game,line,side,history,now,minimum=5):
 reasons=[];averages=[]
 for team in (game['teams']['away'],game['teams']['home']):
  mine=[r for r in history if r['type']==2 and boxscores.instant(r['kickoff'])<now and str(team['id']) in (r['home']['id'],r['away']['id'])]
  current=[r for r in mine if r['season']==game['season']]
  window=sorted(current if len(current)>=minimum else [r for r in mine if r['season']==game['season']-1],key=lambda r:r['kickoff'])[-minimum:]
  if len(window)<minimum:return []
  values=[r['homeScore'] if r['home']['id']==team['id'] else r['awayScore'] for r in window]
  average=sum(values)/len(values);averages.append(average)
  period='This season' if window[0]['season']==game['season'] else 'Last season'
  reasons.append(f"{period}, {team['abbreviation']} scored {average:.1f} a game across its last {len(window)} recorded regular-season games.")
 if (sum(averages)<line if side=='under' else sum(averages)>line):return reasons
 return []  # opposing history is never dressed up as support


def side_support(game,which,line,chance,history,now,market,minimum=5):
 team=game['teams'][which];mine=[]
 for row in history:
  if row['type']!=2 or boxscores.instant(row['kickoff'])>=now:continue
  if str(team['id']) not in (row['home']['id'],row['away']['id']):continue
  scored=row['homeScore'] if row['home']['id']==team['id'] else row['awayScore']
  allowed=row['awayScore'] if row['home']['id']==team['id'] else row['homeScore']
  mine.append((row['season'],scored-allowed))
 current=[v for year,v in mine if year==game['season']]
 window=current[-minimum:] if len(current)>=minimum else [v for year,v in mine][-5:]
 if len(window)<minimum:return []
 if market=='moneyline':
  hits=sum(value>0 for value in window)
  if hits<math.ceil(.6*len(window)):return []
  history_reason=f"{team['abbreviation']} won {hits} of its last {len(window)} recorded regular-season games."
 else:
  # `line` is this team's signed spread; margin + line above zero covers.
  hits=sum(value+line>0 for value in window)
  if hits<math.ceil(.6*len(window)):return []
  history_reason=f"{team['abbreviation']} covered this number in {hits} of its last {len(window)} recorded regular-season games."
 return [f"My score model gives {team['abbreviation']} a {100*chance:.1f}% chance here.",history_reason]


def candidates(now,root=nba_capture.STORE,model_factory=paper.model_for,history=None,lead_minutes=60,diagnostics=None):
 summary=diagnostics if diagnostics is not None else {}
 summary.update(games=0,eligibleGames=0,offers=0,holds={})
 def held(reason):summary['holds'][reason]=summary['holds'].get(reason,0)+1
 try:
  slate=json.loads((root/'slate.json').read_text());inj=json.loads((root/'injuries-current.json').read_text())
 except (OSError,ValueError):
  held('missing slate or injury snapshot');return []
 summary['games']=len(slate.get('games',[]))
 summary['injuriesCheckedAt']=inj.get('retrievedAt')
 if not 0<=(now-boxscores.instant(inj['retrievedAt'])).total_seconds()<=60*60:
  held('injury snapshot outside sixty-minute window');return []
 quotes={}
 for p in (root/'quotes').glob('*.jsonl'):
  for q in boxscores.read_store(p):quotes[(q['eventId'],q['book'])]=q
 history=hoops_store.load('NBA') if history is None else history
 models={};out=[]
 for g in slate.get('games',[]):
  if (g['status']!='scheduled' or g['seasonType']!='regular-season' or not g.get('timeConfirmed',True)
      or boxscores.instant(g['kickoff']).astimezone(nba_trial.EASTERN).date()!=now.astimezone(nba_trial.EASTERN).date()
      or boxscores.instant(g['kickoff'])<=now+timedelta(minutes=lead_minutes)):
   held('not an eligible upcoming game today');continue
  if inj.get('season')!=g['season']:
   held('injury snapshot season mismatch');continue
  game_rows,team_holds=nba_capture.availability_for_game(inj,g,now,max_hours=1)
  if team_holds:
   for reason in set(team_holds.values()):held(reason)
   continue
  holds={r['team'] for r in game_rows if nba_capture.blocks_availability(r.get('status'))}
  affected=any(t['id'] in holds for t in g['teams'].values())
  unresolved=any(nba_capture.blocks_availability(r.get('status')) and r.get('status')!='Out' for r in game_rows)
  if affected and (unresolved or now.date()<datetime(2026,10,27).date()):
   held('unresolved team injury status');continue
  summary['eligibleGames']+=1
  if g['season'] not in models:models[g['season']]=model_factory('NBA',g['season'],now.timestamp())
  baseline=models[g['season']].predict(g['teams']['home']['id'],g['teams']['away']['id'])
  result=nba_roster_runtime.current(g,baseline,now,root) if now.date()>=datetime(2026,10,27).date() else {}
  prediction,families=nba_roster_runtime.apply_validated(baseline,result)
  if affected and not families:
   for reason in result.get('holds') or ['No validated roster adjustment for known absences']:held(reason)
   continue
  allowed=set(families) if affected else {'total','margin'}
  for book in ('DraftKings',):
   q=quotes.get((g['providerId'],book))
   if not q:
    held('no stored DraftKings quote');continue
   if families:
    try:
     report_clock=boxscores.instant(result['reportedAt'])
     if not report_clock<=boxscores.instant(q['retrievedAt'])<=now:raise ValueError('price predates news')
    except (KeyError,TypeError,ValueError):
     held('Roster forecast requires a price captured after the injury report');continue
   try:
    if 'total' not in allowed:raise ValueError('Roster total adjustment not validated')
    total=q['current']['total'];line=total['line'];side='under' if prediction['total']<line else 'over'
    chance=total_chance(prediction['total'],prediction['sdTotal'],line,side)
    if any(abs(total[k])>400 for k in ('over','under')):raise ValueError('extreme total price')
    reasons=support(g,line,side,history,now,minimum=3 if 'total' in families else 5)
    if len(reasons)==2:out.append({'id':f"NBA-trial-{now.astimezone(nba_trial.EASTERN):%Y-%m-%d}-{g['providerId']}-total",
                'eventId':g['id'],'league':'NBA','season':g['season'],'seasonType':2,'kickoff':g['kickoff'],
                'marketType':'total','direction':side,'line':line,'odds':total[side],
                'oppositeOdds':total['over' if side=='under' else 'under'],'book':book,
                'retrievedAt':q['retrievedAt'],'source':q['source'],'rawChance':chance,
                'riskUnits':1,'roleChecked':True,'sideVerified':True,'exactLineVerified':True,
                'game':g,'reasons':reasons,'projection':round(prediction['total'],1),'model':(result.get('prediction') or {}).get('model',nba_roster_runtime.model.VERSION) if 'total' in families else 'hoops-v1'})
   except (KeyError,TypeError,ValueError):pass
   try:
    if 'margin' not in allowed:raise ValueError('Roster margin adjustment not validated')
    pair=price_pair(q['current'],'moneyline')
    chance=prediction.get('homeWinProb')
    if pair and isinstance(chance,(int,float)):
     which='home' if chance>=.5 else 'away';raw=chance if which=='home' else 1-chance
     odds,other=(pair[0],pair[1]) if which=='home' else (pair[1],pair[0])
     reasons=side_support(g,which,0,raw,history,now,'moneyline',minimum=3 if 'margin' in families else 5)
     if len(reasons)==2:
      out.append({'id':f"NBA-trial-{now.astimezone(nba_trial.EASTERN):%Y-%m-%d}-{g['providerId']}-moneyline",
                  'eventId':g['id'],'league':'NBA','season':g['season'],'seasonType':2,'kickoff':g['kickoff'],
                  'modelSnapshot':{'homeWinProb':prediction.get('homeWinProb'),'margin':prediction.get('margin')},
                  'marketType':'moneyline','direction':which,'line':0,'odds':odds,'oppositeOdds':other,'book':book,
                  'retrievedAt':q['retrievedAt'],'source':q['source'],'rawChance':raw,'riskUnits':1,
                  'roleChecked':True,'sideVerified':True,'exactLineVerified':True,'game':g,'reasons':reasons,
                  'projection':round(prediction['margin'],1),'model':(result.get('prediction') or {}).get('model',nba_roster_runtime.model.VERSION) if 'margin' in families else 'hoops-v1'})
   except (KeyError,TypeError,ValueError):pass
   try:
    if 'margin' not in allowed:raise ValueError('Roster margin adjustment not validated')
    pair=price_pair(q['current'],'spreadPrice')
    home=q['current']['home'];away=q['current']['away']
    if pair and home.get('spreadLine') is not None and away.get('spreadLine') is not None:
     if abs(float(home['spreadLine'])+float(away['spreadLine']))>1e-9:
      held('spread pair has different thresholds');continue
     home_line=float(home['spreadLine']);home_chance=normal_chance(prediction['margin'],prediction['sdMargin'],-home_line)
     which='home' if home_chance>=.5 else 'away';raw=home_chance if which=='home' else 1-home_chance
     line=home_line if which=='home' else float(away['spreadLine'])
     odds,other=(pair[0],pair[1]) if which=='home' else (pair[1],pair[0])
     reasons=side_support(g,which,line,raw,history,now,'spread',minimum=3 if 'margin' in families else 5)
     if len(reasons)==2:
      out.append({'id':f"NBA-trial-{now.astimezone(nba_trial.EASTERN):%Y-%m-%d}-{g['providerId']}-spread",
                  'eventId':g['id'],'league':'NBA','season':g['season'],'seasonType':2,'kickoff':g['kickoff'],
                  'marketType':'spread','direction':which,'line':line,'odds':odds,'oppositeOdds':other,'book':book,
                  'retrievedAt':q['retrievedAt'],'source':q['source'],'rawChance':raw,'riskUnits':1,
                  'roleChecked':True,'sideVerified':True,'exactLineVerified':True,'game':g,'reasons':reasons,
                  'projection':round(prediction['margin'],1),'model':(result.get('prediction') or {}).get('model',nba_roster_runtime.model.VERSION) if 'margin' in families else 'hoops-v1'})
   except (KeyError,TypeError,ValueError):pass
 import nba_prop_release
 summary['props']={}
 try:out.extend(nba_prop_release.candidates(now,root,lead_minutes,diagnostics=summary['props']))
 except (OSError,ValueError,TypeError,KeyError):held('NBA prop evidence unavailable')
 summary['offers']=len(out)
 return sorted(out,key=lambda r:(-(r.get('chance',r['rawChance'])-__import__('espn_props').implied(r['odds'])),r['kickoff'],r['id']))


def admission(now,root=nba_trial.STORE,log_book=None,review=None,capture=True,markets=None):
 if not review_ready(now,review):return {'state':'held','reason':'opening/review/kill-switch gate'}
 if not os.environ.get('BUFFER_TOKEN'):return {'state':'held','reason':'delivery not configured'}
 import buffer_post,x_post
 book=log_book if log_book is not None else x_post.load_log()
 day=now.astimezone(nba_trial.EASTERN).date()
 queue_limit=buffer_post.BUFFER_NORMAL_LIMIT if nba_pick_policy.active(now) else buffer_post.BUFFER_OPTIONAL_AT
 if buffer_post.pending_scheduled(book,now)>=queue_limit:return {'state':'held','reason':'publication queue reserve' if nba_pick_policy.active(now) else 'football queue reserve'}
 if buffer_post.day_count(book,day)>=buffer_post.MAX_PER_DAY:return {'state':'held','reason':'daily post cap'}
 for e in book.get('posts',[]):
  if not nba_pick_policy.active(now) and e.get('kind') in ('buffer:nba-trial','buffer:sports-slate','buffer:sports-research') and boxscores.instant(e.get('dueAt') or e['postedAt']).astimezone(nba_trial.EASTERN).date()==day:return {'state':'held','reason':'one other-sport post per day'}
 stored=rows(root)
 today=[r for r in stored if r.get('type')=='publish' and boxscores.instant(r['kickoff']).astimezone(nba_trial.EASTERN).date()==day]
 if len(today)>=nba_pick_policy.daily_cap(now):return {'state':'held','reason':'NBA daily pick cap' if nba_pick_policy.active(now) else 'one NBA Trial per day'}
 if capture:
  nba_capture.step(now,budget=nba_capture.Budget(requests=10,seconds=60))
 now=max(now,datetime.now(timezone.utc))
 if review is None:review={} if nba_pick_policy.active(now) else json.loads(REVIEW.read_text())
 coverage={};refusals={}
 for offer in candidates(now,diagnostics=coverage):
  if markets is not None and offer.get('marketType') not in markets:continue
  nba_trial.staking.apply(offer,now)
  problems=nba_trial.evaluate(offer,stored,now,preview_sent=review.get('sentAt'))
  if problems:
   for reason in problems:refusals[reason]=refusals.get(reason,0)+1
   continue
  try:nba_trial.record_publish(offer,now,root,preview_sent=review.get('sentAt'))
  except ValueError as error:
   if str(error).startswith('shared exposure:'):return {'state':'held','reason':str(error)}
   raise
  return {'state':'admitted','id':offer['id'],'coverage':coverage,'refusals':refusals}
 return {'state':'no-play','reason':'no fresh, supported, role-clear NBA market passes every gate',
         'coverage':coverage,'refusals':refusals}


def public_rows(root=nba_trial.STORE):
 saved=rows(root);published={r['id']:r for r in saved if r.get('type')=='publish'}
 settled={r['id']:r for r in saved if r.get('type')=='settle'}
 return [{**r,**({k:settled[key].get(k) for k in ('result','actual','settledAt','settlementReason')} if key in settled else {})} for key,r in published.items()]


def queue_discord_results(log_book, now, plays=None):
 """Use actual NBA ledger grades for the original play's Discord update."""
 import result_display
 saved={p['id']:p for p in (public_rows() if plays is None else plays)};count=0;seen=set()
 for entry in log_book.get('posts',[]):
  mirror=entry.get('discord') or {};play=saved.get(entry.get('id'))
  if (entry.get('kind')!='buffer:nba-trial' or entry.get('nbaPick') is not True
      or mirror.get('state')!='sent' or not play):continue
  # X recovery carries the same original Discord receipt on a second history
  # row. Grade and correct that one public Discord play only once.
  if entry['id'] in seen:continue
  seen.add(entry['id'])
  try:
   result=play['result'];settled=boxscores.instant(play['settledAt'])
   if result not in ('win','loss','push','void') or not now-timedelta(days=3)<settled<=now:continue
   teams=play['game']['teams'];name=lambda s:teams[s].get('name') or teams[s]['abbreviation']
   market=play['marketType'];which=play['direction']
   import nba_prop_release
   selection=(nba_prop_release.selection(play) if market=='player' else f"{which.upper()} {play['line']:g}" if market=='total' else
              f"{name(which)} MONEYLINE" if market=='moneyline' else f"{name(which)} {play['line']:+g}")
   stake=play['riskUnits'];odds=play['odds']
   net=stake*(100/-odds if odds<0 else odds/100) if result=='win' else -stake if result=='loss' else 0
   mark={'win':'✅','loss':'❌','push':'➖','void':'➖'}[result]
   word={'win':'HIT','loss':'MISS','push':'PUSH','void':'VOID'}[result]
   detail=nba_prop_release.STATS[play['stat']] if market=='player' else 'Final total' if market=='total' else 'Selected team final margin'
   actual='Did not play' if play.get('actual') is None and result=='void' else f"{play['actual']:g}"
   text=f"{mark} NBA FINAL · {word}\n{name('away')} at {name('home')}\n{selection} ({odds:+d}, {play['book']})\n{detail}: {actual}\n{net:+.2f}u · {stake:g}u risk"
  except (KeyError,TypeError,ValueError,ZeroDivisionError):continue
  import nba_prop_probability
  signature=nba_prop_probability.digest({k:play.get(k) for k in ('result','actual','settlementReason')})
  prior=mirror.get('result')
  if not prior and result_display.individual_final_suppressed(play):continue
  if prior:
   if prior.get('gradeHash')==signature or prior.get('state')!='sent' or not prior.get('gradeHash'):continue
   mirror.setdefault('previousResults',[]).append(dict(prior))
   text='CORRECTION\n'+text
  mirror['result']={'state':'pending','text':text,'settledAt':play['settledAt'],'gradeHash':signature}
  entry['discord']=mirror;count+=1
 return count


def grade(now,root=nba_trial.STORE,boxroot=None,football=None):
 boxroot=boxroot or ROOT/'data'/'sport-box'
 # Owner, Dec 11: the official stats as they stand 48 hours after the game decide; a later read never does.
 boxes=boxscores.stat_rule_rows([r for p in sorted(boxroot.glob('*.jsonl')) for r in boxscores.read_store(p)])
 finals={r['eventId']:r for r in boxes}
 import nba_roles
 prop_finals={str(r['eventId']).removeprefix('NBA-'):r for r in nba_roles.available_boxes(boxes,now)}
 added=0
 # Owner rulebook, Nov 29: the daily NBA fun ticket grades itself leg by leg.
 try:
  import nba_fun_record,x_post
  added+=nba_fun_record.settle_stored(Path(root).parent.parent,x_post.load_log().get('posts',[]),prop_finals,now,
                                         football=football)
  added+=nba_fun_record.owner_corrections(Path(root).parent.parent,x_post.load_log().get('posts',[]),now)
 except (OSError,KeyError,TypeError,ValueError) as error:
  print(f'NBA fun ticket grading deferred: {type(error).__name__}: {error}')
 for play in public_rows(root):
  final=(prop_finals.get(str(play['eventId']).removeprefix('NBA-')) if play.get('marketType')=='player' else finals.get(play['eventId']))
  if not final or final['seasonType']!=2 or boxscores.instant(final['kickoff'])!=boxscores.instant(play['kickoff']):continue
  if play.get('marketType')=='player':
   import nba_prop_release
   latest=next((r for r in reversed(rows(root)) if r.get('type')=='settle' and r['id']==play['id']),None)
   if latest and boxscores.instant(latest['settledAt'])>now:continue
   row=nba_prop_release.grade(play,final,now)
   if row is None:continue
   latest=next((r for r in reversed(rows(root)) if r.get('type')=='settle' and r['id']==play['id']),None)
   if latest and all(latest.get(k)==row.get(k) for k in ('actual','result','source','bookSettlement','injuryReview')):continue
   added+=nba_capture.append_changed([row],root,lambda r:(r['type'],r['id']))
   continue
  teams=final['teams'];scores=[t.get('score') for t in teams.values()]
  if len(scores)!=2 or any(not isinstance(s,(int,float)) for s in scores):continue
  market=play.get('marketType','total')
  if market=='total':
   actual=sum(scores);won=actual<play['line'] if play['direction']=='under' else actual>play['line'];push=actual==play['line']
  else:
   chosen=str(play['game']['teams'][play['direction']]['id']);mine=teams.get(chosen)
   other=next((team for key,team in teams.items() if str(key)!=chosen),None)
   if not mine or not other:continue
   actual=mine['score']-other['score'];settled=actual+(play['line'] if market=='spread' else 0)
   won=settled>0;push=settled==0
  result='push' if push else 'win' if won else 'loss'
  row={'type':'settle','id':play['id'],'season':play['season'],'seasonType':2,'league':'NBA',
       'actual':actual,'result':result,'source':final['source'],'settledAt':boxscores.stamp(now),'retrievedAt':boxscores.stamp(now)}
  # Ignore a new check time alone, but append real official-score corrections.
  latest=next((r for r in reversed(rows(root)) if r.get('type')=='settle' and r['id']==play['id']),None)
  if latest and all(latest.get(k)==row[k] for k in ('actual','result','source')):continue
  added+=nba_capture.append_changed([row],root,lambda r:(r['type'],r['id']))
 return added


def pending_final_games(now, root=nba_trial.STORE):
 """Unsettled published straights and ticket fixtures, with their own tip times."""
 import nba_fun_record
 root=Path(root)
 games={str(play['eventId']):play['kickoff'] for play in public_rows(root) if not play.get('result')}
 for ticket in nba_fun_record.rows(root.parent.parent,now).values():
  if not ticket.get('result'):
   for leg in ticket['legs']:
    if not str(leg['gameId']).startswith('NBA-'):continue      # a football leg grades from the football desk's finals
    games.setdefault(leg['gameId'],leg['kickoff'])
 return [{'eventId':event,'kickoff':kickoff} for event,kickoff in games.items()]


def refresh_published_finals(now, root=nba_trial.STORE, boxroot=None, fetch=None):
 """Fetch only ended, still-unboxed games containing a published NBA play."""
 boxroot=Path(boxroot or ROOT/'data'/'sport-box')
 known={str(r['eventId']) for p in boxroot.glob('*.jsonl') for r in boxscores.read_store(p)}
 due=[]
 for play in pending_final_games(now,root):
  event=play['eventId'];kickoff=boxscores.instant(play['kickoff'])
  if event not in known and kickoff+timedelta(hours=3)<=now:due.append(event)
 if not due:return {'captured':0,'errors':0,'requests':0,'events':[]}
 import sport_box
 return sport_box.refresh_events(due,root=boxroot,fetch=fetch,now=now,league='NBA',limit=5)


def social_plans(now,log_book,root=nba_trial.STORE,reserved=(),refresh=True):
 import buffer_post,x_post
 import nba_results
 results=nba_results.plans(now,log_book,root,reserved)
 if not review_ready(now):return results
 committed={e['id'] for e in log_book.get('posts',[]) if not retryable_cancelled(e,now) and
            (not e.get('nbaDiscordOnly') or e.get('bufferPostId') or e.get('sentAt') or e.get('cancelledAt') or e.get('deletedAt'))}
 pending=[p for p in public_rows(root) if not p.get('result') and p['id'] not in committed
          and boxscores.instant(p['publishedAt'])<=now
          and boxscores.instant(p['kickoff'])>now+timedelta(minutes=15)
          and boxscores.instant(p['kickoff']).astimezone(nba_trial.EASTERN).date()==now.astimezone(nba_trial.EASTERN).date()]
 import one_swipe
 told={e['id'] for e in log_book.get('posts',[]) if (e.get('discord') or {}).get('state')=='sent'}
 pending=[p for p in pending if p['id'] not in told or not one_swipe.state(p,boxscores.instant(p['kickoff']),log_book,now)]
 if not pending:return results
 if refresh:
  nba_capture.step(now,budget=nba_capture.Budget(requests=10,seconds=60))
  now=max(now,datetime.now(timezone.utc))
 busy=buffer_post.taken({'posts':[e for e in log_book.get('posts',[]) if not e.get('nbaDiscordOnly')]},now)+[p[3] for p in (*reserved,*results)]
 plans=[]
 for play in pending:
  if not current_match(play,now):continue
  if play.get('result') or play['id'] in committed:continue
  game_day=boxscores.instant(play['kickoff']).astimezone(nba_trial.EASTERN).date()
  if game_day!=now.astimezone(nba_trial.EASTERN).date():continue
  early=boxscores.instant(play['kickoff']).astimezone(nba_trial.EASTERN).hour<10 or (boxscores.instant(play['kickoff']).astimezone(nba_trial.EASTERN).hour==10 and boxscores.instant(play['kickoff']).astimezone(nba_trial.EASTERN).minute<30)
  target=datetime.combine(game_day,datetime.min.time(),nba_trial.EASTERN).replace(hour=8 if early else 9,minute=30)
  # A reviewed prop must not age out waiting for the old preview clock.
  # Preserve the existing Discord lead, spacing, caps and quote checks.
  import nba_reviewed_props
  if play.get('selectionMethod')==nba_reviewed_props.METHOD:target=now
  retry=next((e for e in reversed(log_book.get('posts',[])) if e.get('id')==play['id'] and retryable_cancelled(e,now)),None)
  earliest=post_windows.play_due(now,now,retry['discord']['sentAt'] if retry else None)
  cutoff=boxscores.instant(play['kickoff'])-timedelta(minutes=15)
  due=buffer_post.play_slot(max(target,earliest+post_windows.jitter(play['id'])),busy,cutoff,key=play['id'])
  if due>=cutoff:due=buffer_post.play_slot(max(target,earliest),busy,cutoff)
  if due>=cutoff:continue
  teams=play['game']['teams']
  name=lambda side: teams[side].get('displayName') or teams[side].get('name') or teams[side]['abbreviation']
  title=f"{name('away')} at {name('home')}"
  titles=[title]
  if play.get('marketType')=='player':
   import nba_prop_release
   # Owner, Dec 1: people search teams and players on X. Name the teams as fans
   # search them ("Pistons at Hawks"); the abbreviations stay as the fallback.
   nick=lambda side: teams[side].get('shortName') or teams[side]['abbreviation']
   abbr=f"{teams['away']['abbreviation']} at {teams['home']['abbreviation']}"
   titles=list(dict.fromkeys([f"{nick('away')} at {nick('home')}",abbr]))
   selection=nba_prop_release.selection(play)
  elif play.get('marketType')=='total': selection=f"{play['direction'].upper()} {play['line']:g}"
  else:
   team=name(play['direction'])
   selection=f"{team} MONEYLINE" if play['marketType']=='moneyline' else f"{team} {play['line']:+g}"
  projection=''
  text=None
  for title,reason in ((title,reason) for title in titles for reason in play['reasons']):
   from social_copy import projection_free_reason
   reason=projection_free_reason(reason)
   if not reason:continue
   heading=daily_potd.LABEL if daily_potd.designation(play) else (play.get('series') or nba_pick_policy.label(boxscores.instant(play['publishedAt'])))
   candidate=f"🏀 {heading}\n{title}\n{selection} ({play['odds']:+d}, {play['book']})\n{projection}\n{reason}\n#NBA"
   final_candidate=candidate
   if play.get('marketType')=='player':
    import social_voice
    final_candidate=buffer_post.x_ticket_copy(social_voice.finish(candidate),'play',play['id'])
    if x_post.tweet_length(final_candidate)>x_post.LIMIT:
     candidate=candidate.removesuffix('\n#NBA')
     final_candidate=buffer_post.x_ticket_copy(social_voice.finish(candidate),'play',play['id'])
    if x_post.tweet_length(final_candidate)>x_post.LIMIT:
     candidate=candidate.removeprefix('🏀 ')
     final_candidate=buffer_post.x_ticket_copy(social_voice.finish(candidate),'play',play['id'])
   if x_post.tweet_length(final_candidate)<=x_post.LIMIT and not x_post.x_style(final_candidate):
    text=candidate;break
  if not text:continue
  plans.append((play['id'],'nba-trial',text,due,daily_potd.card_key(play)))
  busy.append(due)
 return plans+results




def discord_delivery_due(now,log_book,root=nba_trial.STORE):
 """Wake only the existing mirror for admitted NBA cards awaiting deployment."""
 if now<DISCORD_FIRST_FROM or not review_ready(now):return False
 known={e.get('id') for e in log_book.get('posts',[])}
 return any(not p.get('result') and p['id'] not in known
            and boxscores.instant(p['kickoff'])>now+timedelta(minutes=15)
            and boxscores.instant(p['kickoff']).astimezone(nba_trial.EASTERN).date()==now.astimezone(nba_trial.EASTERN).date()
            for p in public_rows(root))


def queue_discord_first(now,log_book,plans,root=nba_trial.STORE,opener=None):
 """Prepare admitted NBA delivery before any Buffer discovery/API operation.

 A Discord-only row has no provider ID or X sent receipt. Existing mirror/result
 machinery owns its real Discord receipt; a later Buffer success upgrades this
 same row, preserving that receipt and never resending the original message.
 """
 import buffer_post,x_post,social_voice,social_style,pick_card
 if now<DISCORD_FIRST_FROM or not nba_pick_policy.active(now):return 0
 originals={p['id']:p for p in public_rows(root)};added=0
 for guid,kind,text,due,card_key in plans:
  if kind!='nba-trial' or any(e.get('id')==guid for e in log_book.get('posts',[])):continue
  play=originals.get(guid)
  if not play or play.get('result') or not current_match(play,now):continue
  if boxscores.instant(play['kickoff'])<=now+timedelta(minutes=15):continue
  text=buffer_post.x_ticket_copy(social_voice.finish(buffer_post.without_playbook(text)),'play',guid)
  issues=x_post.x_style(text)
  if social_style.active(now):issues+=social_style.issues(text)
  if issues or x_post.tweet_length(text)>x_post.LIMIT or not card_key:continue
  image=buffer_post.live_card_url(card_key,opener)
  if not image:continue
  if pick_card.ticket_enabled(moment=due) and not buffer_post.ticket_art_live(image):continue
  if social_style.active(now) and not buffer_post.plain_art_live(image):continue
  log_book.setdefault('posts',[]).append(dict(id=guid,kind='buffer:nba-trial',nbaPick=True,
   nbaDiscordOnly=True,postedAt=boxscores.stamp(now),dueAt=boxscores.stamp(due),
   queuedText=text,textHash=x_post.text_hash(text),card=True,cardKey=card_key,
   discord=dict(state='pending',destination='plays',text=buffer_post.without_playbook(text),
                image=image,readyAt=boxscores.stamp(now))))
  added+=1
 return added


def render_due(now,folder,log=print,root=nba_trial.STORE,restore=None):
 import ticket_cards,ticket_kit,pick_card,x_post
 post_rows=x_post.load_log().get('posts',[])
 posted={e['id'] for e in post_rows if e.get('bufferPostId') or e.get('sentAt')}
 visible=sorted(current_plays(root),key=lambda p:p['publishedAt'])[-20:]
 referenced={p['id'] for p in visible}
 # Confirmed attachments are immutable. A fresh checkout has no ignored card
 # cache, so restore the exact live attachment before enforcing that invariant.
 # This is the same recovery path used by the regular feed card renderers.
 if restore:
  keys={str(e.get('cardKey') or e['id']).lower() for e in post_rows
        if e.get('id') in referenced and (e.get('bufferPostId') or e.get('sentAt'))}
  restore(folder,keys)
 for play in public_rows(root):
  if play.get('marketType')=='player' and play.get('result'):
   import nba_results
   nba_results.render(play,folder)
  path=Path(folder)/(daily_potd.card_key(play)+'.png')
  if path.exists():continue
  if play['id'] in posted:
   if play['id'] in referenced or not play.get('result') or now-boxscores.instant(play['publishedAt'])<=timedelta(days=8):
    raise ValueError('Referenced NBA Trial original card missing: '+play['id'])
   log('Old unreferenced NBA Trial card missing; preserved attachment, skipped site art: '+play['id']);continue
  if play.get('marketType')=='player':
   import nba_prop_release
   pick_card.render(nba_prop_release.card(play),path)
   continue
  if play.get('marketType')=='total':
   current={'total':{'line':play['line'],'under':play['odds'] if play['direction']=='under' else play['oppositeOdds'],'over':play['odds'] if play['direction']=='over' else play['oppositeOdds']}}
  else:
   other='away' if play['direction']=='home' else 'home';price_key='moneyline' if play['marketType']=='moneyline' else 'spreadPrice'
   current={play['direction']:{price_key:play['odds']},other:{price_key:play['oppositeOdds']}}
   if play['marketType']=='spread':
    current[play['direction']]['spreadLine']=play['line'];current[other]['spreadLine']=-play['line']
  quote={'book':play['book'],'retrievedAt':play['retrievedAt'],'current':current}
  # Same reviewed layout; actual play label and real supporting reason replace preview wording.
  svg=nba_trial.preview_svg(play['game'],quote,preview=False,direction=play['direction'],reason=play['reasons'][0],
                            market=play.get('marketType','total'),line=play['line'],odds=play['odds'],units=play.get('riskUnits',1),
                            series_label=daily_potd.LABEL if daily_potd.designation(play) else play.get('series') or nba_pick_policy.label(boxscores.instant(play['publishedAt'])))
  pick_card.render(svg,path)


def current_match(play,now):
 import nba_reviewed_props
 if play.get('selectionMethod')==nba_reviewed_props.METHOD:
  # The append-only ledger stores the reviewed evidence, not transient flags.
  # Reconstruct them only from an audited original; evaluate still reruns all
  # current role, exact quote and official participation checks below.
  if not nba_reviewed_props.audit_original(play):return False
  play=dict(play,sideVerified=True,exactLineVerified=True,roleChecked=True)
  other=[r for r in rows() if r.get('id')!=play['id']]
  return not nba_trial.evaluate(play,other,now,sourced_send_recheck=True)
 for candidate in candidates(now,lead_minutes=0):
  nba_trial.staking.apply(candidate,now)
  if candidate['id']==play['id'] and all(candidate[k]==play[k] for k in ('book','line','odds','direction')):
   if play.get('marketType')=='player' and any(candidate.get(k)!=play.get(k) for k in ('athleteId','team','player','stat','period','model','reasons')):continue
   try:review={} if nba_pick_policy.active(now) else json.loads(REVIEW.read_text())
   except (OSError,ValueError):return False
   other=[r for r in rows() if r.get('id')!=play['id']]
   return not nba_trial.evaluate(candidate,other,now,preview_sent=review.get('sentAt'))
 return False


def on_x(play,now,rows=None):
 """(True, note) when a play already public on X can still go to Discord on its original terms.

 Dec 2: Okongwu under 2.5 assists went out on X at -104, the book moved to -108 and Discord held it, so members
 never got a play that was already public. Once X has it, a moved price is something to say under the play, not a
 reason to keep it from them. A player since ruled out, and a game that has started, still hold.
 """
 import nba_player_props
 try:
  if now>=boxscores.instant(play['kickoff']):return False,None
 except (KeyError,TypeError,ValueError):return False,None
 if play.get('marketType')!='player':return False,None
 rows=nba_player_props.build(now,nba_capture.STORE,limit=None)['rows'] if rows is None else rows
 row=next((r for r in rows if str(r.get('eventId')).removeprefix('NBA-')==str(play.get('eventId')).removeprefix('NBA-')
           and str(r.get('athleteId'))==str(play.get('athleteId')) and r.get('stat')==play.get('stat')
           and r.get('book')==play.get('book')),None)
 if row is None:return False,None
 if str(row.get('hold') or '').startswith(('Availability: ','Availability sources disagree')):return False,None
 odds=row.get(play.get('direction'))
 if type(odds) not in (int,float) or not nba_player_props.fresh(row.get('sourceAt'),now,4):return True,None
 if row.get('line')!=play.get('line'):
  return True,f"{play['book']} has moved to {play['direction']} {row['line']:g} ({int(odds):+d}) since I posted it."
 return True,f"{play['book']} has it at {int(odds):+d} now." if int(odds)!=play.get('odds') else None


def precheck(now,log_book,refresh=True,delete=None):
 import buffer_post
 due=[e for e in log_book.get('posts',[]) if e.get('kind')=='buffer:nba-trial' and e.get('bufferPostId')
      and not e.get('sentAt') and not e.get('cancelledAt')
      and 0<=(boxscores.instant(e['dueAt'])-now).total_seconds()<=45*60]
 if not due:return False
 if refresh and review_ready(now):
  nba_capture.step(now,budget=nba_capture.Budget(requests=10,seconds=60))
  now=max(now,datetime.now(timezone.utc))
 plays={p['id']:p for p in public_rows()};changed=False
 for entry in due:
  play=plays.get(entry['id'])
  okay=bool(play and review_ready(now) and current_match(play,now))
  entry['nbaPrecheck']={'at':boxscores.stamp(now),'result':'clear' if okay else 'held'};changed=True
  if not okay:
   status=buffer_post.graphql(buffer_post.STATUS,{'id':entry['bufferPostId']}).get('post') or {}
   if status.get('status')=='sent' or status.get('sentAt'):
    link=status.get('externalLink') or ''
    entry.update(sentAt=status.get('sentAt') or boxscores.stamp(now),link=link or None,
                 tweetId=link.rsplit('/',1)[-1] if '/status/' in link else None)
    entry['nbaPrecheck']['result']='already-sent';continue
   if status.get('status')!='scheduled':raise buffer_post.BufferError('NBA cancellation needs confirmed private scheduled state')
   (delete or buffer_post.delete_post)(entry['bufferPostId'])
   removed=max(now,datetime.now(timezone.utc))
   entry['cancelledAt']=boxscores.stamp(removed)
   entry['nbaCancellation']=dict(state='deleted-before-due' if removed<boxscores.instant(entry['dueAt']) else 'deleted',
      postId=entry['bufferPostId'],priorState='scheduled',verifiedAt=boxscores.stamp(removed),
      deletedAt=boxscores.stamp(removed),textHash=entry.get('textHash'))
   entry['nbaHold']='Role or exact-price check did not clear. The published play stays in its record.'
 return changed


def retryable_cancelled(entry,now):
 """Only a verified private deletion can reopen the original delivery intent."""
 import x_post
 try:
  proof=entry.get('nbaCancellation') or {}
  return bool(entry.get('kind')=='buffer:nba-trial' and entry.get('nbaPick') is True
   and entry.get('nbaHold') and not any(entry.get(k) for k in ('sentAt','link','tweetId','deletedAt','error'))
   and proof.get('state')=='deleted-before-due' and proof.get('priorState')=='scheduled'
   and proof.get('postId')==entry.get('bufferPostId') and proof.get('textHash')==entry.get('textHash')
   and entry.get('textHash') and x_post.text_hash(entry.get('queuedText') or '')==entry['textHash']
   and boxscores.instant(entry['cancelledAt'])<=boxscores.instant(proof['deletedAt'])<boxscores.instant(entry['dueAt'])
   and boxscores.instant(proof['deletedAt'])<=boxscores.instant(proof['verifiedAt'])<=now
   and (entry.get('discord') or {}).get('state')=='sent' and entry['discord'].get('sentAt'))
 except (KeyError,ValueError,TypeError):return False


PAST_DUE_REJECTION = 'Buffer createPost refused: Scheduled time must be in the future'
LENGTH_REJECTION = 'Buffer createPost refused: Invalid post: Twitter / X posts cannot exceed 280 characters.'
NOT_IN_BUFFER = 'Buffer queue and sent posts checked after a lost answer: this post was never created'
RETRY_PREFIX = {PAST_DUE_REJECTION: 'past-due:', LENGTH_REJECTION: 'caption-length:', NOT_IN_BUFFER: 'not-in-buffer:'}


def record_past_due_rejection(guid, now, root=nba_trial.STORE, *, source=PAST_DUE_REJECTION):
 """Keep Buffer's definite answer alongside the original create intent."""
 if source not in RETRY_PREFIX:
  return False
 attempts = [row for row in rows(root) if row.get('type') == 'send-attempt' and row['id'] == guid]
 if len(attempts) != 1 or boxscores.instant(attempts[0]['retrievedAt']) > now:
  return False
 attempt = attempts[0]
 rejection = dict(type='send-rejected', id=guid, season=attempt['season'],
                  retrievedAt=boxscores.stamp(now), attemptAt=attempt['retrievedAt'],
                  source=source)
 existing = any(row.get('type') == 'send-rejected' and row['id'] == guid for row in rows(root))
 if existing:
  return False
 return bool(nba_capture.append_changed([rejection], root, lambda row: (row['type'], row['id'])))


def reserve_delivery(guid,now,root=nba_trial.STORE,cancelled=None):
 """Retry once after a proven rejection or deletion; ambiguous creates stay held."""
 saved=rows(root)
 retry=cancelled.get('bufferPostId') if cancelled and retryable_cancelled(cancelled,now) and cancelled.get('id')==guid else None
 attempts=[r for r in saved if r.get('type')=='send-attempt' and r['id']==guid]
 if not cancelled and len(attempts) == 1 and any(
     row.get('type') == 'send-rejected' and row['id'] == guid
     and row.get('attemptAt') == attempts[0]['retrievedAt']
     and row.get('source') in RETRY_PREFIX
     and boxscores.instant(attempts[0]['retrievedAt']) <= boxscores.instant(row['retrievedAt']) <= now
     for row in saved):
  reason = next(row['source'] for row in saved if row.get('type')=='send-rejected' and row['id']==guid)
  retry = RETRY_PREFIX[reason] + attempts[0]['retrievedAt']
 if attempts and (not retry or any(r.get('retryOf')==retry for r in attempts)):return False
 if cancelled and not retry:return False
 play=next((r for r in saved if r.get('type')=='publish' and r['id']==guid),None)
 if not play:return False
 if play.get('marketType')=='player' and not current_match(play,now):return False
 row={'type':'send-attempt','id':guid,'season':play['season'],
      'retrievedAt':boxscores.stamp(now),'source':'Buffer create intent'}
 if retry:row['retryOf']=retry
 nba_capture.append_changed([row],root,lambda r:(r['type'],r['id'],r.get('retryOf')))
 return True


def current_plays(root=nba_trial.STORE, *, plays=None):
 if plays is None:plays=public_rows(root)
 if not plays:return []
 latest=max(plays,key=lambda p:(p['season'],boxscores.instant(p['kickoff'])))
 return [p for p in plays if (p['season'],p['seasonType'])==(latest['season'],latest['seasonType'])]


def delivery_failed(guid,now):
 import run
 run.alert('NBA Trial delivery needs reconciliation',
           f'{guid}: Buffer did not confirm the create attempt. Automatic retry is held to prevent a duplicate; the published NBA record remains intact.',now=now)
