"""NBA-only, free-feed prop research. No football coefficients or play admission.

Prices are paired within one read/book/line. Names must resolve uniquely against
the two current ESPN rosters. A minutes × per-minute baseline is research, not a
calibrated probability; historical hit counts never become a claimed win chance.
"""
import json
import math
import os
import statistics
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boxscores
import espn_props
import nba_capture
import nba_roles
import sharp_odds
import market_periods
import nba_quarters
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
STORE = nba_capture.STORE
MARKETS = {'player_points':'pts', 'player_rebounds':'reb', 'player_assists':'ast',
           'player_made_threes':'fg3m', 'player_points_+_rebounds_+_assists':'pra',
           'player_points_+_assists':'pa', 'player_points_+_rebounds':'pr',
           'player_rebounds_+_assists':'ra'}
NAMES = {'pts':'points','reb':'rebounds','ast':'assists','fg3m':'threes',
         'pra':'points + rebounds + assists','pa':'points + assists',
         'pr':'points + rebounds','ra':'rebounds + assists'}
BOOKS = {'draftkings':'DraftKings','fanduel':'FanDuel'}
VERSION = 'nba-minutes-rate-v1'
PRIMARY_FIRST_FROM = datetime(2026,11,10,16,30,tzinfo=timezone.utc)
PRIMARY_MARKETS = 'player_points,player_rebounds,player_assists'
# Owner, Dec 1: "yes add the nba alt reads". Up to four more free reads per capture (sixteen
# in all, same 5.2s pace and 150s limit) for DraftKings alternate points, rebounds and assists,
# so NBA tickets can use lower overs the way the owner's winning football tickets do. One game
# carries about 250 alternate rows, mostly long shots, so four reads cover about three games:
# tonight's games rotate through the day's captures, least recently read first.
# Owner, Dec 1 (later): shop the line. FanDuel alternates are read on demand, for the games a
# ticket needs, by scripts/nba_alt_shop.py (shop() below): at most four reads per call, same pace.
MAIN_READS, QUARTER_READS, ALT_READS = 10, 2, 4
READ_CEILING = MAIN_READS + QUARTER_READS + ALT_READS
ALT_BOOK = 'draftkings'
ALT_BATCH = 4
ALT_WINDOW = timedelta(hours=18)
ALT_PRICES = (-1000, 200)      # the rungs a ticket could use; long shots are not stored
ALT_STATS = ('pts', 'reb', 'ast')
ALT_COVERAGE = 'alt-coverage.json'
ALT_DAYS = 2                   # dated alternate files read back for tickets and pick_check


def normal(name):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(name)).lower() if c.isalnum())


def team_normal(name):
    # Verified October23: ESPN team12 uses LA Clippers; Sharp's event listing
    # uses Los Angeles Clippers. This is one exact alias, never fuzzy matching
    # and never a change to player identity or current-roster validation.
    value = normal(name)
    return {'losangelesclippers': 'laclippers'}.get(value, value)


def fresh(stamp, now, hours=4):
    try:
        return timedelta(0) <= now-boxscores.instant(stamp) <= timedelta(hours=hours)
    except (ValueError, TypeError):
        return False


def roster(payload, team, season, retrieved):
    if (str((payload.get('team') or {}).get('id')) != str(team)
            or (payload.get('season') or {}).get('year') != season
            or not isinstance(payload.get('athletes'),list) or not payload['athletes']):
        raise ValueError('NBA roster identity/season unavailable')
    players=[]
    for p in payload['athletes']:
        if not str(p.get('id','')).isdigit() or not p.get('displayName'):
            raise ValueError('NBA roster player identity unavailable')
        players.append({'id':str(p['id']),'name':p['displayName'],
                        'active':p.get('active') is not False and (p.get('active') is True or (p.get('status') or {}).get('type')=='active'),
                        'status':(p.get('status') or {}).get('type'),
                        'photo':(p.get('headshot') or {}).get('href')})
    if len({p['id'] for p in players}) != len(players):
        raise ValueError('Duplicate NBA roster identity')
    return {'league':'NBA','season':season,'team':str(team),'players':players,
            'retrievedAt':retrieved,'source':f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team}/roster'}


def match_games(r, games, now):
    """The slate games a feed row could belong to: both teams and a tip within ten minutes."""
    return [g for g in games if g.get('status')=='scheduled' and g.get('seasonType')=='regular-season'
            and now < boxscores.instant(g['kickoff']) <= now+timedelta(days=2)
            and abs(boxscores.instant(g['kickoff'])-boxscores.instant(r['event_start_time']))<=timedelta(minutes=10)
            and team_normal(g['teams']['home']['name'])==team_normal(r['home_team'])
            and team_normal(g['teams']['away']['name'])==team_normal(r['away_team'])]


def identify(r, games, rosters, now):
    """(game, player, team) for one feed row, or ValueError naming what failed."""
    matches=match_games(r,games,now)
    if len(matches)!=1:raise ValueError('event')
    g=matches[0]; people=[]
    for t in g['teams'].values():
        own=rosters.get(str(t['id']),{})
        if own.get('season')!=g['season'] or not fresh(own.get('retrievedAt'),now,24):
            raise ValueError('roster')
        people += [(p,t) for p in own['players'] if normal(p['name'])==normal(r['player_name'])]
    if len(people)!=1:raise ValueError('identity')
    p,t=people[0]
    if not p['active'] or str(p.get('status','')).lower() in ('inactive','suspended','injured-reserve'):
        raise ValueError('inactive')
    return g,p,t


def fold(rows, games, rosters, now):
    """Reject ambiguous identities and unpaired/contradictory same-read quotes."""
    groups=defaultdict(lambda:defaultdict(set)); meta={}; ignored=defaultdict(int)
    for r in rows:
        try:
            if (r.get('league')!='nba' or r.get('is_live') is not False
                    or r.get('is_active') is not True or r.get('is_player_prop') is not True
                    or any(r.get(k) for k in ('is_stale_pregame_price','is_impossible_scoreline','is_alternate_line'))
                    or r.get('market_type') not in MARKETS or r.get('sportsbook') not in BOOKS
                    or not market_periods.full_game(r)
                    or not fresh(r.get('timestamp'),now,.25)):
                raise ValueError('unsupported')
            g,p,t=identify(r,games,rosters,now)
            line=espn_props.number(r['line']); price=espn_props.price(r['odds_american'])
            side=str(r.get('selection_type') or '').lower()
            label=str(r.get('selection') or '').lower()
            if (side not in ('over','under') or (label in ('over','under') and side!=label)
                    or line<0 or line%1!=.5 or abs(price)>400):
                raise ValueError('price')
            key=(str(g['providerId']),p['id'],MARKETS[r['market_type']],BOOKS[r['sportsbook']],line)
            groups[key][side].add(price)
            meta[key]={'league':'NBA','season':g['season'],'eventId':str(g['providerId']),
                       'athleteId':p['id'],'name':p['name'],'team':str(t['id']),
                       'teamName':t['name'],'teamAbbr':t['abbreviation'],'photo':p.get('photo'),
                       'kickoff':g['kickoff'],'stat':key[2],'book':key[3],'line':line,
                       'sourceAt':r['timestamp'],'retrievedAt':boxscores.stamp(now),
                       'source':'https://sharpapi.io','sideVerified':True,'kind':'main'}
        except (KeyError,TypeError,ValueError,OverflowError) as error:
            ignored[str(error) if str(error) in ('identity','roster','event','inactive','price') else 'unsupported']+=1
    paired=defaultdict(list)
    for key,sides in groups.items():
        if set(sides)!= {'over','under'} or any(len(v)!=1 for v in sides.values()):
            ignored['unpaired-or-conflicting']+=1;continue
        over=next(iter(sides['over']));under=next(iter(sides['under']))
        if not .99<=espn_props.implied(over)+espn_props.implied(under)<=1.15:
            ignored['pair-price']+=1;continue
        paired[key[:4]].append(dict(meta[key],over=over,under=under))
    # Providers sometimes mark every rung main. Use the two-sided, nearest-even
    # rung, not array order or a one-sided alternate disguised as a main line.
    result=[min(v,key=lambda r:(abs(espn_props.implied(r['over'])-espn_props.implied(r['under'])),r['line'])) for v in paired.values()]
    return result,dict(ignored)


def fresh_future(kickoff, now):
    try:
        return boxscores.instant(kickoff)>now
    except (ValueError,TypeError):
        return False


def main_key(r):
    return (str(r['eventId']), str(r['athleteId']), r['stat'], r['book'])


def alt_key(r):
    return (str(r['eventId']), str(r['athleteId']), r['stat'], r['book'], r['line'], r['side'])


def sharp_events(rows, games, now):
    """ESPN event -> SharpAPI event_id, read from this capture's own main-line rows."""
    seen=defaultdict(set)
    for r in rows:
        if not r.get('event_id'):continue
        try:
            matches=match_games(r,games,now)
        except (KeyError,TypeError,ValueError,OverflowError):
            continue
        if len(matches)==1:
            seen[str(matches[0]['providerId'])].add(str(r['event_id']))
    return {event:next(iter(ids)) for event,ids in seen.items() if len(ids)==1}


def alt_batch(games, events, coverage, now):
    """Games tipping within ALT_WINDOW, least recently read in full first, then by tip; in tip order."""
    soon=[g for g in games if str(g['providerId']) in events
          and now<boxscores.instant(g['kickoff'])<=now+ALT_WINDOW]
    done=lambda g:str((coverage.get(str(g['providerId'])) or {}).get('completeAt') or '')
    chosen=sorted(soon,key=lambda g:(done(g),g['kickoff'],str(g['providerId'])))[:ALT_BATCH]
    return sorted(chosen,key=lambda g:(g['kickoff'],str(g['providerId'])))


def alt_coverage(batch, order, finished):
    """Each asked-for game: complete, empty, partial or not-reached.

    The feed returns rows event by event in tip order, so every game seen before the last one
    was read in full; the last one is partial while more pages remained.
    """
    out={}
    for g in batch:
        event=str(g['providerId'])
        if event not in order:
            out[event]='empty' if finished else 'not-reached'
        elif finished or event!=order[-1]:
            out[event]='complete'
        else:
            out[event]='partial'
    return out


def read_alternates(fetch, key, book, ask, reads, deadline, sleep, markets=PRIMARY_MARKETS):
    """Up to `reads` pages of one book's alternate rows for the asked games ({Sharp id: ESPN id}).

    Rows come event by event in tip order, market by market. A read that stops early drops its
    last event-and-market group, which may be cut mid-ladder, so a half-read ladder never stands
    in the store as the newest one. Returns (rows, order, finished, requests, error).
    """
    rows=[];order=[];finished=False;cursor=None;requests=0;error=None
    while ask and requests<reads and time.monotonic()+sharp_odds.GAP<deadline:
        sleep(sharp_odds.GAP);requests+=1
        try:
            payload=fetch('/odds',key,league='nba',market=markets,sportsbook=book,is_live='false',
                          is_main_line='false',event_id=','.join(ask),limit=200,cursor=cursor)
        except (OSError,ValueError,KeyError,TypeError):
            error='alternate-feed-unavailable';break
        data=payload.get('data') or []
        rows.extend(data)
        for r in data:
            event=ask.get(str(r.get('event_id')))
            if event and event not in order:order.append(event)
        page=payload.get('pagination') or {};following=page.get('next_cursor')
        if not page.get('has_more') or not following or following==cursor:
            finished=True;break
        cursor=following
    if rows and not finished:
        tail=(rows[-1].get('event_id'),rows[-1].get('market_type'))
        rows=[r for r in rows if (r.get('event_id'),r.get('market_type'))!=tail]
    return rows,order,finished,requests,error


def fold_alternates(rows, games, rosters, now, anchors):
    """Alternate overs that sit on the main line's own ladder at the same book.

    Same event, roster and identity checks as main lines. Only rungs a ticket could use
    (ALT_PRICES) are kept. Walking away from the main line the over must get likelier below
    it and less likely above it; the first rung out of order ends that side, so a period
    ladder filed under the full-game market cannot pass as a cheap full-game rung.
    anchors: {(eventId, athleteId, stat, book): main quote with line and over}.
    """
    ladders=defaultdict(lambda:defaultdict(set)); meta={}; ignored=defaultdict(int)
    for r in rows:
        try:
            if (r.get('league')!='nba' or r.get('is_live') is not False
                    or r.get('is_active') is not True or r.get('is_player_prop') is not True
                    or r.get('is_main_line') is True
                    or not (r.get('is_alternate_line') is True or r.get('is_main_line') is False)
                    or any(r.get(k) for k in ('is_stale_pregame_price','is_impossible_scoreline'))
                    or MARKETS.get(r.get('market_type')) not in ALT_STATS or r.get('sportsbook') not in BOOKS
                    or not market_periods.full_game(r)
                    or not fresh(r.get('timestamp'),now,.25)):
                raise ValueError('unsupported')
            g,p,t=identify(r,games,rosters,now)
            line=espn_props.number(r['line']); price=espn_props.price(r['odds_american'])
            side=str(r.get('selection_type') or '').lower()
            label=str(r.get('selection') or '').lower()
            if side!='over' or (label in ('over','under') and side!=label):
                raise ValueError('side')
            if line<0 or line%1!=.5 or not ALT_PRICES[0]<=price<=ALT_PRICES[1]:
                raise ValueError('price')
            key=(str(g['providerId']),p['id'],MARKETS[r['market_type']],BOOKS[r['sportsbook']])
            ladders[key][line].add(price)
            meta[key+(line,)]={'league':'NBA','season':g['season'],'eventId':key[0],'athleteId':p['id'],
                               'name':p['name'],'team':str(t['id']),'teamAbbr':t['abbreviation'],
                               'kickoff':g['kickoff'],'stat':key[2],'book':key[3],'line':line,'side':'over',
                               'sourceAt':r['timestamp'],'retrievedAt':boxscores.stamp(now),
                               'source':'https://sharpapi.io','kind':'alternate'}
        except (KeyError,TypeError,ValueError,OverflowError) as error:
            ignored[str(error) if str(error) in ('identity','roster','event','inactive','price','side') else 'unsupported']+=1
    out=[]
    for key,rungs in ladders.items():
        anchor=anchors.get(key)
        if not anchor or type(anchor.get('over')) not in (int,float) or type(anchor.get('line')) not in (int,float):
            ignored['no-main-line']+=len(rungs);continue
        single=[{'line':line,'over':next(iter(prices))} for line,prices in rungs.items() if len(prices)==1]
        kept=sharp_odds.consistent({'line':anchor['line'],'over':anchor['over'],'alternates':single})
        for reason,count in (('conflicting',len(rungs)-len(single)),('off-ladder',len(single)-len(kept))):
            if count:ignored[reason]+=count
        for rung in kept:
            out.append(dict(meta[key+(rung['line'],)],odds=rung['over'],mainLine=anchor['line'],mainOver=anchor['over']))
    return sorted(out,key=lambda r:(r['kickoff'],r['eventId'],r['athleteId'],r['stat'],r['line'])),dict(ignored)


def alt_anchors(root, quotes, now):
    """Main quotes the alternates hang from: this capture's, else the freshest stored today."""
    anchors={}
    folder=Path(root)/'player-quotes'
    for day in sorted({(now-timedelta(days=1)).date(),now.date()}):
        for path in folder.glob(f'*-{day.isoformat()}.jsonl'):
            for row in boxscores.read_store(path):
                if row.get('kind')!='main' or not fresh(row.get('sourceAt'),now,4):continue
                key=main_key(row);prior=anchors.get(key)
                if prior is None or row['retrievedAt']>=prior['retrievedAt']:anchors[key]=row
    anchors.update({main_key(q):q for q in quotes})
    return anchors


def alternates(root=STORE, now=None):
    """The newest stored alternate ladder per (event, athlete, stat, book): {key: [rungs]}.

    A ladder is the rungs of one observation, so a rung the book has since taken down is
    not mixed into a later read.
    """
    now=now or datetime.now(timezone.utc); folder=Path(root)/'alt-quotes'; best={}
    for day in sorted({(now-timedelta(days=d)).date() for d in range(ALT_DAYS)}):
        for path in folder.glob(f'*-{day.isoformat()}.jsonl'):
            for row in boxscores.read_store(path):
                if row.get('kind')!='alternate':continue
                key=main_key(row);prior=best.get(key)
                if prior is None or row['retrievedAt']>prior[0]:
                    best[key]=(row['retrievedAt'],[row])
                elif row['retrievedAt']==prior[0]:
                    prior[1].append(row)
    return {key:sorted(rungs,key=lambda r:r['line']) for key,(_,rungs) in best.items()}


def shop(events, book='fanduel', stats=ALT_STATS, now=None, root=STORE, fetch=None, sleep=time.sleep, key=None):
    """On-demand alternate overs at one book for named games (owner, Dec 1: shop the line).

    At most ALT_READS free reads at the capture's 5.2s pace, asked for by event with the SharpAPI
    ids the last capture saved. Same identity, price and main-ladder checks as the capture; the
    rungs land in the same alt-quotes store, so a ticket is still priced only from the store.
    Rosters and main lines come from the store: nothing else is read.
    """
    now=now or datetime.now(timezone.utc); root=Path(root)
    if book not in BOOKS:raise ValueError(f'book is one of {", ".join(BOOKS)}')
    markets=[m for m,s in MARKETS.items() if s in stats and s in ALT_STATS]
    if not markets:raise ValueError(f'stats are among {", ".join(ALT_STATS)}')
    key=key if key is not None else os.environ.get('SHARP_API') or os.environ.get('SHARP_API_KEY')
    if not key:return {'requests':0,'captured':0,'reason':'NBA prop key unavailable'}
    wanted=list(dict.fromkeys(str(e).removeprefix('NBA-') for e in events))
    slate=json.loads((root/'slate.json').read_text())
    games=[g for g in slate['games'] if g['status']=='scheduled' and g['seasonType']=='regular-season'
           and now<boxscores.instant(g['kickoff'])<=now+timedelta(days=2)]
    chosen=sorted((g for g in games if str(g['providerId']) in wanted),key=lambda g:(g['kickoff'],str(g['providerId'])))
    try:
        saved=json.loads((root/ALT_COVERAGE).read_text())
    except (OSError,ValueError):
        saved={}
    ids={e:(v or {}).get('sharpEventId') for part in ('events','sharpEvents') for e,v in (saved.get(part) or {}).items()
         if isinstance(v,dict)}
    held={e:'not an upcoming NBA game on the stored slate' for e in wanted
          if e not in {str(g['providerId']) for g in chosen}}
    held.update({str(g['providerId']):'no SharpAPI id saved yet; the next capture saves it'
                 for g in chosen if not ids.get(str(g['providerId']))})
    batch=[g for g in chosen if str(g['providerId']) not in held]
    ask={ids[str(g['providerId'])]:str(g['providerId']) for g in batch}
    rosters={}
    for team in {str(t['id']) for g in batch for t in g['teams'].values()}:
        try:
            rosters[team]=json.loads((root/'rosters'/f'{team}.json').read_text())
        except (OSError,ValueError):
            pass
    fetch=fetch or sharp_odds.fetch
    rows,order,finished,requests,error=read_alternates(fetch,key,book,ask,ALT_READS,time.monotonic()+150,sleep,
                                                        ','.join(markets))
    stamp=datetime.now(timezone.utc) if fetch is sharp_odds.fetch else now
    found,ignored=fold_alternates(rows,games,rosters,stamp,alt_anchors(root,[],stamp)) if rows else ([],{})
    captured=nba_capture.append_changed(found,root/'alt-quotes',alt_key,keep_observations=True,daily=True) if found else 0
    status=alt_coverage(batch,order,finished)
    coverage=defaultdict(list)
    for event,state in status.items():coverage[state].append(event)
    if held:coverage['held']=sorted(held)
    result={'book':BOOKS[book],'requests':requests,'alternates':len(found),'alternatesCaptured':captured,
            'coverage':dict(coverage),'held':dict(sorted(held.items())),'ignored':ignored,'retrievedAt':boxscores.stamp(stamp)}
    if ignored.get('no-main-line'):
        result['note']=(f"{ignored['no-main-line']} rungs had no {BOOKS[book]} main line under four hours old "
                        'to hang from; the next capture refreshes the main lines')
    if error:result['error']=error
    return result


def capture(now=None, root=STORE, fetch=None, budget=None, sleep=time.sleep, key=None):
    """At most 16 free Sharp reads, 5.2s apart; six ESPN roster reads on opener.

    Ten main-line reads, two quarter reads and, from Dec 1 (owner), up to four
    DraftKings alternate reads rotated through tonight's games. Per-book cursors
    prevent one book from starving the other. Partial coverage stays partial.
    No Odds API/SGO calls and no changes to football stores.
    """
    now=now or datetime.now(timezone.utc); root=Path(root)
    key=key if key is not None else os.environ.get('SHARP_API') or os.environ.get('SHARP_API_KEY')
    if not key:return {'requests':0,'captured':0,'reason':'NBA prop key unavailable'}
    slate=json.loads((root/'slate.json').read_text())
    if not fresh(slate.get('retrievedAt'),now,24):return {'requests':0,'captured':0,'reason':'NBA schedule stale'}
    games=[g for g in slate['games'] if g['status']=='scheduled' and g['seasonType']=='regular-season'
           and now<boxscores.instant(g['kickoff'])<=now+timedelta(days=2)]
    if not games:return {'requests':0,'captured':0,'reason':'No upcoming NBA games'}
    budget=budget or nba_capture.Budget(requests=30); rosters={}; errors=[]
    (root/'rosters').mkdir(parents=True,exist_ok=True)
    for team,season in sorted({(str(t['id']),g['season']) for g in games for t in g['teams'].values()}):
        path=root/'rosters'/f'{team}.json'
        try:
            previous=json.loads(path.read_text()) if path.exists() else {}
            if previous.get('season')==season and fresh(previous.get('retrievedAt'),now,4):
                rosters[team]=previous;continue
            row=roster(budget(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team}/roster'),team,season,boxscores.stamp(now))
            nba_capture.append_changed([row],root/'roster-history',lambda r:r['team'])
            boxscores.write_json(path,row);rosters[team]=row
        except (OSError,ValueError,KeyError,TypeError):errors.append('roster-unavailable')
    fetch=fetch or sharp_odds.fetch; count=0; rows=[];partial=False;coverage=[]
    deadline=time.monotonic()+150
    # Main props keep the first ten reads (five pages per book). The next two
    # reads are exact-quarter inventory, not thousands of alternates mixed into
    # the main-line pagination. Alternates get their own last four reads.
    # Exact documented market filters prevent unsupported markets/periods from
    # consuming the whole board before later games. Preserve historical runs.
    lanes=[('props',5)] if now<PRIMARY_FIRST_FROM else [
        (PRIMARY_MARKETS,3),(','.join(k for k in MARKETS if k not in PRIMARY_MARKETS.split(',')),2)]
    for market,pages in lanes:
        cursors={b:None for b in BOOKS};done=set();failed=set()
        for _ in range(pages):
            for book in BOOKS:
                if book in done:continue
                if count>=MAIN_READS or time.monotonic()+sharp_odds.GAP>=deadline:break
                sleep(sharp_odds.GAP);count+=1
                try:
                    payload=fetch('/odds',key,league='nba',market=market,sportsbook=book,is_live='false',
                                  is_main_line='true',limit=200,cursor=cursors[book])
                    rows.extend(payload.get('data') or [])
                    page=payload.get('pagination') or {};cursor=page.get('next_cursor')
                    if not page.get('has_more') or not cursor or cursor==cursors[book]:done.add(book)
                    cursors[book]=cursor
                except (OSError,ValueError,KeyError,TypeError):
                    errors.append('prop-feed-unavailable');done.add(book);failed.add(book)
            if len(done)==len(BOOKS):break
        for book in BOOKS:
            complete=book in done and book not in failed
            partial |= not complete
            coverage.append(dict(book=book,market=market,complete=complete))
    quarter_rows=[]; quarter_partial=False
    for book in BOOKS:
        if count>=MAIN_READS+QUARTER_READS or time.monotonic()+sharp_odds.GAP>=deadline:
            quarter_partial=True;break
        sleep(sharp_odds.GAP);count+=1
        try:
            payload=fetch('/odds',key,league='nba',market=nba_quarters.REQUEST_MARKET,sportsbook=book,is_live='false',limit=200)
            quarter_rows.extend(payload.get('data') or [])
            quarter_partial |= bool((payload.get('pagination') or {}).get('has_more'))
        except (OSError,ValueError,KeyError,TypeError):
            errors.append('quarter-feed-unavailable');quarter_partial=True
    # DraftKings alternate overs for tonight's games, asked for by event so one long
    # slate cannot spend every read on its first game. Rows come event by event in tip order.
    try:
        saved=json.loads((root/ALT_COVERAGE).read_text())
        coverage_seen=saved.get('events') or {};ids_seen=saved.get('sharpEvents') or {}
    except (OSError,ValueError,AttributeError):
        coverage_seen={};ids_seen={}
    events=sharp_events(rows,games,now)
    batch=alt_batch(games,events,coverage_seen,now)
    ask={events[str(g['providerId'])]:str(g['providerId']) for g in batch}
    alt_rows,order,finished,alt_requests,alt_error=read_alternates(
        fetch,key,ALT_BOOK,ask,min(ALT_READS,READ_CEILING-count),deadline,sleep)
    count+=alt_requests
    if alt_error:errors.append(alt_error)
    stamp=datetime.now(timezone.utc) if fetch is sharp_odds.fetch else now
    quotes,ignored=fold(rows,games,rosters,stamp)
    captured=nba_capture.append_changed(quotes,root/'player-quotes',lambda r:(r['eventId'],r['athleteId'],r['stat'],r['book']),keep_observations=True,daily=True)
    alt_quotes,alt_ignored=fold_alternates(alt_rows,games,rosters,stamp,alt_anchors(root,quotes,stamp)) if alt_rows else ([],{})
    alt_captured=nba_capture.append_changed(alt_quotes,root/'alt-quotes',alt_key,keep_observations=True,daily=True) if alt_quotes else 0
    read=alt_coverage(batch,order,finished)
    if batch or events:
        upcoming=lambda seen:{e:v for e,v in seen.items() if isinstance(v,dict) and v.get('kickoff')
                              and fresh_future(v['kickoff'],stamp)}
        kept=upcoming(coverage_seen)
        for g in batch:
            event=str(g['providerId']);status=read[event];prior=kept.get(event) or {}
            kept[event]={'kickoff':g['kickoff'],'sharpEventId':events[event],'lastStatus':status,'checkedAt':boxscores.stamp(stamp),
                         'completeAt':boxscores.stamp(stamp) if status in ('complete','empty') else prior.get('completeAt')}
        # Every game's SharpAPI id from this capture, so an on-demand read (nba_alt_shop.py) can ask by event.
        ids=upcoming(ids_seen)
        ids.update({str(g['providerId']):{'kickoff':g['kickoff'],'sharpEventId':events[str(g['providerId'])]}
                    for g in games if str(g['providerId']) in events})
        boxscores.write_json(root/ALT_COVERAGE,{'updatedAt':boxscores.stamp(stamp),'events':dict(sorted(kept.items())),
                                                'sharpEvents':dict(sorted(ids.items()))})
    quarters=nba_quarters.fold(quarter_rows,games,rosters,stamp)
    quarter_captured=nba_capture.append_changed(quarters,root/'quarter-quotes',
        lambda r:(r['eventId'],r['athleteId'],r['quarter'],r['stat'],r['book'],r['line'],r['kind']),keep_observations=True,daily=True)
    recorded=record_forward(stamp,root)
    graded=grade(stamp,root)
    probability = {'admissionReady': False, 'recorded': 0}
    if fetch is sharp_odds.fetch:
        import nba_prop_probability
        try:
            probability = nba_prop_probability.capture(Path(root), stamp)

        except (OSError, ValueError, KeyError, TypeError):
            errors.append('probability-shadow-unavailable')
        try:
            import nba_dispersion_shadow
            probability['volumeExperiment']=nba_dispersion_shadow.capture(Path(root),stamp)
        except (OSError,ValueError,KeyError,TypeError):
            errors.append('volume-experiment-unavailable')
        try:
            import nba_prop_release
            probability['releaseProtocolRecorded'] = nba_prop_release.freeze(Path(root), stamp)
        except (OSError, ValueError, KeyError, TypeError):
            errors.append('prop-release-protocol-unavailable')
    return {'probabilityShadow': probability, 'requests':count,'espnRequests':budget.requests,'captured':captured,'paired':len(quotes),
            'quarterPaired':len(quarters),'quarterCaptured':quarter_captured,'quarterPartial':quarter_partial,
            'partial':partial,'marketCoverage':coverage,'ignored':ignored,'errors':errors,'forwardRecorded':recorded,'forwardGraded':graded,
            'alternateRequests':alt_requests,'alternates':len(alt_quotes),'alternatesCaptured':alt_captured,
            'alternateCoverage':{s:[e for e,v in read.items() if v==s] for s in ('complete','empty','partial','not-reached') if s in read.values()},
            'alternateIgnored':alt_ignored}


def history(boxes, athlete, now):
    out=[]
    for b in nba_roles.available_boxes(boxes, now):
        for p in b.get('players',[]):
            if p['id']==athlete and not p.get('dnp'):
                out.append(dict(p,season=b['season'],date=b['kickoff'],eventId=b['eventId'],source=b.get('source')))
    return out


def forecast(logs, team, season, stat):
    """Freeze a transparent same-team baseline; never silently blend seasons."""
    if logs and logs[-1]['team']!=team:return None,'Changed teams; current-role history needed'
    own=[h for h in logs if h['team']==team]
    selected=season if sum(h['season']==season for h in own)>=5 else season-1
    own=[h for h in own if h['season']==selected]
    eligible=[h for h in own if stat in h['stats'] and 0<h['stats'].get('min',0)<=60
              and all(isinstance(h['stats'][s],(int,float)) and not isinstance(h['stats'][s],bool)
                      and math.isfinite(h['stats'][s]) and h['stats'][s]>=0 for s in (stat,'min'))]
    if len(eligible)<5:return None,'Needs five same-team regular-season appearances'
    recent=eligible[-10:];median=statistics.median(h['stats']['min'] for h in recent)
    # Check the genuinely new role too, even while the baseline still uses last
    # season. No offseason injury boost or old minutes can override a collapse.
    current=[h for h in logs if h['team']==team and h['season']==season and 'min' in h['stats']]
    if len(current)>=2 and statistics.mean(h['stats']['min'] for h in current[-3:])<.7*median:
        return None,'Current-season minutes fell; role needs review'
    if median<12:return None,'Limited minutes; role too thin'
    if len(recent)>=5 and statistics.mean(h['stats']['min'] for h in recent[-3:])<.7*median:
        return None,'Recent minutes fell; role needs review'
    full=[h for h in recent if h['stats']['min']>=.6*median]
    if len(full)<5:return None,'Too few full-role appearances'
    minutes=min(40,statistics.median(h['stats']['min'] for h in full[-5:]))
    rate=sum(h['stats'][stat] for h in full)/sum(h['stats']['min'] for h in full)
    value=minutes*rate
    scaled=sorted(h['stats'][stat]/h['stats']['min']*minutes for h in full)
    return {'value':round(value,1),'minutes':round(minutes,1),'rate':round(rate,4),'model':VERSION,
            'season':selected,'sample':len(full),'historyGames':len(eligible),
            'window':'This season' if selected==season else 'Last season',
            'low':round(scaled[int((len(scaled)-1)*.1)],1),'high':round(scaled[math.ceil((len(scaled)-1)*.9)],1),
            'first':full[0]['date'],'last':full[-1]['date']},None


def hit_rate(logs,stat,line,side,n=None):
    values=[h['stats'][stat] for h in logs if stat in h['stats'] and isinstance(h['stats'][stat],(int,float))
            and math.isfinite(h['stats'][stat]) and h['stats'][stat]>=0]
    values=values[-n:] if n else values
    hits=sum(v>line if side=='over' else v<line for v in values);push=sum(v==line for v in values)
    return {'hits':hits,'games':len(values),'push':push,'values':values}


def display_rows(rows,limit):
    """Fill the visible cap day-first, fairly across games, not tomorrow's gaps."""
    if limit is None:return rows
    buckets={}
    for row in rows:
        key=(eastern_date(boxscores.instant(row['kickoff'])),row['kickoff'],row['eventId'])
        buckets.setdefault(key,[]).append(row)
    selected=[]
    rank={id(row):i for i,row in enumerate(rows)}
    for day in sorted({k[0] for k in buckets}):
        queues=[]
        for key in sorted(buckets):
            if key[0]!=day:continue
            first=[];rest=[];seen=set()
            for row in buckets[key]:
                athlete=row.get('athleteId',row.get('name'))
                (rest if athlete in seen else first).append(row)
                seen.add(athlete)
            # One comparison per reviewed player before duplicate books/stats.
            # This changes visibility only, never selection or value ranking.
            first.sort(key=lambda r:not bool(r.get('roleReview')))
            queues.append(iter(first+rest))
        while queues and len(selected)<limit:
            active=[]
            for queue in queues:
                row=next(queue,None)
                if row is not None:
                    selected.append(row);active.append(queue)
                    if len(selected)>=limit:return sorted(selected,key=lambda r:rank[id(r)])
            queues=active
    return sorted(selected,key=lambda r:rank[id(r)])


def build(now, root=STORE, boxes=None, limit=60, *, _forward_capture=False):
    role_reviews=nba_roles.reviews(Path(root),now)
    root=Path(root)
    def read(path,fallback):
        try:return json.loads(path.read_text())
        except (OSError,ValueError):return fallback
    slate=read(root/'slate.json',{});injury=read(root/'injuries-current.json',{})
    rosters={}      # each team's roster is read once a build, not once for every quote (about 25 seconds a build, Dec 23)
    def roster_of(team):
        if team not in rosters:rosters[team]=read(root/'rosters'/f"{team}.json",{})
        return rosters[team]
    if boxes is None:
        boxes=[r for p in (ROOT/'data/sport-box').glob('nba-*.jsonl') for r in boxscores.read_store(p)]
    quotes = {key: row for key, (_, row) in nba_capture.latest_quotes(root/'player-quotes',
        lambda r: (r['eventId'], r['athleteId'], r['stat'], r['book'])).items()}
    games={str(g['providerId']):g for g in slate.get('games',[]) if g['status']=='scheduled'
           and g['seasonType']=='regular-season' and now<boxscores.instant(g['kickoff'])<=now+timedelta(days=2)}
    import nba_opportunities
    try:
        tracking=nba_opportunities.observations(root,now) if not _forward_capture else {}
    except (OSError,ValueError,KeyError,TypeError):
        tracking={}  # Unavailable supplementary tracking cannot alter frozen forecasts.
    # Each quote only needs its own player's games and the other book at its own line. Walking every box score and
    # every quote again for each row took most of a website build (Dec 23).
    played,same_line={},{}
    for b in nba_roles.available_boxes(boxes,now):
        for athlete in {p.get('id') for p in b.get('players',[])}:played.setdefault(athlete,[]).append(b)
    line_key=lambda r:(r['eventId'],r['athleteId'],r['stat'],r['line'])
    for other in quotes.values():same_line.setdefault(line_key(other),[]).append(other)
    out=[]
    for q in quotes.values():
        if q['eventId'] not in games or not fresh(q.get('sourceAt'),now) or not fresh(q.get('retrievedAt'),now):continue
        g=games[q['eventId']];own=roster_of(q['team'])
        game_rows,team_holds=nba_capture.availability_for_game(injury,g,now)
        holds={r['athleteId']:r['status'] for r in game_rows if nba_capture.player_hold(r.get('status'))}
        p=[p for p in own.get('players',[]) if p['id']==q['athleteId']]
        reason=None
        if not fresh(slate.get('retrievedAt'),now,24):reason='Schedule update needed'
        # This read-only baseline uses the established four-hour research
        # freshness window. The separate official NBA Trial keeps its 60-minute
        # availability gate; research does not change admission or publish odds.
        elif not fresh(injury.get('retrievedAt'),now,4):reason='Availability update needed'
        # A player's own Out/Doubtful listing wins over a team-wide report gap (audit Dec 14): the gap's softer
        # label must never hide an Out player from the hard-hold checks in straights and ticket legs.
        elif q['athleteId'] in holds:reason=f"Availability: {holds[q['athleteId']]}"
        elif q['team'] in nba_capture.player_team_holds(team_holds):reason=team_holds[q['team']]
        elif (not fresh(own.get('retrievedAt'),now,24) or own.get('season')!=q['season'] or own.get('team')!=q['team']
              or len(p)!=1 or not p[0]['active']
              or str(p[0].get('status','')).lower() in ('inactive','suspended','injured-reserve')
              or q['team'] not in {str(t['id']) for t in g['teams'].values()}
              or q['season']!=g['season'] or boxscores.instant(q['kickoff'])!=boxscores.instant(g['kickoff'])):
            reason='Current roster verification needed'
        fair=espn_props.implied(q['over'])/(espn_props.implied(q['over'])+espn_props.implied(q['under']))
        peers=[other for other in same_line[line_key(q)] if other['book']!=q['book'] and fresh(other.get('sourceAt'),now)]
        if any(abs(fair-espn_props.implied(o['over'])/(espn_props.implied(o['over'])+espn_props.implied(o['under'])))>=.15 for o in peers):
            reason='Books disagree sharply at this exact line; price needs review'
        own_games=played.get(q['athleteId'],[])
        logs=history(own_games,q['athleteId'],now)
        current_role, current_hold = nba_roles.current_role(q, own_games, now)
        projection=None
        if not reason:projection,reason=forecast(logs,q['team'],q['season'],q['stat'])
        projection,role_review,role_hold=nba_roles.apply(projection,q,role_reviews.get((q['eventId'],q['athleteId'])),now)
        if not reason and role_hold:
            reason=role_hold;projection=None
        # Only a valid numeric, game-specific review can explain a new rotation.
        # It can never clear an injury/identity/history hold from above.
        reviewed_after_role = (role_review and role_review['kind'] in ('analyst-estimate','reported-minutes')
                               and boxscores.instant(role_review['checkedAt']) >= boxscores.instant(current_role['receivedAt'])) if current_hold else False
        if not reason and current_hold and not reviewed_after_role:
            reason=current_hold;projection=None
        # A much larger current workload can make an old small-minutes under
        # misleading too. Suppress the public comparison until its game-specific
        # minutes review. Preserve the unchanged numerical baseline in private
        # forward captures so this display repair cannot select a new test cohort.
        if (not reason and projection and not _forward_capture and current_role.get('games',0)>=2
                and current_role.get('medianMinutes',0)>projection['minutes']/.7):
            reason='Current-season minutes rose; historical workload needs review';projection=None
        row={k:q[k] for k in ('eventId','athleteId','name','team','teamName','teamAbbr','photo','kickoff','stat','line','book','over','under','sourceAt')}
        if role_review:row['roleReview']=role_review
        row['currentRole']=current_role
        if not _forward_capture:
            own_tracking=dict(own,abbreviation=q.get('teamAbbr'))
            context=nba_opportunities.context(q['athleteId'],q['team'],q['season'],own_tracking,tracking,now)
            wanted={'ast':'passing','reb':'rebounding'}.get(q['stat'])
            row['opportunityContext']=[c for c in context if c['kind']==wanted]
        row['rosterAt']=own.get('retrievedAt')
        row['availabilitySource']=(injury.get('official') or {}).get('source') or injury.get('source')
        row['availabilityReportedAt']=(injury.get('official') or {}).get('reportedAt')
        row['statName']=NAMES[q['stat']];row['projection']=projection;row['hold']=reason
        if projection:
            side='over' if projection['value']>q['line'] else 'under'
            samples=[h for h in logs if h['team']==q['team'] and h['season']==projection['season']]
            row.update(side=side,odds=q[side],gap=round(projection['value']-q['line'],1),
                       last5=hit_rate(samples,q['stat'],q['line'],side,5),
                       last10=hit_rate(samples,q['stat'],q['line'],side,10),
                       seasonHistory=hit_rate(samples,q['stat'],q['line'],side))
            row['why']=f"{projection['minutes']:g} projected minutes × {projection['rate']:g} {NAMES[q['stat']]}/minute from {projection['sample']} full-role games."
            row['caution']='Minutes baseline, not opponent-adjusted. Teammate absences are not redistributed.'
            # Research favorites require direction/history agreement, never a
            # fabricated calibrated chance or a proven-profit claim.
            h=row['last10'];row['favorite']=h['games']>=5 and h['hits']/h['games']>=.6 and abs(row['gap'])>=max(.5,.1*q['line'])
        out.append(row)
    out.sort(key=lambda r:(not r.get('favorite'),
                          -abs(r.get('gap',0))/max(1,(r.get('projection') or {}).get('high',1)-(r.get('projection') or {}).get('low',0)),
                          -r.get('odds',0),r['kickoff'],r['name'],r['stat'],r['book']))
    # Keep complete per-game coverage visible; a large slate is explicitly capped
    # for the lazy page payload rather than silently claiming full feed coverage.
    held={r['athleteId']:r['hold'] for r in out if r.get('hold')}
    return {'rows':display_rows(out,limit),'availableRows':len(out),
            'availabilityAt':injury.get('retrievedAt'),
            'holds':[{'name':next(r['name'] for r in out if r['athleteId']==a),'reason':reason} for a,reason in held.items()],
            'note':'Research baselines, not NBA Best Bets. Up to 60 fresh comparisons, favorites first. Hit rates are at this exact line in the labeled recorded sample; they are not forecast probabilities.'}


def saved(root):
    return [r for p in Path(root).glob('*.jsonl') for r in boxscores.read_store(p)]


def record_forward(now,root=STORE,boxes=None,*,eligible_quotes=None):
    """First verified pregame quote/forecast per player-market-book, immutable."""
    root=Path(root); old={r['id'] for r in saved(root/'player-forecasts')};rows=[]
    for r in build(now,root,boxes,limit=None,_forward_capture=True)['rows']:
        if eligible_quotes is not None and tuple(r[k] for k in ('eventId','athleteId','stat','book','sourceAt')) not in eligible_quotes:
            continue
        if not r.get('projection') or r.get('hold'):continue
        model=r['projection'].get('model',VERSION)
        identity=':'.join((r['eventId'],r['athleteId'],r['stat'],r['book'],model))
        if identity not in old:
            rows.append(dict(r,id=identity,league='NBA',season=r['projection']['season']+int(r['projection']['window']=='Last season'),
                             retrievedAt=boxscores.stamp(now),model=model))
        import nba_minutes_shadow
        variant=nba_minutes_shadow.adjust(r,boxscores.stamp(now))
        if variant:
            shadow_id=':'.join((r['eventId'],r['athleteId'],r['stat'],r['book'],nba_minutes_shadow.VERSION))
            if shadow_id not in old:
                side='over' if variant['value']>r['line'] else 'under'
                shadow=dict(r,id=shadow_id,league='NBA',season=r['projection']['season']+int(r['projection']['window']=='Last season'),
                    retrievedAt=boxscores.stamp(now),model=nba_minutes_shadow.VERSION,
                    projection=variant,side=side,odds=r[side],analysisOnly=True,
                    admissionReady=False,favorite=False,gap=round(variant['value']-r['line'],1),
                    why='Unpromoted observed-current-minutes comparison; no injury redistribution or bet recommendation.')
                for field in ('last5','last10','seasonHistory'):
                    shadow.pop(field,None)  # Saved hit rates belonged to the control's side.
                rows.append(shadow)
    return nba_capture.append_changed(rows,root/'player-forecasts',lambda r:r['id'])


def grade(now,root=STORE,boxes=None):
    """Forward research outcomes only; never writes official NBA/football records."""
    root=Path(root)
    if boxes is None:boxes=saved(ROOT/'data/sport-box')
    finals={str(b['eventId']).removeprefix('NBA-'):b for b in nba_roles.available_boxes(boxes,now)
            if b.get('league')=='NBA'}
    old={r['id']:r for r in saved(root/'player-outcomes')};rows=[]
    for r in saved(root/'player-forecasts'):
        model=r.get('model',VERSION)
        if r['eventId'] not in finals:continue
        final=finals[r['eventId']]
        if (boxscores.instant(r['kickoff'])!=boxscores.instant(final['kickoff'])
            or r['season']!=final.get('season')):continue
        if boxscores.instant(r['retrievedAt'])>=boxscores.instant(final['kickoff']):continue
        people=[p for p in final['players'] if p['id']==r['athleteId'] and p['team']==r['team']]
        if len(people)!=1:continue
        p=people[0];actual=p['stats'].get(r['stat'])
        if p.get('dnp'):result='dnp';actual=None
        elif not isinstance(actual,(int,float)) or not math.isfinite(actual):continue
        else:result='push' if actual==r['line'] else ('hit' if (actual>r['line'])==(r['side']=='over') else 'miss')
        book_decision={}
        import nba_prop_settlement
        if boxscores.instant(r['retrievedAt'])>=nba_prop_settlement.VERIFIED_AT:
            book_decision['bookSettlement']=nba_prop_settlement.evaluate(r,final,now)
        outcome={'id':r['id'],'league':'NBA','season':r['season'],'actual':actual,'result':result,**book_decision,
                     'projection':r['projection']['value'],'line':r['line'],'side':r['side'],
                     'odds':r['odds'],'book':r['book'],'source':final.get('source'),
                     'retrievedAt':boxscores.stamp(now),'forecastAt':r['retrievedAt'],'model':model}
        previous=old.get(r['id'],{})
        if previous and boxscores.instant(previous['retrievedAt'])>now:
            continue  # A replay cannot append an older decision after a correction.
        # Recheck held book decisions and official corrections, without appending
        # the same result again just because another worker observed it later.
        if {k:v for k,v in outcome.items() if k!='retrievedAt'} != {k:v for k,v in previous.items() if k!='retrievedAt'}:
            rows.append(outcome)
    return nba_capture.append_changed(rows,root/'player-outcomes',lambda r:r['id'])


def evaluate(boxes):
    """Walk-forward sanity comparison, not a historical-price/profit backtest."""
    players=defaultdict(list);errors=[];baseline=[]
    for b in sorted({b['eventId']:b for b in boxes}.values(),key=lambda r:r['kickoff']):
        if b.get('seasonType')!=2:continue
        for p in b['players']:
            if p.get('dnp'):continue
            previous=players[p['id']]
            for stat in ('pts','reb','ast','fg3m'):
                if stat not in p['stats']:continue
                forecasted,_=forecast(previous,p['team'],b['season'],stat)
                if not forecasted:continue
                same=[h['stats'][stat] for h in previous if h['team']==p['team'] and h['season']==b['season'] and stat in h['stats']][-5:]
                if len(same)<5:continue
                errors.append(abs(forecasted['value']-p['stats'][stat]));baseline.append(abs(statistics.mean(same)-p['stats'][stat]))
            previous.append(dict(p,season=b['season'],date=b['kickoff']))
    return {'predictions':len(errors),'meanAbsoluteError':round(statistics.mean(errors),3) if errors else None,
            'lastFiveMeanError':round(statistics.mean(baseline),3) if baseline else None,
            'scope':'Walk-forward regular-season box scores; no historical prices, profit or calibrated probabilities.'}
