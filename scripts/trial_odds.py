"""Private paper trial: DraftKings and FanDuel pre-match prices for the NHL, the Premier League and college basketball.

Owner, December 18: capture real prices, log private picks, grade them against results and the closing price,
publish nothing. After about 50 graded plays in a sport the owner decides whether it goes public. Owner, December 22:
men's college basketball (CBB) player props join the trial ("build the CBB player props but lets do testing").

Everything this writes lives OUTSIDE the repository, in ~/.config/keenroudy/trials/<league>/ (override with
KEENROUDY_TRIALS_DIR), so nothing reaches site/, data/ or the hosted build. Each league keeps one append-only
JSONL file per UTC day of capture. A quote is one book's main number for one selection; a row is appended only
when that quote is new or its line or price changed, with the retrieval time. status.json beside the files keeps
the line and price each quote last had in a COMPLETE read (and when a complete read no longer listed it), so a
pick or a closing price can say whether the quote was still current.

Requests (SharpAPI free tier, the same feed as scripts/sharp_odds.py): per league one event list and the main
game lines for the whole league (a few pages), then one page of main-line player props per game, soonest start
first, at most RUN_REQUESTS a run and GAP seconds apart (under twelve a minute; scripts/quota.py also counts every
real request). The key comes from SHARP_API or SHARP_API_KEY, goes in a header and is never written or printed.

College basketball has 50 to 100 games a day, so it is a capped league ('propGames'): it reads no game lines (college
sides are paused), runs only after the NHL and Premier League props are read, and reads the props of at most
propGames games a run, from whatever budget those leagues left. The games it reads rotate: never-read games first,
then the ones read longest ago, soonest start breaking ties, so later runs reach the rest of the slate. Worst case a
run spends 1 event list + propGames x PROP_PAGES = 17 requests on it, never more than the 40 the run is allowed.

Usage:
  python scripts/trial_odds.py              capture games starting within 36 hours
  python scripts/trial_odds.py --probe      list the market types each book offers for the next game, write nothing
  python scripts/trial_odds.py --probe --league cbb    the same for one league only
  python scripts/trial_odds.py --cron       what launchd runs: capture, except the overnight slot, which grades picks
Stdlib only.
"""
import argparse
import itertools
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = Path.home() / '.config' / 'keenroudy' / 'trials'
ENV_DIR = 'KEENROUDY_TRIALS_DIR'
BOOKS = ('draftkings', 'fanduel')
WINDOW = timedelta(hours=36)
RUN_REQUESTS = 40
GAP = 5.2                    # seconds between requests: under twelve a minute
PAGE = 200
LINE_PAGES = 4               # pages of league-wide game lines per league
PROP_PAGES = 2               # pages of main-line props per game

# Market types the probe of 2026-12-18 found at both books (full game only; period markets are left out).
LEAGUES = {
    'nhl': {'code': 'nhl', 'espn': 'hockey/nhl',
            'lines': ('moneyline', 'moneyline_3-way', 'puck_line', 'total_goals'),
            'props': ('player_shots_on_goal', 'player_points', 'player_saves')},
    'epl': {'code': 'epl', 'espn': 'soccer/eng.1',
            'lines': ('moneyline', 'total_goals', 'both_teams_to_score', 'asian_handicap', 'draw_no_bet', 'double_chance'),
            'props': ('player_shots', 'player_shots_on_target')},
    # Men's college basketball. SharpAPI's league id is 'ncaab' (docs.sharpapi.io/api-reference/leagues, read
    # 2026-12-22). The prop market types are the ones the NBA capture reads from the same feed
    # (scripts/nba_player_props.py); a type a book does not offer simply returns no rows.
    'cbb': {'code': 'ncaab', 'espn': 'basketball/mens-college-basketball', 'espnQuery': '&groups=50&limit=1000',
            'lines': (),
            'props': ('player_points', 'player_rebounds', 'player_assists', 'player_made_threes',
                      'player_points_+_rebounds_+_assists', 'player_points_+_rebounds', 'player_points_+_assists',
                      'player_rebounds_+_assists'),
            'propGames': 8, 'window': timedelta(hours=18)},
}


class OutOfRequests(Exception):
    pass


def trials_dir(env=None):
    """The private folder. Refuses any folder inside the repository, which the hosted build could publish."""
    env = os.environ if env is None else env
    path = Path(env.get(ENV_DIR) or DEFAULT_DIR).expanduser().resolve()
    repo = ROOT.resolve()
    if path == repo or repo in path.parents:
        raise SystemExit(f'trial store must live outside the repository, not {path}')
    return path


def parse_time(value):
    text = str(value).strip().replace('Z', '+00:00')
    if len(text) >= 16 and text[13] == ':' and (len(text) == 16 or text[16] in '+-'):
        text = text[:16] + ':00' + text[16:]          # "2026-12-18T18:00Z" has no seconds
    if '.' in text:                                    # nine fractional digits are more than Python reads
        head, _, rest = text.partition('.')
        digits = ''.join(itertools.takewhile(str.isdigit, rest))   # the fraction only, never the offset after it
        text = head + '.' + digits[:6] + rest[len(digits):]
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def stamp(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def identity(row):
    """One quote: a game, a book, a market, a side and, for a prop, the player. The line is part of the price."""
    return row['gameId'], row['book'], row['market'], row['side'], row.get('player') or ''


def quote_key(row):
    return json.dumps(list(identity(row)))


def read_rows(league_dir):
    rows = []
    for path in sorted(Path(league_dir).glob('20*.jsonl')):
        for text in path.read_text(encoding='utf-8').splitlines():
            if text.strip():
                rows.append(json.loads(text))
    return rows


def latest_quotes(rows, before=None):
    """identity -> the last stored row, optionally only rows retrieved at or before a moment."""
    out = {}
    for row in sorted(rows, key=lambda r: r['retrievedAt']):
        if before is not None and parse_time(row['retrievedAt']) > before:
            continue
        out[identity(row)] = row
    return out


def append_rows(league_dir, rows, now):
    if not rows:
        return
    league_dir.mkdir(parents=True, exist_ok=True)
    path = league_dir / f"{now.astimezone(timezone.utc):%Y-%m-%d}.jsonl"
    with path.open('a', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + '\n')
        handle.flush()
        os.fsync(handle.fileno())


def changed(rows, known):
    """The rows whose line or price differs from the last stored one for the same quote."""
    out = []
    for row in rows:
        last = known.get(identity(row))
        if last is None or last.get('line') != row.get('line') or last.get('odds') != row.get('odds'):
            out.append(row)
            known[identity(row)] = row
    return out


def pricing_cents(odds):
    return odds + 100 if odds < 0 else odds - 100


def quotes_from(feed_rows, games, wanted, league, now):
    """Feed rows -> stored quote rows: main lines, pre-match, the two books, wanted markets, games in the window.

    The feed has twice marked two rungs of one ladder as main; the one nearest even money stands."""
    best = {}
    for r in feed_rows:
        game = games.get(r.get('event_id'))
        book = str(r.get('sportsbook') or '').lower()
        market = r.get('market_type')
        odds = r.get('odds_american')
        side = str(r.get('selection_type') or '').lower()
        if not game or book not in BOOKS or market not in wanted or r.get('is_live') or r.get('is_main_line') is False:
            continue
        if not isinstance(odds, (int, float)) or isinstance(odds, bool) or not side:
            continue
        fetched = r.get('_fetchedAt') or now
        if fetched >= parse_time(game['start']):
            continue                                   # read at or after the start: not a pre-match price
        line = r.get('line')
        row = {'retrievedAt': stamp(fetched), 'league': league, 'gameId': game['id'], 'start': game['start'],
               'home': game['home'], 'away': game['away'], 'book': book, 'market': market, 'side': side,
               'selection': r.get('selection'), 'player': r.get('player_name') or None,
               'line': line if isinstance(line, (int, float)) and not isinstance(line, bool) else None,
               'odds': int(odds)}
        key = identity(row)
        if key not in best or abs(pricing_cents(row['odds'])) < abs(pricing_cents(best[key]['odds'])):
            best[key] = row
    return sorted(best.values(), key=lambda q: identity(q))


class Budget:
    """Every request goes through here: at most `left` of them, GAP seconds apart."""

    def __init__(self, fetch, key, left, sleep=time.sleep, gap=GAP, clock=None):
        self.fetch, self.key, self.left, self.sleep, self.gap = fetch, key, left, sleep, gap
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.sent = 0
        self.last_at = None

    def get(self, path, **params):
        if self.left <= 0:
            raise OutOfRequests()
        if self.sent:
            self.sleep(self.gap)
        self.left -= 1
        self.sent += 1
        payload = self.fetch(path, self.key, **params)
        self.last_at = self.clock()                    # when this response arrived
        return payload


def paged(budget, max_pages, **params):
    """Rows from /odds, each carrying the time its page arrived; returns (rows, complete)."""
    rows, cursor = [], None
    for _ in range(max_pages):
        payload = budget.get('/odds', sportsbook=','.join(BOOKS), is_live='false', is_main_line='true',
                             limit=PAGE, cursor=cursor, **params)
        rows.extend(dict(r, _fetchedAt=budget.last_at) for r in payload.get('data') or [])
        page = payload.get('pagination') or {}
        cursor = page.get('next_cursor')
        if not page.get('has_more') or not cursor:
            return rows, True
    return rows, False


def window_games(listing, now, window=WINDOW):
    games = {}
    for event in listing:
        start = event.get('start_time') or event.get('event_start_time')
        if not event.get('id') or not start:
            continue
        try:
            when = parse_time(start)
        except ValueError:
            continue
        if now < when <= now + window:
            games[event['id']] = {'id': event['id'], 'start': stamp(when),
                                  'home': event.get('home_team'), 'away': event.get('away_team')}
    return games


def load_status(league_dir):
    try:
        return json.loads((league_dir / 'status.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_status(league_dir, status):
    league_dir.mkdir(parents=True, exist_ok=True)
    tmp = league_dir / 'status.json.tmp'
    tmp.write_text(json.dumps(status, indent=1, sort_keys=True), encoding='utf-8')
    tmp.replace(league_dir / 'status.json')


def confirm(status, quotes, in_scope, at):
    """After a COMPLETE read: each quote seen is confirmed at its line and price as of its fetch; a stored quote in
    the read's scope that did not appear is marked missing, so it is no longer current. Partial reads confirm nothing."""
    book = status.setdefault('quotes', {})
    seen = set()
    for q in quotes:
        key = quote_key(q)
        seen.add(key)
        book[key] = {'start': q['start'], 'line': q.get('line'), 'odds': q['odds'], 'confirmedAt': q['retrievedAt']}
    for key, entry in book.items():
        if key not in seen and 'missingAt' not in entry and in_scope(json.loads(key)):
            entry['missingAt'] = stamp(at)


def confirmation(status, row):
    """The stored confirmation of one quote, or None."""
    return (status.get('quotes') or {}).get(quote_key(row))


def rotation(games, reads, cap):
    """The games a capped league reads this run: never read first, then read longest ago, soonest start first."""
    return sorted(games, key=lambda g: (reads.get(g, ''), games[g]['start'], g))[:cap]


def capture(now, key, fetch, sleep=time.sleep, root=None, log=print, requests=RUN_REQUESTS, leagues=LEAGUES, clock=None):
    """One run over every league. Returns the number of rows appended. clock() stamps each response (default: now).

    Uncapped leagues (NHL, EPL) go first, exactly as before; a capped league ('propGames', CBB) reads its event list
    and its rotated games only after their props, so it can never take their requests."""
    root = trials_dir() if root is None else Path(root)
    budget = Budget(fetch, key, requests, sleep=sleep, clock=clock)
    written = 0

    def prepare(league, spec):
        nonlocal written
        league_dir = root / league
        window = spec.get('window', WINDOW)
        payload = budget.get('/events', league=spec['code'], sportsbook=','.join(BOOKS), status='upcoming', limit=PAGE)
        games = window_games(payload.get('data') or [], now, window)
        status = load_status(league_dir)
        # Keep confirmations for three days after a start: grading reads them for the closing price.
        status.pop('reads', None)
        status['quotes'] = {k: v for k, v in (status.get('quotes') or {}).items()
                            if parse_time(v.get('start') or stamp(now)) > now - timedelta(days=3)}
        known = latest_quotes(read_rows(league_dir))
        plan = (league, spec, league_dir, games, status, known)
        if not games:
            log(f'trial {league}: no game inside {int(window.total_seconds() // 3600)} hours')
            save_status(league_dir, status)
            return plan
        if not spec['lines']:
            save_status(league_dir, status)
            log(f'trial {league}: {len(games)} games (props only)')
            return plan
        rows, complete = paged(budget, LINE_PAGES, league=spec['code'], market=','.join(spec['lines']))
        quotes = quotes_from(rows, games, spec['lines'], league, now)
        fresh = changed(quotes, known)
        append_rows(league_dir, fresh, now)
        written += len(fresh)
        if complete:
            lines = set(spec['lines'])
            confirm(status, quotes, lambda k: k[0] in games and k[2] in lines
                    and budget.last_at < parse_time(games[k[0]]['start']), budget.last_at)
        save_status(league_dir, status)
        log(f'trial {league}: {len(games)} games, {len(quotes)} game-line quotes, {len(fresh)} new or moved'
            + ('' if complete else ' (line pages cut short)'))
        return plan

    def props(plan, gid):
        nonlocal written
        league, spec, league_dir, games, status, known = plan
        rows, complete = paged(budget, PROP_PAGES, league=spec['code'], market=','.join(spec['props']), event_id=gid)
        if not complete:
            log(f'trial {league}: {gid} props cut short; kept what was read')
        quotes = quotes_from(rows, games, spec['props'], league, now)
        fresh = changed(quotes, known)
        append_rows(league_dir, fresh, now)
        written += len(fresh)
        if complete and budget.last_at < parse_time(games[gid]['start']):
            wanted = set(spec['props'])
            confirm(status, quotes, lambda k: k[0] == gid and k[2] in wanted, budget.last_at)
        save_status(league_dir, status)
        return len(quotes)

    try:
        plans = [prepare(league, spec) for league, spec in leagues.items() if not spec.get('propGames')]
        # Props one game at a time, soonest start first across the uncapped leagues.
        queue = sorted(((g['start'], plan[0], gid) for plan in plans for gid, g in plan[3].items()))
        by_league = {p[0]: p for p in plans}
        for _, league, gid in queue:
            props(by_league[league], gid)
        for league, spec in leagues.items():
            if not spec.get('propGames'):
                continue
            plan = prepare(league, spec)
            league_dir, games, status = plan[2], plan[3], plan[4]
            reads = {g: t for g, t in (status.get('propReads') or {}).items() if g in games}
            status['propReads'] = reads
            chosen = rotation(games, reads, spec['propGames'])
            if chosen:
                log(f'trial {league}: props for {len(chosen)} of {len(games)} games this run')
            for gid in chosen:
                count = props(plan, gid)
                reads[gid] = stamp(budget.last_at or now)
                save_status(league_dir, status)
                if not count:
                    log(f'trial {league}: {gid} has no player props listed yet')
    except OutOfRequests:
        log(f'trial: request budget of {requests} used; the rest waits for the next run')
    except Exception as error:      # the key never reaches the log
        log(f'trial: request failed ({type(error).__name__}); {written} rows kept')
    log(f'trial: {budget.sent} requests, {written} rows appended')
    return written


def probe(now, key, fetch, sleep=time.sleep, log=print, requests=RUN_REQUESTS, max_pages=14, leagues=LEAGUES):
    """The market types each book lists for the next game in each league. Writes nothing."""
    budget = Budget(fetch, key, requests, sleep=sleep)
    found = {}
    try:
        for league, spec in leagues.items():
            payload = budget.get('/events', league=spec['code'], sportsbook=','.join(BOOKS), status='upcoming', limit=PAGE)
            games = window_games(payload.get('data') or [], now, spec.get('window', WINDOW))
            if not games:
                log(f'probe {league}: no game inside the window')
                continue
            gid = min(games, key=lambda g: games[g]['start'])
            types, cursor = {}, None
            for _ in range(max_pages):
                page = budget.get('/odds', league=spec['code'], sportsbook=','.join(BOOKS), is_live='false',
                                  event_id=gid, limit=PAGE, cursor=cursor)
                for r in page.get('data') or []:
                    types.setdefault(r.get('market_type'), set()).add(r.get('sportsbook'))
                info = page.get('pagination') or {}
                cursor = info.get('next_cursor')
                if not info.get('has_more') or not cursor:
                    break
            found[league] = {t: sorted(b) for t, b in types.items()}
            log(f'probe {league}: {gid}')
            for t in sorted(found[league]):
                log(f'  {t}: {", ".join(found[league][t])}')
    except OutOfRequests:
        log('probe: request budget used')
    return found


def api_key():
    return os.environ.get('SHARP_API') or os.environ.get('SHARP_API_KEY')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--probe', action='store_true')
    parser.add_argument('--league', choices=sorted(LEAGUES), help='with --probe: only this league')
    parser.add_argument('--cron', action='store_true', help='capture, or grade in the overnight slot (2-4 AM local)')
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    if args.cron and 2 <= datetime.now().astimezone().hour < 5:
        import trial_picks
        return trial_picks.main(['grade'])
    key = api_key()
    if not key:
        print('trial: no SHARP_API key set; nothing captured')
        return 0
    import sharp_odds
    if args.probe:
        probe(now, key, sharp_odds.fetch, leagues={args.league: LEAGUES[args.league]} if args.league else LEAGUES)
        return 0
    capture(now, key, sharp_odds.fetch)
    return 0


if __name__ == '__main__':
    sys.exit(main())
