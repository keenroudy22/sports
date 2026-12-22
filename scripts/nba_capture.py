"""Bounded NBA-only free ESPN collection. Mac owns pregame stores; hosted owns boxes."""
import json
import re
import time
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import boxscores
import espn_props
import hoops_store
import market_lab
import sports_refresh

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'data' / 'nba-capture'
INJURIES = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'


def blocks_availability(status):
    """An explicit Available/Active designation is not an absence designation.

    Probable, questionable, unknown and every absence remain blocked. This does
    not clear a separate minutes restriction, role review or team-model hold.
    """
    if status in (None, ''):
        return False
    return not (isinstance(status, str) and status.strip().casefold() in ('available', 'active'))


# Owner, Dec 16: a player prop is held only by the player's own Out, Doubtful or Questionable listing (and any status
# this reader does not recognise). Probable is a listing that expects him to play. Team models keep
# blocks_availability, where any listing on the roster changes the forecast.
PLAYS = ('available', 'active', 'probable')


def player_hold(status):
    """Whether a player's own listing holds a prop on him: Out, Doubtful, Questionable or unknown, not Probable."""
    if status in (None, ''):
        return False
    return not (isinstance(status, str) and status.strip().casefold() in PLAYS)


# Owner, Dec 16: a team that has not filed its league report yet is a note for player props, not a hold. Its players'
# own ESPN listings still hold through player_hold; any other team hold (a stale or missing report, an unmapped name)
# still holds. Team models keep every team hold.
NOT_FILED = 'Official team report not submitted or not found'


def player_team_holds(holds):
    """The team holds that still hold a player prop or leg: every one except a team that has not filed yet."""
    return {team: reason for team, reason in (holds or {}).items() if reason != NOT_FILED}


class Budget:
    def __init__(self, requests=40, seconds=150, fetch=None, sleep=time.sleep, clock=time.monotonic):
        self.limit, self.deadline = min(requests, 60), clock() + min(seconds, 150)
        self.requests, self.errors = 0, 0
        self.fetch, self.sleep, self.clock = fetch, sleep, clock

    def __call__(self, url):
        return self._request(url, raw=False)

    def raw(self, url):
        return self._request(url, raw=True)

    def report_index(self, url):
        return self._request(url, html=True)

    def _request(self, url, raw=False, html=False):
        if self.requests >= self.limit or self.errors >= 3 or self.clock() >= self.deadline:
            raise TimeoutError('NBA free capture budget exhausted')
        if html:
            allowed=bool(re.fullmatch(r'https://official\.nba\.com/nba-injury-report-\d{4}-\d{2}-season',url))
        elif raw:
            allowed=bool(re.fullmatch(r'https://ak-static\.cms\.nba\.com/referee/injury/Injury-Report_\d{4}-\d{2}-\d{2}_\d{2}_\d{2}(?:AM|PM)\.pdf',url))
        else:
            allowed=url.startswith(('https://site.api.espn.com/', 'https://sports.core.api.espn.com/'))
        if not allowed:
            raise ValueError('NBA capture requires an approved free source')
        self.sleep(.5)
        if self.clock() >= self.deadline:
            raise TimeoutError('NBA capture timebox exhausted')
        self.requests += 1
        try:
            if self.fetch:
                result = self.fetch(url)
            else:
                request=(Request(url,headers={
                    'User-Agent':'Mozilla/5.0 (compatible; KooknResearch/1.0; +https://keenkooks.com/)' if html else 'Mozilla/5.0',
                    'Accept':'text/html,application/xhtml+xml' if html else 'application/pdf',
                    **({'Cache-Control': 'no-cache'} if html else {})}) if html or raw else url)
                # Official PDFs can outlive the normal short JSON deadline.
                # Give the single approved PDF attempt more of the existing
                # capture window, never another request or a larger window.
                request_limit = 45 if raw else 20
                remaining = self.deadline-self.clock()
                if remaining <= 0:
                    raise TimeoutError('NBA capture timebox exhausted')
                with urlopen(request, timeout=min(request_limit, remaining)) as response:
                    if html and response.geturl().removesuffix('/') not in (url, 'https://www.nba.com/players/injury-report'):
                        raise ValueError('Official listing redirected outside its source')
                    result = response.read(1_000_001) if html else response.read(3_000_001) if raw else json.load(response)
            if html:
                if isinstance(result,bytes): result=result.decode('utf-8')
                if not isinstance(result,str) or len(result.encode('utf-8'))>1_000_000:
                    raise ValueError('Official listing is not bounded HTML')
            if raw and (not isinstance(result, bytes) or len(result)>3_000_000 or not result.startswith(b'%PDF-')):
                raise ValueError('Official injury report is not a bounded PDF')
            self.errors = 0
            return result
        except (OSError, ValueError):
            self.errors += 1
            raise


def latest_quotes(root, key):
    """Select the newest observation per market across legacy and dated files."""
    latest = {}
    for path in sorted(root.glob('*.jsonl')):
        for row in boxscores.read_store(path):
            identity = key(row)
            observed = boxscores.instant(row['retrievedAt'])
            prior = latest.get(identity)
            if prior is None or observed >= prior[0]:
                latest[identity] = observed, row
    return latest


def append_changed(rows, root, key, *, keep_observations=False, prefix='nba', daily=False):
    problems = boxscores.verify(root)
    if problems:
        raise ValueError('; '.join(problems))
    if daily and not keep_observations:
        raise ValueError('Dated quote files require observation clocks')
    if not re.fullmatch(r'[a-z][a-z0-9-]*', str(prefix)):
        raise ValueError('Store prefix is invalid')
    latest = latest_quotes(root, key) if keep_observations else {
        key(r): (None, r) for p in root.glob('*.jsonl') for r in boxscores.read_store(p)}
    batches = {}
    for row in rows:
        identity = key(row)
        prior, previous = latest.get(identity, (None, {}))
        observed = boxscores.instant(row['retrievedAt']) if keep_observations else None
        if observed is not None:
            if observed.tzinfo is None:
                raise ValueError('Quote observation needs a timezone')
            if prior and observed < prior:
                continue  # A delayed response must not roll the latest quote backward.
        if (prior is not None and observed > prior) or boxscores.content_hash(row) != boxscores.content_hash(previous):
            suffix = f"-{observed.astimezone(timezone.utc).date()}" if daily else ''
            filename = boxscores.room(root, f"{prefix}-{row['season']}{suffix}").name
            batches.setdefault(filename, []).append(row)
            latest[identity] = observed, row
    for filename, batch in sorted(batches.items()):
        boxscores.append(root / filename, batch)
    if batches:
        boxscores.write_json(root / 'ledger.json', boxscores.ledger(root))
    return sum(map(len, batches.values()))


def injuries(payload, season, retrieved):
    rows = []
    for team in payload.get('injuries', []):
        for injury in team.get('injuries', []):
            athlete = injury.get('athlete') or {}
            ids = {m[1] for link in athlete.get('links', []) if (m := re.search(r'/nba/player/(?:[^/]+/)?_/id/(\d+)(?:/|$)', link.get('href', '')))}
            athlete_id = str(athlete.get('id')) if athlete.get('id') else (next(iter(ids)) if len(ids)==1 else None)
            if not athlete_id or not team.get('id') or not injury.get('status'):
                continue
            rows.append({'league': 'NBA', 'season': season, 'athleteId': athlete_id,
                         'name': athlete.get('displayName'), 'team': str(team['id']),
                         'status': injury['status'], 'date': injury.get('date'),
                         'retrievedAt': retrieved, 'source': INJURIES})
    return rows


def save_availability_snapshot(rows, season, retrieved, root):
    """Keep complete capture-time evidence, including removal from this feed.

    Changed-player history alone cannot reconstruct what the provider reported
    before a game. Absence from this snapshot is not an official clearance.
    """
    snapshot = dict(league='NBA',season=season,retrievedAt=retrieved,source=INJURIES,
        rows=rows,scope='Complete ESPN observation, not an official team submission or medical clearance')
    return append_changed([snapshot],Path(root)/'availability-snapshots',lambda r:r['retrievedAt'])


def availability_for_game(snapshot, game, now, max_hours=4):
    """Do not collapse a back-to-back team's reports across different fixtures."""
    import nba_official_availability as official
    if now<official.START:
        return snapshot.get('rows',[]),{}
    unknown={str(t['id']):'Official NBA availability unavailable' for t in game.get('teams',{}).values()}
    try:
        report=snapshot['official']
        if report.get('archive') or report.get('analysisOnly'):
            return snapshot.get('rows',[]),unknown
        if report.get('state')=='unavailable':
            return snapshot.get('rows',[]),unknown
        age=now-boxscores.instant(report['reportedAt'])
        if not timedelta(0)<=age<=timedelta(hours=max_hours):
            reason=('Official NBA report time is in the future' if age<timedelta(0)
                    else f'Official NBA report is older than {max_hours*60:g} minutes')
            return snapshot.get('rows',[]),dict.fromkeys(unknown,reason)
        expected_source='https://ak-static.cms.nba.com/referee/injury/Injury-Report_'+boxscores.instant(report['reportedAt']).astimezone(official.EASTERN).strftime('%Y-%m-%d_%I_%M%p')+'.pdf'
        if report.get('source')!=expected_source or report.get('season')!=game.get('season'):
            return snapshot.get('rows',[]),unknown
        observed=boxscores.instant(report['retrievedAt'])
        if not boxscores.instant(report['reportedAt'])<=observed<=now:return snapshot.get('rows',[]),unknown
        record=snapshot['gameAvailability'][str(game['providerId'])]
        if boxscores.instant(record['kickoff'])!=boxscores.instant(game['kickoff']):return snapshot.get('rows',[]),unknown
        return record['rows'],record['teamHolds']
    except (KeyError,TypeError,ValueError):
        return snapshot.get('rows',[]),unknown


def step(now=None, root=STORE, budget=None, clock=lambda: datetime.now(timezone.utc), scheduled=False):
    now = now or clock(); budget = budget or Budget()
    root = Path(root); root.mkdir(parents=True, exist_ok=True)
    result = {'captured': 0, 'quotes': 0, 'injuries': 0, 'errors': [], 'requests': 0}
    games = {}
    dates = {sports_refresh.eastern_date(now), sports_refresh.eastern_date(now+timedelta(days=1))}
    # The approved opening slate is fetched daily before launch, within the same bounded budget.
    from datetime import date
    opening = date(2026, 10, 20)
    if sports_refresh.eastern_date(now) <= opening <= sports_refresh.eastern_date(now)+timedelta(days=14):
        dates.add(opening)
    sources = []
    try:
        for day in sorted(dates):
            url = sports_refresh.endpoint('NBA', day)
            games.update({g['id']: g for g in sports_refresh.normalize(budget(url), 'NBA', boxscores.stamp(now), url)})
            sources.append(url)
        stamp = boxscores.stamp(clock())
        boxscores.write_json(root/'slate.json', {'league':'NBA','retrievedAt':stamp,'games':list(games.values()),'sources':sources})
    except (OSError, ValueError, KeyError, TypeError):
        result['errors'].append('schedule-unavailable')
        games = {}  # keep last good snapshot on disk; never capture from a failed partial slate
    try:
        payload = budget(INJURIES)
        if not isinstance(payload.get('injuries'), list):
            raise ValueError('NBA injury coverage unavailable')
        season = (payload.get('season') or {}).get('year') or max((g['season'] for g in games.values()), default=now.year+1)
        stamp = boxscores.stamp(clock())
        rows = injuries(payload, season, stamp)
        expected = sum(len(t.get('injuries', [])) for t in payload['injuries'])
        if len(rows) != expected:
            raise ValueError('NBA injury identities incomplete')
        result['injuries'] = append_changed(rows, root/'injuries', lambda r:(r['athleteId'], r['team']))
        save_availability_snapshot(rows, season, stamp, root)
        snapshot={'retrievedAt':stamp,'season':season,'rows':rows,'source':INJURIES}
        import nba_official_availability as official
        if now>=official.START:
            official_attempt=clock()
            try:
                report=official.capture(budget,list(games.values()),root,official_attempt,clock=clock)
                report.update(league='NBA',season=season)
                if not report.pop('_from_verified_browser_cache',False):
                    append_changed([report],root/'official-availability',lambda r:r['retrievedAt'])
                snapshot.update(official=report,gameAvailability=official.merge(rows,report,list(games.values())))
            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as error:
                snapshot['official']=official.failure(error,official_attempt)
                result['officialAvailability']=snapshot['official']
                result['errors'].append('official-availability-unavailable')
        boxscores.write_json(root/'injuries-current.json', snapshot)
    except (OSError, ValueError, KeyError, TypeError):
        result['errors'].append('injuries-unavailable')
    for game in sorted(games.values(), key=lambda g:g['kickoff']):
        try:
            kickoff = boxscores.instant(game['kickoff'])
            if game['status']!='scheduled' or not game.get('timeConfirmed', True) or not now < kickoff <= now+timedelta(days=14):
                continue
            payload = budget(hoops_store.odds_url('NBA', game['providerId']))
            available = market_lab.books(payload)
            # Oct. 11 owner rule: NBA is a free ESPN/DraftKings lane. Do not
            # imply FanDuel coverage or spend prop credits that this feed does not provide.
            for book in ('DraftKings',):
                if book not in available:
                    continue
                snapshot = market_lab.snapshot(available[book])
                retrieved = clock()
                if retrieved >= kickoff:
                    break
                row = {'league':'NBA','season':game['season'],'eventId':game['providerId'],
                       'kickoff':game['kickoff'],'seasonType':game['seasonType'],'book':book,
                       'current':snapshot,'retrievedAt':boxscores.stamp(retrieved),
                       'source':hoops_store.odds_url('NBA',game['providerId'])}
                result['quotes'] += append_changed([row],root/'quotes',lambda r:(r['eventId'],r['book']),keep_observations=True)
        except (OSError, ValueError, KeyError, TypeError):
            result['errors'].append('quote-unavailable')
            if budget.errors >=3 or budget.requests>=budget.limit:
                break
    result['props'] = {'boards': 0, 'captured': 0, 'errors': 0, 'late': 0,
                       'orderContradictions': 0, 'requests': 0, 'reason': 'NBA free feed has no player props'}
    result['captured'] = 0
    result['requests'] = budget.requests
    result['retrievedAt'] = boxscores.stamp(clock())
    # Real scheduled-slot evidence, never backfilled from fixtures or another date.
    append_changed([{'league':'NBA','season':now.year+1,'slot':boxscores.stamp(now), 'scheduled':bool(scheduled),
                     'requests':budget.requests,'quotes':result['quotes'],'props':result['props'],
                     'errors':result['errors'],'retrievedAt':result['retrievedAt']}],root/'observations',lambda r:r['slot'])
    return result


def main():
    """A capture asked for by hand. It writes the same tracked files as a desk run, so it takes the same lock and
    saves what it wrote: an unlocked capture on Dec 3 left the checkout dirty and stopped a release at its last step."""
    import run
    with run.Lock(run.CONF/'run.lock', wait=run.RUN_LOCK_WAIT):
        run.sync()
        result = step()
        result['commit'] = run.commit_log(datetime.now(timezone.utc), paths=('data/nba-capture/',))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
