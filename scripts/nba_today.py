"""Read-only NBA Today payload from free stored evidence; no feed call or play admission."""
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boxscores
import espn_props
import nba_capture
import paper
import nba_trial
import nba_trial_runtime
import nba_readiness
import nba_roster_runtime

ROOT = Path(__file__).resolve().parents[1]
BOX = ROOT/'data'/'sport-box'
STAT_NAMES={'pts':'points','reb':'rebounds','ast':'assists','fg3m':'threes','pra':'points + rebounds + assists'}
FLOORS={'pts':15,'reb':5,'ast':4,'fg3m':2}


def public_payloads(data):
    """Keep the slate board short while the individual matchups carry full coverage."""
    from nba_player_props import display_rows

    props = data.get('playerProps', {})
    overview = {k: v for k, v in data.items() if k != 'playerProps'}
    if isinstance(overview.get('readiness'), dict):
        overview['readiness'] = {'stage': overview['readiness'].get('stage')}
    overview['playerPropsFile'] = 'nba-props.json'
    overview['playerProps'] = {k: props[k] for k in ('availabilityAt', 'availableRows', 'note') if k in props}
    favorites = defaultdict(list)
    for row in props.get('rows', []):
        event = row.get('eventId')
        if event and row.get('favorite') is True and not row.get('hold') and len(favorites[event]) < 3:
            favorites[event].append({key: row[key] for key in (
                'athleteId', 'name', 'stat', 'statName', 'kickoff', 'line', 'book',
                'sourceAt', 'availabilityReportedAt', 'side', 'over', 'under',
            ) if key in row})
    overview['favoriteProps'] = dict(favorites)
    overview['teamTrends'] = list({json.dumps(r, sort_keys=True): r for r in data.get('teamTrends', [])}.values())
    board = {'generatedAt': data.get('generatedAt'), **props}
    if len(props.get('rows', [])) > 60:
        board['rows'] = display_rows(props['rows'], 60)
    board['rows'] = [slate_prop_row(row) for row in board.get('rows', [])]
    return overview, board


def slate_prop_row(row):
    summary = {key: value for key, value in row.items() if value is not None}
    if row.get('currentRole'):
        summary['currentRole'] = {key: row['currentRole'][key]
                                  for key in ('games', 'minutes', 'starts', 'asOf', 'source')
                                  if key in row['currentRole']}
    return summary


# Full quote identities and the fields used by matchup tables, search and charts.
MATCHUP_PROP_FIELDS = ('eventId', 'athleteId', 'name', 'team', 'teamName', 'teamAbbr',
                       'kickoff', 'stat', 'statName', 'line', 'book', 'over', 'under',
                       'sourceAt', 'availabilityReportedAt', 'hold', 'side', 'favorite')
MATCHUP_PROP_DETAIL = {
    'projection': ('value', 'minutes', 'low', 'high', 'window'),
    'currentRole': ('games', 'minutes'),
    'last5': ('hits', 'games'),
    'last10': ('hits', 'games'),
}


def matchup_prop_row(row):
    summary = {key: row[key] for key in MATCHUP_PROP_FIELDS if key in row}
    for key, fields in MATCHUP_PROP_DETAIL.items():
        value = row.get(key)
        if isinstance(value, dict):
            summary[key] = {field: value[field] for field in fields if field in value}
    return summary


def matchup_prop_payloads(props):
    """Group all eligible comparison rows by matchup before the slate-board cap."""
    by_event = defaultdict(list)
    for row in props.get('rows', []):
        event = str(row.get('eventId', ''))
        if event.isascii() and event.isdecimal():
            by_event[event].append(matchup_prop_row(row))
    files = {}
    for event, rows in sorted(by_event.items()):
        # Each column comes from the public per-matchup field list above.
        columns = sorted({key for row in rows for key in row})
        files[event] = {'generatedAt': props['generatedAt'], 'columns': columns,
                        'values': [[row.get(key) for key in columns] for row in rows]}
    return files


def read_json(path, fallback):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return fallback


def fresh(value, now, hours=4):
    try:
        return 0 <= (now-boxscores.instant(value)).total_seconds() <= hours*3600
    except (TypeError, ValueError):
        return False


def matchup_quotes(quote, now):
    """Expose only verified same-snapshot pairs; no new feed or model inference."""
    if not fresh(quote.get('retrievedAt'), now):
        return {}
    current = quote.get('current') or {}
    out = {}
    for market in ('spread', 'moneyline'):
        try:
            home, away = current['home'], current['away']
            key = 'spreadPrice' if market == 'spread' else 'moneyline'
            hp, ap = espn_props.price(home[key]), espn_props.price(away[key])
            if not .99 <= espn_props.implied(hp) + espn_props.implied(ap) <= 1.15:
                continue
            pair = {'home': hp, 'away': ap, 'book': quote['book'], 'retrievedAt': quote['retrievedAt']}
            if market == 'spread':
                hl, al = espn_props.number(home['spreadLine']), espn_props.number(away['spreadLine'])
                if abs(hl + al) > .001:
                    continue
                pair.update(homeLine=hl, awayLine=al)
            out[market + 'Quote'] = pair
        except (KeyError, TypeError, ValueError):
            continue
    return out


def first_seen(first, latest):
    """The first stored DraftKings spread and total for a game, when they differ from the latest: the Games board's
    "line moved" note. It is the first line we recorded, not necessarily the book's opener."""
    if not first or not latest or first.get('retrievedAt') == latest.get('retrievedAt'):
        return None
    out = {'book': first.get('book'), 'retrievedAt': first.get('retrievedAt')}
    try:
        line = espn_props.number(first['current']['home']['spreadLine'])
        if line != espn_props.number(latest['current']['home']['spreadLine']):
            out['homeLine'] = line
    except (KeyError, TypeError, ValueError):
        pass
    try:
        total = espn_props.number(first['current']['total']['line'])
        if total > 0 and total != espn_props.number(latest['current']['total']['line']):
            out['total'] = total
    except (KeyError, TypeError, ValueError):
        pass
    return out if len(out) > 2 else None


ROTATION_MINUTES = 15
REGULAR_MINUTES, REGULAR_GAMES = 25, 20


def missing_rotation(game, snapshot, logs, season, now, limit=6):
    """Rotation players (15+ minutes a game this season, three or more games) listed Out or Doubtful for this game,
    most minutes first. A regular who got hurt before his third game (Paolo Banchero, owner Dec 31: "Is banchero
    out?!!") is listed on last season's minutes, marked lastSeason. Fringe two-way players stay off the board; the game page keeps the full report."""
    rows, _ = nba_capture.availability_for_game(snapshot, game, now)
    teams = {str(t.get('id')) for t in (game.get('teams') or {}).values()}
    out = {}
    for row in rows:
        status = str(row.get('status') or '').strip()
        if status.casefold() not in ('out', 'doubtful') or str(row.get('team')) not in teams:
            continue
        minutes = [h['stats'].get('min') for h in logs.get((season, str(row.get('athleteId'))), [])
                   if h.get('team') == str(row.get('team')) and isinstance(h['stats'].get('min'), (int, float))]
        floor, last = ROTATION_MINUTES, False
        if len(minutes) < 3:
            minutes = [h['stats'].get('min') for h in logs.get((season - 1, str(row.get('athleteId'))), [])
                       if isinstance(h['stats'].get('min'), (int, float))]
            floor, last = REGULAR_MINUTES, True
            if len(minutes) < REGULAR_GAMES:
                continue
        if sum(minutes) / len(minutes) < floor:
            continue
        out.setdefault(str(row['team']), []).append({'name': row.get('name'), 'status': status.title(),
                                                     'minutes': round(sum(minutes) / len(minutes)),
                                                     **({'lastSeason': True} if last else {})})
    return {team: sorted(players, key=lambda p: -p['minutes'])[:limit] for team, players in out.items()}


def matched_final_scores(game, final, now):
    """Return the team score only when the stored final matches this matchup."""
    if final.get('state') != 'post':
        return None
    try:
        tip = boxscores.instant(game['kickoff'])
        received = boxscores.instant(final['retrievedAt'])
        if not (tip == boxscores.instant(final['kickoff']) < received <= now):
            return None
        sides = ('away', 'home')
        if any(not final[side]['id'] or str(final[side]['id']) != str(game['teams'][side]['id'])
               for side in sides):
            return None
        scores = {side: final[f'{side}Score'] for side in sides}
    except (KeyError, TypeError, ValueError):
        return None
    if any(type(score) is not int or score < 0 for score in scores.values()):
        return None
    return scores if scores['away'] != scores['home'] else None


def reconcile_final_scores(games, finals, now):
    """Advance matching slate games from the saved team-results feed."""
    for final in finals:
        game_id = f"NBA-{final.get('eventId')}"
        game = games.get(game_id)
        if game and (scores := matched_final_scores(game, final, now)):
            games[game_id] = dict(game, status='final', scores=scores)


def build(now=None, root=nba_capture.STORE, boxes=None, model_factory=None, *, delivered=None, scoreboard=None, team_finals=(), prop_limit=60):
    now=now or datetime.now(timezone.utc); root=Path(root)
    if delivered is None:
        from build_site import nba_record_picks
        delivered = nba_record_picks(now)
    slate=read_json(root/'slate.json',{})
    scoreboard = scoreboard or {}
    captured_games = {game['id']: game for game in slate.get('games', [])}
    scoreboard_fresh = scoreboard.get('status') == 'ok' and fresh(scoreboard.get('checkedAt'), now, 24)
    if scoreboard_fresh:
        for game in scoreboard.get('games', []):
            current = captured_games.get(game['id'])
            if (current and current.get('status') != 'final' and game.get('status') in
                    ('in_progress', 'final', 'suspended', 'delayed', 'postponed', 'cancelled', 'canceled')
                    and (not slate.get('retrievedAt') or boxscores.instant(scoreboard['checkedAt']) >= boxscores.instant(slate['retrievedAt']))
                    and boxscores.instant(game['kickoff']) == boxscores.instant(current['kickoff'])
                    and all(str(game['teams'][side]['id']) == str(current['teams'][side]['id']) for side in ('away', 'home'))):
                captured_games[game['id']] = dict(current, status=game['status'], statusDetail=game.get('statusDetail'),
                                                   scores=game.get('scores') or {})
            if game.get('status') == 'scheduled' and game.get('timeConfirmed') is True and boxscores.instant(game['kickoff']) > now:
                captured_games.setdefault(game['id'], game)
    reconcile_final_scores(captured_games, team_finals, now)
    if boxes is None:
        boxes=list({r['eventId']:r for p in BOX.glob('nba-*.jsonl') for r in boxscores.read_store(p)}.values())
    injury_snapshot=read_json(root/'injuries-current.json',{})
    season=max((g.get('season',now.year+1) for g in captured_games.values()),default=now.year+1)
    latest={}; first={}
    for p in (root/'quotes').glob('*.jsonl'):
        for row in boxscores.read_store(p):
            latest[(row['eventId'],row['book'])]=row
            key=(row['eventId'],row['book'])
            if key not in first or str(row.get('retrievedAt'))<str(first[key].get('retrievedAt')):first[key]=row
    games=[]; models={}
    for game in sorted(captured_games.values(),key=lambda g:g['kickoff']):
        row={k:game[k] for k in ('id','providerId','season','seasonType','kickoff','status','statusDetail','teams','scores') if k in game}
        if (game.get('status') == 'scheduled' and boxscores.instant(game['kickoff']) > now
                and game.get('seasonType') in ('regular-season', 'post-season')):
            try:
                if game['season'] not in models:
                    models[game['season']] = (model_factory or paper.model_for)('NBA',game['season'],now.timestamp())
                projection=models[game['season']].predict(game['teams']['home']['id'],game['teams']['away']['id'])
                if now.date()>=datetime(2026,10,27).date():
                    result=nba_roster_runtime.current(game,projection,now,root,boxes=boxes)
                    projection,families=nba_roster_runtime.apply_validated(projection,result)
                    row['rosterContext']=nba_roster_runtime.public_context(result,families)
                if all(isinstance(projection.get(k),(float,int)) and math.isfinite(projection[k]) for k in ('margin','total')):
                    row['projection']={'home':round((projection['total']+projection['margin'])/2,1),
                                       'away':round((projection['total']-projection['margin'])/2,1),
                                       'margin':round(projection['margin'],1),
                                       'total':round(projection['total'],1),'sparse':bool(projection.get('sparse')),
                                       'label':'Research projection'}
                    chance=projection.get('homeWinProb')
                    if type(chance) in (int,float) and math.isfinite(chance) and 0<=chance<=1:
                        row['projection']['winProb']=chance
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if game.get('status')=='scheduled' and boxscores.instant(game['kickoff'])>now:
            for book in ('DraftKings',):
                quote=latest.get((str(game['providerId']),book),{})
                row.update(matchup_quotes(quote, now))
                total=(quote.get('current') or {}).get('total') or {}
                if not fresh(quote.get('retrievedAt'),now): continue
                try:
                    line=espn_props.number(total['line'])
                    if line<=0:continue
                    over,under=espn_props.price(total['over']),espn_props.price(total['under'])
                    if .99<=espn_props.implied(over)+espn_props.implied(under)<=1.15:
                        row['totalQuote']={'line':line,'over':over,'under':under,'book':book,'retrievedAt':quote['retrievedAt']}
                        break
                except (KeyError,TypeError,ValueError): pass
            if row.get('spreadQuote') or row.get('totalQuote'):
                opened=first_seen(first.get((str(game['providerId']),'DraftKings')),latest.get((str(game['providerId']),'DraftKings')))
                if opened:row['firstQuote']=opened
        games.append(row)
    logs=defaultdict(list)
    for box in sorted(boxes,key=lambda b:b['kickoff']):
        if box['seasonType']!=2 or boxscores.instant(box['kickoff'])>=now: continue
        for player in box.get('players',[]):
            if player.get('dnp'): continue
            logs[(box['season'],player['id'])].append({'name':player['name'],'team':player['team'],
                                                      'stats':player['stats'],'date':box['kickoff'][:10]})
    for row in games:
        if row.get('status')=='scheduled' and boxscores.instant(row['kickoff'])>now:
            out=missing_rotation(row,injury_snapshot,logs,season,now)
            if out:row['out']=out
    trend_season=season if any(s==season for s,_ in logs) else season-1
    trends=[]
    for (s,athlete),history in sorted(logs.items(),key=lambda p:(-len(p[1]),p[0])):
        if s!=trend_season or len(history)<3: continue
        for stat in ('pts','reb','ast'):
            window=history[-15:]
            if any(stat not in r['stats'] for r in window): continue
            values=[r['stats'][stat] for r in window]
            trends.append({'athleteId':athlete,'name':window[-1]['name'],'stat':stat,'statName':STAT_NAMES[stat],
                           'games':len(values),'average':round(sum(values)/len(values),1),
                           'values':values,'dates':[r['date'] for r in window],'season':s,
                           'window':'This season' if s==season else 'Last season · regular season'})
        if len(trends)>=12: break
    props={}
    for path in (root/'props').glob('*.jsonl'):
        for row in boxscores.read_store(path): props[(row['eventId'],row['athleteId'],row['stat'],row['line'])]=row
    prep=[]
    scheduled={str(g['providerId']):g for g in games if g['status']=='scheduled' and g['seasonType']=='regular-season'}
    for row in props.values():
        current_team=None
        history=logs.get((season,row['athleteId']),[])
        if history:
            current_team=history[-1]['team']
            game=scheduled.get(row['eventId'],{})
            if current_team not in {t.get('id') for t in game.get('teams',{}).values()}:continue
            history=[h for h in history if h['team']==current_team]
        selected_game=scheduled.get(row['eventId'],{})
        game_rows,team_holds=nba_capture.availability_for_game(injury_snapshot,selected_game,now)
        team_holds=nba_capture.player_team_holds(team_holds)
        holds={r['athleteId'] for r in game_rows if nba_capture.player_hold(r.get('status'))}
        if (row['eventId'] not in scheduled or current_team in team_holds or row['athleteId'] in holds or not row.get('sideVerified')
                or not fresh(row.get('retrievedAt'),now) or not fresh(injury_snapshot.get('retrievedAt'),now)
                or len(history)<5 or row['stat'] not in FLOORS or math.floor(row['line'])+1<FLOORS[row['stat']]
                or abs(row.get('over',0))>400 or abs(row.get('under',0))>400): continue
        recent=history[-5:];stat=row['stat']
        if any(stat not in r['stats'] or 'min' not in r['stats'] for r in recent): continue
        hits=sum(r['stats'][stat]>row['line'] for r in recent)
        minutes=[r['stats']['min'] for r in recent]
        if hits<4 or any(r['stats'][stat]<=row['line'] for r in recent[-3:]) or min(minutes[-3:]) < .7*sum(minutes)/5: continue
        if not boxscores.instant(row['kickoff'])>now: continue
        prep.append({'name':recent[-1]['name'],'stat':stat,'statName':STAT_NAMES[stat],'line':row['line'],'over':row['over'],
                     'book':row['book'],'hits':hits,'games':5,'label':'Research','kickoff':row['kickoff']})
    receipts = {row['id']: row for row in delivered}
    trial_rows = [row for row in nba_trial_runtime.rows() if row['id'] in receipts
                  and (row['type'] != 'settle' or boxscores.instant(row['settledAt']) <= now)]
    all_trial_plays = [{**play, **{key: receipts[play['id']].get(key) for key in ('result', 'actual')}}
                      for play in nba_trial_runtime.public_rows() if play['id'] in receipts]
    focused = nba_trial_runtime.current_plays(plays=all_trial_plays)
    focus_ids={p['id'] for p in focused}
    trial_record=nba_trial.snapshot([r for r in trial_rows if r.get('id') in focus_ids])
    plays=sorted(focused,key=lambda p:p['publishedAt'])[-20:]
    periods=sorted({(p['season'],p['seasonType']) for p in all_trial_plays},reverse=True)
    trial_seasons=[{'season':s,'stage':stage,'record':nba_trial.snapshot([r for r in trial_rows if r.get('id') in {p['id'] for p in all_trial_plays if (p['season'],p['seasonType'])==(s,stage)}])} for s,stage in periods]
    public_plays=[{k:p.get(k) for k in ('id','kickoff','publishedAt','marketType','direction','line','odds','book','riskUnits','projection','result','actual','reasons','player','athleteId','stat','period','selectionMethod')} | {'gameId':p.get('gameId') or p['game'].get('id') or p.get('eventId'),'teams':p['game']['teams'],'card':f"data/cards/{p['id'].lower()}.png"} for p in plays]
    readiness=nba_readiness.status(now, capture_root=root)
    started=nba_trial_runtime.review_ready(now, readiness=readiness['readyForLiveTrial'])
    import nba_editorial
    active=[g for g in games if g.get('status')=='scheduled' and g.get('seasonType')=='regular-season'
            and now < boxscores.instant(g['kickoff']) <= now+timedelta(days=2)]
    team_trends=nba_editorial.team_trends(active,now)
    editorial=[{'title':r['title'],'day':r['day'],'card':f"data/cards/{r['key']}.png",'text':r['text']}
               for r in nba_editorial.stored() if not r.get('preview') and r['day']>=nba_capture.sports_refresh.eastern_date(now).isoformat()
               and boxscores.instant(r['capturedAt'])<=now]
    import nba_player_props
    player_props=nba_player_props.build(now,root,boxes,limit=prop_limit)
    # Shared caveats and deterministic explanation text need not be repeated in
    # every lazy-payload row. Counts retain their true denominators; L10 values
    # remain available without duplicating the season/L5 arrays.
    for r in player_props['rows']:
        r.pop('why',None);r.pop('caution',None)
        for key in ('last5','seasonHistory'):
            if key in r:r[key].pop('values',None)
    player_props['note']+=' Recheck player availability and roles before using these estimates.'
    return {'league':'NBA','generatedAt':boxscores.stamp(now),'season':season,'playerProps':player_props,
            'heading':'Opening night · October 20' if nba_capture.sports_refresh.eastern_date(now).isoformat() < '2026-10-20' else 'NBA Today',
            'sourceAt':slate.get('retrievedAt'),'scheduleFresh':fresh(slate.get('retrievedAt'),now,24) or scoreboard_fresh,
            'games':games,'trends':trends[:12],'teamTrends':team_trends,'editorial':editorial,'prep':prep[:10],
            'prepNote':'Current-season games, fresh prices and player availability must clear before a row appears.',
            'readiness':readiness,
            'trial':{'label':nba_trial.nba_pick_policy.label(now),'state':'ready' if started else readiness['stage'],'record':trial_record,'plays':public_plays,'seasons':trial_seasons,
                     'note':(('No NBA play has been released yet.' if not public_plays else 'NBA results are shown separately by sport at their original posted terms.') if readiness.get('readyForPicks') else
                             'The NBA Trial has its own record.' if public_plays else
                             ("NBA Trial is open. No play has been released yet." if readiness['readyForLiveTrial'] else
                              'NBA research is available. No NBA play has been released yet.'))}}
