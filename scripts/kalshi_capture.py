"""Kalshi player-prop and game-line ladders, captured as a free third price reference.

Kalshi lists binary "T+" contracts (for example "Isaiah Williams: 60+ receiving yards"), so
one player's markets form a ladder of thresholds rather than one over/under line. Next to the
DraftKings and FanDuel quotes, that ladder is a reference for a fair probability. It is not a
bettable book: Kalshi carries its own trading fee and bid/ask spread, settles a player who is
active but never plays at a "fair price" rather than voiding, and the desk never trades on it.

Source: the public, keyless market listing
  GET https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=S&status=open&limit=1000
paged with `cursor`. One call of capture() makes at most MAX_REQUESTS reads, at least one second
apart, with a generic User-Agent and no owner details. A series whose pages were not all read is
left out of that capture rather than stored as a partial ladder.

Formats verified live on 2026-11-29 (every observed market matched them):
  event  KXNFLRECYDS-26NOV29NYJMIA      series, Eastern game date, Kalshi away code + home code
  player KXNFLRECYDS-26NOV29NYJMIA-NYJIWILLIAMS18-60
         "Isaiah Williams: 60+ receiving yards", floor_strike 59.5, strike_type "greater"
         (the player code begins with the player's Kalshi team code)
  spread KXNFLSPREAD-26DEC03KCLAR-LAR8  "Los Angeles R wins by over 7.5 points?", floor_strike 7.5
  total  KXNFLTOTAL-26DEC03KCLAR-66     "Full Game: over 65.5 points scored?", floor_strike 65.5
For every kind the ticker's last number N means "at least N" and floor_strike is N - 0.5.
The listing accepts limit=1000 (verified: a 1,000-row page with a continuation cursor).

Each pregame game gets one record per capture, appended to the private <conf>/kalshi/<league>-<season>.jsonl
only when its content changed, and frozen by its ledger.json, exactly as data/prop-odds:

  {league, gameId, season, kickoff, retrievedAt, source: "kalshi", sourceUrl, kalshiEvent,
   series: [series read completely in this capture],
   players: {Kalshi name: {athleteId (or null), team, code}},
   markets: {stat: {Kalshi name | team | "game": [{threshold, yesBid, yesAsk, yesBidSize,
                                                     yesAskSize, volume, openInterest}]}},
   hash}

Stat keys follow the desk: NFL rec, recYds, rushYds, passYds; NBA pts, reb, ast, fg3m; game
lines spread (keyed by our team abbreviation: that team wins by at least `threshold`) and
total (keyed "game": combined points at least `threshold`). Prices are Kalshi's own dollar
quotes (0 to 1); nothing is computed, filled in or carried forward. A name is mapped to our
athlete ID only when exactly one rostered player on the indicated team matches it.

fair_over()/fair_under() read a stored record. Nothing here is wired into the scheduled desk.

Usage: python3 scripts/kalshi_capture.py [--dry-run]
Stdlib only.
"""
import argparse
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
# Raw Kalshi quotes stay in the private desk folder, not the public repository,
# until their terms are reviewed in docs/SOURCE-RIGHTS.md. Only derived fair
# chances may inform public copy.
STORE = Path(os.environ.get('KEENROUDY_CONF', str(Path.home() / '.config' / 'keenroudy'))) / 'kalshi'
NFL_SLATE = ROOT / 'site' / 'data' / 'slate.json'
NBA_SLATE = ROOT / 'data' / 'nba-capture' / 'slate.json'
NBA_ROSTERS = ROOT / 'data' / 'nba-capture' / 'rosters'
NFL_DEPTH = ROOT / 'site' / 'data' / 'depth-charts.json'
API = 'https://api.elections.kalshi.com/trade-api/v2/markets'
USER_AGENT = 'Mozilla/5.0 (compatible; price-reference/1.0)'
MAX_REQUESTS = 20                 # per capture() call
INTERVAL = 1.0                    # seconds between request starts
PAGE_LIMIT = 1000                 # verified maximum page size
MAX_PAGES = 4                     # per series per call
MAX_BYTES = 20_000_000
MAX_ERRORS = 3
USABLE_SPREAD = Decimal('0.06')   # fair_over uses a rung only when ask - bid is at most this
MAX_VIOLATION = 0.06              # a ladder contradicting itself by more than this is refused

# series -> (league, stat key, the title's stat words). Player series first: they share the budget.
SERIES = {
    'KXNFLREC': ('NFL', 'rec', 'receptions'),
    'KXNFLRECYDS': ('NFL', 'recYds', 'receiving yards'),
    'KXNFLRSHYDS': ('NFL', 'rushYds', 'rushing yards'),
    'KXNFLPASSYDS': ('NFL', 'passYds', 'passing yards'),
    'KXNBAPTS': ('NBA', 'pts', 'points'),
    'KXNBAREB': ('NBA', 'reb', 'rebounds'),
    'KXNBAAST': ('NBA', 'ast', 'assists'),
    'KXNBA3PT': ('NBA', 'fg3m', 'threes'),
    'KXNFLSPREAD': ('NFL', 'spread', None),
    'KXNFLTOTAL': ('NFL', 'total', None),
    'KXNBASPREAD': ('NBA', 'spread', None),
    'KXNBATOTAL': ('NBA', 'total', None),
}
GAME_LINES = ('spread', 'total')
# Our (ESPN) abbreviation -> other codes Kalshi may use. Observed on 2026-11-29: JAC, WAS (NFL);
# SAS, GSW, UTA, NYK, NOP (NBA). LA (NFL Rams) and WAS (NBA) are unobserved alternates. A code
# only matches when away + home spell the event exactly on the game's Eastern date.
KALSHI_CODES = {
    'NFL': {'JAX': ('JAC',), 'WSH': ('WAS',), 'LAR': ('LA',)},
    'NBA': {'SA': ('SAS',), 'GS': ('GSW',), 'UTAH': ('UTA',), 'NY': ('NYK',), 'NO': ('NOP',),
            'WSH': ('WAS',)},
}
MONTHS = {m: i for i, m in enumerate(('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG',
                                      'SEP', 'OCT', 'NOV', 'DEC'), 1)}
EVENT = re.compile(r'(?P<series>[A-Z0-9]+)-(?P<yy>\d{2})(?P<mon>[A-Z]{3})(?P<dd>\d{2})(?P<teams>[A-Z]+)')
PLAYER_TITLE = re.compile(r'(?P<name>.+?): (?P<n>\d+)\+ (?P<words>[a-z ]+)')
SUFFIXES = ('jr', 'sr', 'ii', 'iii', 'iv', 'v')


class BudgetExhausted(Exception):
    pass


class RateLimited(Exception):
    pass


def http_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise RateLimited('HTTP 429') from None
        raise
    if len(body) > MAX_BYTES:
        raise ValueError('Kalshi listing larger than expected')
    return json.loads(body)


class Budget:
    """At most `limit` reads of the one approved listing, `interval` seconds apart."""

    def __init__(self, limit=MAX_REQUESTS, interval=INTERVAL, fetch=None, sleep=time.sleep, clock=time.monotonic):
        self.limit, self.interval = min(int(limit), MAX_REQUESTS), interval
        self.fetch, self.sleep, self.clock = fetch or http_json, sleep, clock
        self.requests, self.last = 0, None

    def __call__(self, params):
        if self.requests >= self.limit:
            raise BudgetExhausted('Kalshi request budget spent')
        url = API + '?' + urllib.parse.urlencode(params)
        if self.last is not None:
            wait = self.last + self.interval - self.clock()
            if wait > 0:
                self.sleep(wait)
        self.requests += 1
        self.last = self.clock()
        payload = self.fetch(url)
        if not isinstance(payload, dict) or not isinstance(payload.get('markets'), list):
            raise ValueError('Kalshi listing without a markets list')
        return payload


def read_series(budget, series, log=print):
    """series -> markets for every series whose pages were all read; plus what happened to each.

    First pages go round-robin before any continuation so one long series cannot starve the rest.
    """
    rows, cursors, outcome = {s: [] for s in series}, {s: None for s in series}, {}
    pages, pending, errors = Counter(), list(series), 0
    while pending:
        for name in list(pending):
            params = {'series_ticker': name, 'status': 'open', 'limit': PAGE_LIMIT}
            if cursors[name]:
                params['cursor'] = cursors[name]
            try:
                payload = budget(params)
            except (BudgetExhausted, RateLimited) as error:
                for left in pending:
                    outcome[left] = 'partial' if pages[left] else 'unread'
                log(f'kalshi: stopped ({error}); {", ".join(pending)} left out')
                return {s: rows[s] for s, state in outcome.items() if state == 'complete'}, outcome
            except (OSError, ValueError) as error:
                errors += 1
                outcome[name] = 'failed'
                pending.remove(name)
                code = getattr(error, 'code', None)
                log(f'kalshi: {name} failed ({type(error).__name__}{f" HTTP {code}" if code else ""})')
                if errors >= MAX_ERRORS:
                    for left in pending:
                        outcome[left] = 'partial' if pages[left] else 'unread'
                    log('kalshi: too many errors; stopping')
                    return {s: rows[s] for s, state in outcome.items() if state == 'complete'}, outcome
                continue
            pages[name] += 1
            rows[name] += payload['markets']
            cursors[name] = payload.get('cursor') or None
            if not cursors[name]:
                outcome[name] = 'complete'
                pending.remove(name)
            elif pages[name] >= MAX_PAGES:
                outcome[name] = 'partial'
                pending.remove(name)
    return {s: rows[s] for s, state in outcome.items() if state == 'complete'}, outcome


# ---------------------------------------------------------------- parsing

def price(value):
    """A Kalshi dollar string ("0.0500") as a number from 0 to 1, or None."""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return float(number) if number.is_finite() and 0 <= number <= 1 else None


def size(value):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return float(number) if number.is_finite() and number >= 0 else None


def quote(market, threshold):
    rung = {'threshold': threshold,
            'yesBid': price(market.get('yes_bid_dollars')), 'yesAsk': price(market.get('yes_ask_dollars')),
            'yesBidSize': size(market.get('yes_bid_size_fp')), 'yesAskSize': size(market.get('yes_ask_size_fp')),
            'volume': size(market.get('volume_fp')), 'openInterest': size(market.get('open_interest_fp'))}
    if any(v is None for v in rung.values()):
        raise ValueError('price')
    return rung


def event_parts(event_ticker, series):
    """(Eastern game date, team block) from an event ticker of the expected series."""
    match = EVENT.fullmatch(str(event_ticker or ''))
    if not match or match['series'] != series or match['mon'] not in MONTHS:
        raise ValueError('ticker')
    try:
        day = date(2000 + int(match['yy']), MONTHS[match['mon']], int(match['dd']))
    except ValueError:
        raise ValueError('ticker') from None
    return day, match['teams']


def parse_market(market, series):
    """One listed market as {kind, stat, event, day, teams, code, name, threshold, rung}; ValueError(reason)."""
    league, stat, words = SERIES[series]
    if market.get('market_type') != 'binary' or market.get('strike_type') != 'greater':
        raise ValueError('shape')
    if market.get('status') != 'active':
        raise ValueError('status')
    event = str(market.get('event_ticker') or '')
    day, teams = event_parts(event, series)
    ticker = str(market.get('ticker') or '')
    if not ticker.startswith(event + '-'):
        raise ValueError('ticker')
    tail = ticker[len(event) + 1:]
    title = str(market.get('title') or '')
    if stat in GAME_LINES:
        found = re.fullmatch(r'(?P<code>[A-Z]+)(?P<n>\d+)' if stat == 'spread' else r'(?P<n>\d+)', tail)
        if not found:
            raise ValueError('ticker')
        threshold, code, name = int(found['n']), found.groupdict().get('code'), None
        wording = 'wins by over' if stat == 'spread' else 'over'
        line = f'{threshold - 0.5:g}'
        if f'{wording} {line} points' not in title.replace('Over', 'over'):
            raise ValueError('title')
    else:
        found = re.fullmatch(r'(?P<code>[A-Z][A-Z0-9]*)-(?P<n>\d+)', tail)
        named = PLAYER_TITLE.fullmatch(title)
        if not found or not named:
            raise ValueError('title' if found else 'ticker')
        if named['words'] != words or int(named['n']) != int(found['n']):
            raise ValueError('title')
        threshold, code, name = int(found['n']), found['code'], named['name'].strip()
    try:
        strike = float(market.get('floor_strike'))
    except (TypeError, ValueError):
        raise ValueError('strike') from None
    if strike != threshold - 0.5:
        raise ValueError('strike')
    return {'league': league, 'stat': stat, 'series': series, 'event': event, 'day': day, 'teams': teams,
            'code': code, 'name': name, 'threshold': threshold, 'rung': quote(market, threshold)}


# ---------------------------------------------------------------- our games and players

def codes(league, abbreviation):
    return (abbreviation,) + KALSHI_CODES.get(league, {}).get(abbreviation, ())


def normal_game(game, league):
    """{id, league, season, kickoff, at, day, pregame, home, away} from either slate shape, or None."""
    teams = game.get('teams') if league == 'NBA' else game
    try:
        kickoff = boxscores.instant(game['kickoff'])
        sides = {side: {'abbr': teams[side]['abbreviation'], 'id': str(teams[side]['id'])}
                 for side in ('home', 'away')}
    except (KeyError, TypeError, ValueError):
        return None
    if game.get('league') != league:
        return None
    pregame = game.get('status') == 'scheduled' if league == 'NBA' else game.get('state') == 'pre'
    return {'id': game['id'], 'league': league, 'season': game.get('season'), 'kickoff': game['kickoff'],
            'at': kickoff, 'day': eastern_date(kickoff), 'pregame': pregame, **sides}


def load_games(nfl=NFL_SLATE, nba=NBA_SLATE):
    out = []
    for league, path in (('NFL', nfl), ('NBA', nba)):
        try:
            slate = json.loads(Path(path).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        out += [g for g in (normal_game(game, league) for game in slate.get('games', [])) if g]
    return out


def match_event(league, day, block, games):
    """(game, away code, home code) when exactly one slate game spells the event, else None."""
    found = []
    for game in games:
        if game['league'] != league or game['day'] != day:
            continue
        for away in codes(league, game['away']['abbr']):
            for home in codes(league, game['home']['abbr']):
                if away + home == block:
                    found.append((game, away, home))
    return found[0] if len(found) == 1 else None


def name_key(name):
    """Accent-folded letters and digits, without Jr./Sr./II-style suffixes: "Nikola Jokić" == "Nikola Jokic"."""
    text = unicodedata.normalize('NFKD', str(name or '')).encode('ascii', 'ignore').decode().lower()
    words = re.findall(r'[a-z0-9]+', text)
    while len(words) > 1 and words[-1] in SUFFIXES:
        words.pop()
    return ''.join(words)


def nba_rosters(games, folder=NBA_ROSTERS):
    """(league, team id) -> [(athlete id, name)] from the stored ESPN rosters of the same season."""
    out = {}
    for game in games:
        if game['league'] != 'NBA':
            continue
        for side in ('home', 'away'):
            team = game[side]['id']
            try:
                roster = json.loads((Path(folder) / f'{team}.json').read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if str(roster.get('team')) == team and roster.get('season') == game['season']:
                out[('NBA', team)] = [(str(p['id']), p['name']) for p in roster.get('players', [])
                                      if p.get('id') and p.get('name')]
    return out


def nfl_rosters(games, depth=NFL_DEPTH, store=boxscores.STORE):
    """(league, team id) -> [(athlete id, name)]: each player's ESPN depth-chart team when listed,
    otherwise the team of their latest stored box score this season."""
    seasons = {g['season'] for g in games if g['league'] == 'NFL'}
    team_of = {}
    for season in seasons:
        records = boxscores.latest(boxscores.read_store(boxscores.store_path('NFL', season, store))).values()
        for record in sorted(records, key=lambda r: (r.get('kickoff') or '', r.get('eventId') or '')):
            for player in record.get('players', []):
                if player.get('id') and player.get('name') and player.get('team'):
                    team_of[str(player['id'])] = (str(player['team']), player['name'])
    try:
        charts = json.loads(Path(depth).read_text(encoding='utf-8')).get('teams', {})
    except (OSError, ValueError):
        charts = {}
    for team, chart in charts.items():
        for group in chart.get('positions', []):
            for player in group.get('players', []):
                if player.get('id') and player.get('name'):
                    team_of[str(player['id'])] = (str(team), player['name'])
    out = defaultdict(list)
    for athlete, (team, name) in team_of.items():
        out[('NFL', team)].append((athlete, name))
    return dict(out)


def athlete_for(name, teams, rosters, league):
    """The one rostered athlete ID on these teams whose name matches, else None."""
    want = name_key(name)
    found = {athlete for team in teams for athlete, listed in rosters.get((league, team), [])
             if name_key(listed) == want}
    return found.pop() if len(found) == 1 else None


# ---------------------------------------------------------------- building records

def build_records(listings, games, rosters, now, summary):
    """One record per matched pregame game from the complete series listings."""
    by_game, problems = {}, summary['skipped']
    for series, markets in listings.items():
        for market in markets:
            try:
                row = parse_market(market, series)
            except ValueError as error:
                problems[f'{SERIES[series][0]} unparsed {error}'] += 1
                continue
            matched = match_event(row['league'], row['day'], row['teams'], games)
            if not matched:
                summary['unmatchedEvents'].add(row['event'])
                continue
            game, away, home = matched
            if not game['pregame'] or game['at'] <= now:
                problems[f'{row["league"]} started'] += 1      # in-game prices are not a pregame reference
                continue
            entry = by_game.setdefault(game['id'], {'game': game, 'block': row['teams'], 'rows': [],
                                                    'codes': {'away': away, 'home': home}})
            entry['rows'].append(row)
    records = []
    for game_id, entry in sorted(by_game.items()):
        game, kalshi = entry['game'], entry['codes']
        markets, players, seen = defaultdict(lambda: defaultdict(dict)), {}, {}
        for row in entry['rows']:
            stat = row['stat']
            if stat == 'spread':
                side = next((s for s in ('away', 'home') if kalshi[s] == row['code']), None)
                if not side:
                    problems[f'{game["league"]} unparsed team'] += 1
                    continue
                key = game[side]['abbr']
            elif stat == 'total':
                key = 'game'
            else:
                key = row['name']
                if seen.setdefault(key, row['code']) != row['code']:
                    problems[f'{game["league"]} conflicting name'] += 1
                    seen[key] = None
                    continue
            ladder = markets[stat][key]
            if row['threshold'] in ladder and ladder[row['threshold']] != row['rung']:
                ladder[row['threshold']] = None       # two different quotes for one rung: keep neither
                problems[f'{game["league"]} conflicting rung'] += 1
            elif row['threshold'] not in ladder:
                ladder[row['threshold']] = row['rung']
        for name, code in seen.items():
            if code is None:
                for stat in list(markets):
                    markets[stat].pop(name, None)
                continue
            prefixes = [s for s in ('away', 'home') if code.startswith(kalshi[s])]
            sides = prefixes if len(prefixes) == 1 else ['away', 'home']
            teams = [game[s]['id'] for s in sides]
            athlete = athlete_for(name, teams, rosters, game['league'])
            players[name] = {'athleteId': athlete, 'team': game[sides[0]]['abbr'] if len(sides) == 1 else None,
                             'code': code}
        stored = {stat: {key: [r for _, r in sorted(rungs.items()) if r]
                         for key, rungs in sorted(by_key.items()) if any(rungs.values())}
                  for stat, by_key in sorted(markets.items())}
        stored = {stat: by_key for stat, by_key in stored.items() if by_key}
        if not stored:
            continue
        players = {n: p for n, p in sorted(players.items()) if any(n in by_key for by_key in stored.values())}
        record = {'league': game['league'], 'gameId': game['id'], 'season': game['season'],
                  'kickoff': game['kickoff'], 'retrievedAt': boxscores.stamp(now), 'source': 'kalshi',
                  'sourceUrl': API, 'kalshiEvent': entry['block'],
                  'series': sorted(s for s in listings if SERIES[s][0] == game['league']),
                  'players': players, 'markets': stored}
        record['hash'] = boxscores.content_hash(record)
        records.append(record)
    return records


def latest_hashes(root=STORE):
    out = {}
    for path in sorted(Path(root).glob('*.jsonl')):
        for record in boxscores.read_store(path):
            out[record['gameId']] = record.get('hash')
    return out


def capture(now, fetch=None, sleep=time.sleep, clock=time.monotonic, games=None, rosters=None,
            root=STORE, dry_run=False, max_requests=MAX_REQUESTS, log=print):
    """Read the series once and append changed pregame records (unless dry_run). Returns a summary."""
    games = load_games() if games is None else games
    leagues = {g['league'] for g in games if g['pregame'] and g['at'] > now}
    wanted = [s for s, (league, _, _) in SERIES.items() if league in leagues]
    summary = {'requests': 0, 'series': {}, 'records': [], 'written': 0, 'unchanged': 0,
               'skipped': Counter(), 'unmatchedEvents': set()}
    if not wanted:
        log('kalshi: no pregame NFL or NBA games in the stored slates')
        return summary
    root = Path(root)
    problems = [] if dry_run else boxscores.verify(root)
    if problems:          # checked before any request, like data/prop-odds
        raise SystemExit('Refusing to append to a Kalshi store whose recorded lines changed:\n  ' + '\n  '.join(problems))
    budget = Budget(max_requests, fetch=fetch, sleep=sleep, clock=clock)
    listings, summary['series'] = read_series(budget, wanted, log=log)
    summary['requests'] = budget.requests
    if rosters is None:
        rosters = {**nfl_rosters(games), **nba_rosters(games)}
    records = build_records(listings, games, rosters, now, summary)
    summary['records'] = records
    if dry_run:
        return summary
    previous = latest_hashes(root)
    fresh = [r for r in records if previous.get(r['gameId']) != r['hash']]
    summary['unchanged'] = len(records) - len(fresh)
    for league, season in sorted({(r['league'], r['season']) for r in fresh}):
        boxscores.append(boxscores.store_path(league, season, root),
                         [r for r in fresh if (r['league'], r['season']) == (league, season)])
    summary['written'] = len(fresh)
    if fresh:
        boxscores.write_json(root / 'ledger.json', boxscores.ledger(root))
    return summary


# ---------------------------------------------------------------- reading a record

def ladder_of(record, stat, player):
    """The stored ladder for a Kalshi name, a matching name, our athlete ID, a team or "game"."""
    by_key = ((record or {}).get('markets') or {}).get(stat) or {}
    if player in by_key:
        return by_key[player]
    wanted = str(player)
    players = (record or {}).get('players') or {}
    found = [n for n, p in players.items() if n in by_key and p.get('athleteId') == wanted]
    if not found:
        found = [n for n in by_key if name_key(n) == name_key(player)]
    return by_key[found[0]] if len(found) == 1 else None


def usable(rung):
    """Mid of bid and ask for a rung quoted on both sides inside the usable spread, else None."""
    try:
        bid, ask = Decimal(str(rung['yesBid'])), Decimal(str(rung['yesAsk']))
        sizes = float(rung['yesBidSize']), float(rung['yesAskSize'])
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return None
    if not (0 <= bid <= ask <= 1) or ask - bid > USABLE_SPREAD or min(sizes) <= 0:
        return None
    return float((bid + ask) / 2)


def monotone(points):
    """Chances made non-increasing by threshold (pool adjacent violators). None when a higher
    threshold is priced above a lower one by more than MAX_VIOLATION: that ladder contradicts itself."""
    lowest = None
    for _, chance in points:
        if lowest is not None and chance - lowest > MAX_VIOLATION:
            return None
        lowest = chance if lowest is None else min(lowest, chance)
    blocks = []
    for line, chance in points:
        blocks.append([chance, 1, [line]])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            value, count, lines = blocks.pop()
            last = blocks[-1]
            last[0] = (last[0] * last[1] + value * count) / (last[1] + count)
            last[1] += count
            last[2] += lines
    return [(line, value) for value, _, lines in blocks for line in lines]


def chance_at_least(ladder, at_least):
    """P(stat >= at_least) from usable rungs, linear between thresholds, never extrapolated."""
    points = []
    for rung in ladder or []:
        mid = usable(rung)
        if mid is not None and isinstance(rung.get('threshold'), (int, float)):
            points.append((float(rung['threshold']), mid))
    points.sort()
    if not points or len({p[0] for p in points}) != len(points):
        return None
    points = monotone(points)
    if points is None or not points[0][0] <= at_least <= points[-1][0]:
        return None
    for (low, p_low), (high, p_high) in zip(points, points[1:] + [points[-1]]):
        if low == at_least:
            return round(p_low, 4)
        if low < at_least < high:
            return round(p_low + (p_high - p_low) * (at_least - low) / (high - low), 4)
    return None


def _line(value):
    try:
        line = float(value)
    except (TypeError, ValueError):
        return None
    return line if math.isfinite(line) and (line * 2).is_integer() else None


def fair_over(record, stat, player, line):
    """Kalshi's reference chance that `stat` goes over a sportsbook `line`, or None.

    "T+" means at least T, the same as over T - 0.5, so over 64.5 reads the 65+ rung and a whole
    line (over 3) needs at least 4. For stat "spread" the player is our team abbreviation and the
    line is the margin it must beat (a -7.5 favorite covers with fair_over(r, 'spread', 'LAR', 7.5));
    for "total" the player is "game". Only rungs quoted on both sides with ask - bid <= 0.06 count;
    their mids are made non-increasing, interpolated linearly between thresholds and never
    extrapolated past the lowest or highest usable one. Kalshi carries its own fee and spread
    and is a reference price, not a bettable book.
    """
    line = _line(line)
    if line is None:
        return None
    return chance_at_least(ladder_of(record, stat, player), math.floor(line) + 1)


def fair_under(record, stat, player, line):
    """1 - fair_over at the same half-point line. For a whole line the push is in neither side:
    under 3 is 1 - P(at least 3). Same reference-price caveat as fair_over."""
    line = _line(line)
    if line is None:
        return None
    chance = chance_at_least(ladder_of(record, stat, player), math.ceil(line))
    return None if chance is None else round(1 - chance, 4)


# ---------------------------------------------------------------- command line

def describe(summary, dry_run):
    lines = [f'kalshi: {summary["requests"]} requests; series ' +
             ', '.join(f'{s} {summary["series"][s]}' for s in SERIES if s in summary['series'])]
    by_league = defaultdict(list)
    for record in summary['records']:
        by_league[record['league']].append(record)
    skipped = summary['skipped']
    unmatched_events = Counter(SERIES[e.split('-', 1)[0]][0] for e in summary['unmatchedEvents'])
    for league in ('NFL', 'NBA'):
        records = by_league.get(league, [])
        players = [p for r in records for p in r['players'].values()]
        rungs = sum(len(ladder) for r in records for by_key in r['markets'].values() for ladder in by_key.values())
        named = sum(1 for p in players if p['athleteId'])
        lines.append(f'{league}: {len(records)} games matched, {len(players)} players '
                     f'({named} with athlete IDs, {len(players) - named} names only), {rungs} rungs; '
                     f'{unmatched_events.get(league, 0)} events unmatched, '
                     f'{skipped.get(f"{league} started", 0)} markets on started games, '
                     f'{sum(v for k, v in skipped.items() if k.startswith(f"{league} unparsed"))} unparsed, '
                     f'{sum(v for k, v in skipped.items() if k.startswith(f"{league} conflicting"))} conflicting')
        missing = sorted(n for r in records for n, p in r['players'].items() if not p['athleteId'])
        if missing:
            lines.append(f'  {league} names only: ' + ', '.join(missing[:25]) + (' ...' if len(missing) > 25 else ''))
    if summary['unmatchedEvents']:
        lines.append('  unmatched events: ' + ', '.join(sorted(summary['unmatchedEvents'])[:20]))
    if dry_run:
        lines.append(f'dry run: {len(summary["records"])} records built; nothing written')
    else:
        lines.append(f'wrote {summary["written"]} records ({summary["unchanged"]} unchanged)')
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Capture Kalshi player-prop and game-line ladders.')
    parser.add_argument('--dry-run', action='store_true', help='read and summarize; write nothing')
    args = parser.parse_args(argv)
    summary = capture(datetime.now(timezone.utc), dry_run=args.dry_run)
    print(describe(summary, args.dry_run))


if __name__ == '__main__':
    main()
