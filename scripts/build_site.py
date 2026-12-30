"""Page payloads for the site, built from the stores. No network.

Each page loads only what it shows:

  app/today.json              games from three days back to eight ahead, with the
                              market and latest v2 slate forecast; recent/open picks
  app/today-hero.json         Today's first paint (under 4 KB): today's best bets with
                              price, book, kickoff and card, the Climb status, last W-L
  app/record.json             the complete public pick history
  app/contract-bonuses.json   sourced NFL season incentive snapshots
  app/lines.json              small line-catalog manifest
  app/lines-NFL.json          NFL line catalog and current game markets
  app/lines-CFB.json          CFB line catalog and current game markets
  app/games/<id>.json         one game: forecast history, player projections next
                              to DraftKings lines, both teams' form and defense
                              ranks, injuries, picks and lines, the final
  app/players/<L>.json        player directory for a league
  app/players/<L>/<n>.json    game logs, sharded by athlete ID
  app/player-charts/<L>.json  compact upcoming-matchup player charts
  app/kvb-<L>.json            tiny Today-only histories for Kook vs. Book
  app/teams/<L>.json          team metadata (NFL also carries its defense table)
  app/teams/CFB-defense.json  the college defense table
  app/teams/<L>/<id>.json     one team's games, defense log and roster usage
  app/research.json           injury report, status changes, analyst notes
  app/vegas.json              Vegas vs reality: closing lines against finals, by league
                              (football, basketball and soccer stores; scripts/vegas.py)

Everything is derived from committed data, so site/data/app/ is not committed;
the hosted workflow rebuilds it before each deploy.

Usage: python scripts/build_site.py
"""
import json
import math
import os
import re
import shutil
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores
import asset_versions
import bowl_checks
import live_line
import betslips
import features
import game_alternates
import game_context
import line_payload
import listed_props
import market_read
import model_v2
import odds_api
import play_case
import pricing
import public_copy
import record_scope
import sharp_odds
import research_views
import role_sanity
import season_trends
import sport_research
import vegas
import weather
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'site' / 'data'
OUT = DATA / 'app'
SHARDS = {'NFL': 32, 'CFB': 128, 'NBA': 32, 'CBB': 64}
WINDOW_BACK, WINDOW_AHEAD = timedelta(days=3), timedelta(days=8)
LOG_KEYS = ('cmp', 'att', 'passYds', 'passTD', 'int', 'sacks', 'car', 'rushYds', 'rushTD', 'rushLong',
            'targets', 'rec', 'recYds', 'recTD', 'recLong', 'rzTgt', 'i10Tgt', 'rzCar', 'i10Car', 'i5Car',
            'scrambles', 'fumLost', 'fgm', 'fga', 'xpm', 'kPts', 'snaps', 'snapPct')
RECENT_STATS = ('att', 'cmp', 'passYds', 'car', 'rushYds', 'targets', 'rec', 'recYds')     # the game page's prop table
NBA_LOG_KEYS = ('pts', 'reb', 'ast', 'fg3m', 'pra', 'pa', 'pr', 'ra', 'min', 'fgm', 'fga', 'ftm', 'fta',
                'stl', 'blk', 'tov', 'plusMinus')
ALLOWED_KEYS = {'QB': ('att', 'cmp', 'passYds', 'passTD', 'int', 'sacks', 'car', 'rushYds', 'rushTD'),
                'RB': ('car', 'rushYds', 'rushTD', 'targets', 'rec', 'recYds', 'recTD'),
                'WR': ('targets', 'rec', 'recYds', 'recTD'), 'TE': ('targets', 'rec', 'recYds', 'recTD')}


def read(path, fallback):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else fallback


def contract_bonus_stat(label, value):
    if type(value) is int:
        return True
    return label == 'Sacks' and type(value) is float and value % 0.5 == 0


def contract_bonus_rows(card, reports, player_pages=None):
    """Only dated, sourced NFL season incentives for the teams in this matchup."""
    if card['league'] != 'NFL':
        return []
    teams = {str(card[side]['id']) for side in ('home', 'away')}
    kickoff = eastern_date(features.when(card['kickoff']))
    rows = []
    for row in reports.get(card['id'], []):
        source_keys = ('termsSource', 'statsSource')
        if row['teamId'] not in teams or not row['athleteId'].isdigit():
            continue
        try:
            reported = date.fromisoformat(row['reportedOn'])
        except ValueError:
            continue
        if reported > kickoff or reported.isoformat() != row['reportedOn']:
            continue
        if any(link.scheme != 'https' or not link.hostname or link.username or link.password
               for link in (urlsplit(row[key]) for key in source_keys)):
            continue
        bonuses = [{key: bonus[key] for key in ('label', 'before', 'target', 'amount')}
                   for bonus in row['bonuses'] if bonus['label'] and
                   all(contract_bonus_stat(bonus['label'], bonus[key]) for key in ('before', 'target')) and
                   type(bonus['amount']) is int and
                   0 <= bonus['before'] < bonus['target'] and bonus['amount'] > 0]
        if bonuses:
            report = {key: row[key] for key in ('athleteId', 'teamId', 'player', 'reportedOn', *source_keys)}
            report['bonuses'] = bonuses
            if player_pages is not None and row['athleteId'] not in player_pages:
                report['playerPage'] = False
            rows.append(report)
    return rows


def contract_bonus_index(games, reports, game_pages, player_pages=None):
    """Keep sourced snapshots available after their matchup pages age out."""
    rows = []
    for game_id in sorted(reports):
        game = games.get(game_id)
        if not game:
            continue
        for report in contract_bonus_rows(game, reports, player_pages):
            away, home = (game[side].get('abbreviation') or game[side].get('abbr') or game[side].get('name')
                          for side in ('away', 'home'))
            team = home if str(game['home']['id']) == report['teamId'] else away
            rows.append({**report, 'team': team, 'matchup': f'{away} at {home}', 'kickoff': game['kickoff'],
                         'gameId': game_id, 'gamePage': game_id in game_pages})
    return rows


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    # pathlib.Path.write_text did not accept ``newline`` before Python 3.10.
    # The desk still runs on the system Python 3.9, so use the file API while
    # retaining deterministic LF output on every host.
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(payload, separators=(',', ':'), sort_keys=True,
                                ensure_ascii=False) + '\n')


def number(value):
    try:
        return float(str(value).replace('+', ''))
    except (TypeError, ValueError):
        return None


def rnd(value, places=1):
    return None if value is None else round(value, places)


def stamp(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


@lru_cache(maxsize=None)
def day(kickoff):
    """A kickoff's Eastern calendar date. A Thursday 8:15 PM game is Thursday, though it is Friday in UTC."""
    return eastern_date(kickoff).isoformat()


def american(value):
    """Odds arrive as '+102' or '-110' strings, or 'OFF'; pages want integers or nothing."""
    try:
        return int(str(value).replace('+', ''))
    except (TypeError, ValueError):
        return None


def instant(value):
    """A timestamp as an aware instant, naive ones read as UTC; unreadable is None."""
    try:
        moment = features.when(value) if value else None
    except ValueError:
        return None
    return moment if moment is None or moment.tzinfo else moment.replace(tzinfo=timezone.utc)


PROVIDER_BOOKS = {
    'draft kings': 'DraftKings', 'draftkings': 'DraftKings',
    'fan duel': 'FanDuel', 'fanduel': 'FanDuel',
    'bet mgm': 'BetMGM', 'betmgm': 'BetMGM',
    'espn bet': 'ESPN BET', 'thescore bet': 'ESPN BET',
}


def provider_book(value):
    """Canonical provider identity used by gates, selection and stable ids."""
    name = str(value or '').strip()
    if not name or name.casefold() == 'book unavailable':
        return None
    return PROVIDER_BOOKS.get(name.casefold(), name)


def display_book(value):
    """Public-facing book name, kept separate from the provider identity."""
    name = provider_book(value)
    return 'theScore Bet' if name == 'ESPN BET' else name


def fair_american(chance):
    if not isinstance(chance, (int, float)) or not 0 < chance < 1:
        return None
    return round(-100 * chance / (1 - chance)) if chance >= .5 else round(100 * (1 - chance) / chance)


COMPARISON_ONLY_BOOKS = {'hardrockbet'}


def public_lines(rows, now):
    """Add quote-age and exact-line shopping fields without changing provider identity.

    Public JavaScript owns the ESPN BET -> theScore Bet label.  Repeating a
    display-only name on every row and nested quote cost about 96 KB on a large
    slate and once leaked back into selection, so it is deliberately absent.
    """
    out = []
    for source in rows:
        book = provider_book(source.get('book'))
        if not book:
            continue
        row = dict(source, book=book)
        row.pop('displayBook', None)
        quotes = []
        for quote in source.get('books') or []:
            named = provider_book(quote.get('book'))
            if named:
                item = {**quote, 'book': named}
                item.pop('displayBook', None)
                item.pop('oppositeOdds', None)
                quotes.append(item)
        if 'books' in source:
            row['books'] = quotes
        observed = instant(row.get('observedAt'))
        age = max(0, round((now - observed).total_seconds() / 60)) if observed and observed <= now else None
        row['ageMinutes'] = age
        row['freshness'] = ('fresh' if age is not None and age <= 60 else
                            'aging' if age is not None and age <= 240 else 'stale')
        same = [{'book': row['book'], 'odds': row.get('odds')}]
        same += [{'book': q['book'], 'odds': q.get('odds')} for q in quotes
                 if number(q.get('line')) == number(row.get('line'))]
        same = [q for q in same if american(q.get('odds')) is not None
                and re.sub(r'[^a-z0-9]', '', q['book'].casefold()) not in COMPARISON_ONLY_BOOKS]
        if same:
            best = max(same, key=lambda q: american(q['odds']))
            row['bestSameLine'] = {'book': best['book'], 'odds': american(best['odds'])}
        else:
            row['bestSameLine'] = None
        out.append(row)
    return out


# Primary team colours, used only for accents. College colours come from the followed-player identities.
NFL_COLORS = {
    'ARI': '#97233F', 'ATL': '#A71930', 'BAL': '#241773', 'BUF': '#00338D', 'CAR': '#0085CA', 'CHI': '#0B162A',
    'CIN': '#FB4F14', 'CLE': '#FF3C00', 'DAL': '#003594', 'DEN': '#FB4F14', 'DET': '#0076B6', 'GB': '#203731',
    'HOU': '#03202F', 'IND': '#002C5F', 'JAX': '#006778', 'KC': '#E31837', 'LAC': '#0080C6', 'LAR': '#003594',
    'LV': '#A5ACAF', 'MIA': '#008E97', 'MIN': '#4F2683', 'NE': '#002244', 'NO': '#D3BC8D', 'NYG': '#0B2265',
    'NYJ': '#125740', 'PHI': '#004C54', 'PIT': '#FFB612', 'SEA': '#002244', 'SF': '#AA0000', 'TB': '#D50A0A',
    'TEN': '#4B92DB', 'WSH': '#5A1414'}
NEUTRAL = '#64748B'
# Provider names as the feed spells them, mapped to the books' own spelling.
BOOKS = {'Draft Kings': 'DraftKings', 'DraftKings': 'DraftKings', 'Fan Duel': 'FanDuel', 'FanDuel': 'FanDuel',
         'Bet MGM': 'BetMGM', 'BetMGM': 'BetMGM', 'ESPN BET': 'ESPN BET', 'theScore Bet': 'ESPN BET'}


def identity_colors(identity):
    """Team colours seen in the followed-player identities, by abbreviation."""
    out = {}
    for row in (identity or {}).get('players', {}).values():
        team = row.get('team') or {}
        if team.get('abbreviation') and team.get('color'):
            out.setdefault(team['abbreviation'], '#' + team['color'].lstrip('#'))
    return out


def first_publications(reports):
    """Each pick as first published, plus its latest settlement, by id.

    The original price and projection come from first publication. A later
    report may add a result; it never rewrites what was published.
    """
    import nba_pick_policy
    withdrawn = nba_pick_policy.OWNER_WITHDRAWN    # owner removed these from the record; the reports stay
    first, latest = {}, {}
    for report in sorted(reports or [], key=lambda r: r.get('publishedAt') or ''):
        league, published = report.get('league'), report.get('publishedAt')
        for kind in ('props', 'riskyProps', 'gamePicks', 'parlays'):
            for pick in report.get(kind) or []:
                key = pick.get('id')
                if not key or key in withdrawn:
                    continue
                if key not in first:
                    first[key] = dict(pick, league=league, kind=kind, publishedAt=pick.get('publishedAt') or published,
                                      historicalImport=bool(report.get('historicalImport')))
                latest[key] = dict(latest.get(key, {}), **pick)
    return first, latest


def catalog_lines(catalog, games, identities, now):
    """Every catalogued line, with the state the board sorts and filters on."""
    out = []
    for row in (catalog or {}).get('lines', []):
        game = games.get(row.get('gameId')) or {}
        kickoff = instant(row.get('kickoff') or game.get('kickoff'))
        expires = instant(row.get('expiresAt'))
        if game.get('completed') or (game.get('state') or 'pre') != 'pre' or (kickoff and kickoff <= now):
            state = 'closed'
        elif row.get('status') in ('expired', 'stale') or (expires and expires <= now):
            state = 'stale'
        elif row.get('odds') is None or row.get('status') == 'missing-price':
            state = 'unpriced'
        elif row.get('quoteType') != 'sportsbook':
            state = 'reference'
        else:
            state = 'open'
        abbr = row.get('team') or (game.get('home') or {}).get('abbreviation')
        out.append({**{k: row.get(k) for k in ('id', 'league', 'gameId', 'player', 'athleteId', 'position', 'market',
                                               'direction', 'line', 'odds', 'book', 'observedAt', 'expiresAt', 'source',
                                               'marketWindow', 'title')},
                    'state': state, 'kickoff': row.get('kickoff') or game.get('kickoff'),
                    'color': color(row.get('league'), abbr, identities)})
    return out


# ------------------------------------------------------------------ inputs

def load_store(folder):
    out = {}
    for path in sorted((ROOT / 'data' / folder).glob('*.jsonl')):
        for line in boxscores.read_store(path):
            out.setdefault(line.get('gameId') or f"{line['league']}-{line['eventId']}", []).append(line)
    return out


def snap_players_by_event():
    """eventId -> athlete ID -> nflverse player line, including team, position and snap share."""
    out = {}
    for path in sorted((ROOT / 'data' / 'nflverse').glob('nfl-*.jsonl')):
        for event, line in boxscores.latest(boxscores.read_store(path)).items():
            out[event] = {p['id']: p for p in line['players'] if p.get('id')}
    return out


def snaps_by_event(players=None):
    """eventId -> athlete ID -> (snaps, share), the compact player-page form."""
    players = players if players is not None else snap_players_by_event()
    return {event: {pid: (p['snaps'], p['pct']) for pid, p in rows.items()} for event, rows in players.items()}


ROLE_STATS = {
    'QB': {'volume': ('att', 'car'), 'red': 'rzAtt', 'inside10': None, 'td': ('passTD', 'rushTD')},
    'RB': {'volume': ('car', 'tgt'), 'red': 'rzCar', 'inside10': 'i10Car', 'td': ('rushTD', 'recTD')},
    'FB': {'volume': ('car', 'tgt'), 'red': 'rzCar', 'inside10': 'i10Car', 'td': ('rushTD', 'recTD')},
    'WR': {'volume': ('tgt',), 'red': 'rzTgt', 'inside10': 'i10Tgt', 'td': ('rushTD', 'recTD')},
    'TE': {'volume': ('tgt',), 'red': 'rzTgt', 'inside10': 'i10Tgt', 'td': ('rushTD', 'recTD')},
}


def depth_role_usage(records, snap_players, team, group, role, before, season, athlete=None):
    """Actual usage for a team's Nth player at a position by offensive snaps.

    This is descriptive, not a projection: each past game ranks the active
    position group by offensive snap share, then measures the player in that
    slot.  The named next-up player's own line is kept separately so a depth
    promotion cannot imply that he has already handled the full role.
    """
    spec = ROLE_STATS.get(group)
    if not spec or not isinstance(role, int) or role < 1:
        return None
    cutoff = features.when(before) if isinstance(before, str) else before
    selected, personal = [], []
    for game in records:
        if game.get('league') != 'NFL' or game.get('season') != season or game.get('seasonType') != 2 \
                or features.when(game.get('kickoff')) >= cutoff or str(team) not in game.get('teams', {}):
            continue
        snap_rows = [p for p in (snap_players.get(str(game.get('eventId'))) or {}).values()
                     if str(p.get('team')) == str(team)
                     and p.get('pos') == group
                     and isinstance(p.get('pct'), (int, float))]
        snap_rows.sort(key=lambda p: (-p['pct'], -p.get('snaps', 0), str(p.get('id'))))
        if len(snap_rows) < role:
            continue
        box = {str(p.get('id')): p for p in game.get('players', []) if str(p.get('team')) == str(team)}

        def line(snap):
            stats = box.get(str(snap.get('id')), {})
            pbp_ok = (game.get('quality') or {}).get('plays') == 'ok'
            keys = (*spec['volume'], spec['red'], spec['inside10'], *spec['td'])
            values = {key: stats.get(key, 0 if pbp_ok and stats else None) for key in keys if key}
            return {'player': str(snap.get('id')), 'name': snap.get('name') or stats.get('name'),
                    'snapPct': snap.get('pct'), **values}

        selected.append(line(snap_rows[role - 1]))
        if athlete:
            own = next((p for p in snap_rows if str(p.get('id')) == str(athlete)), None)
            if own:
                personal.append(line(own))
    if not selected:
        return None

    def summarize(rows):
        red, inside = spec['red'], spec['inside10']
        keys = [k for k in (*spec['volume'], red, inside, *spec['td']) if k]
        coverage = {k: sum(isinstance(r.get(k), (int, float)) for r in rows) for k in keys}
        def total(key):
            return sum(r[key] for r in rows if isinstance(r.get(key), (int, float))) if coverage.get(key) else None
        td_rows = [r for r in rows if all(isinstance(r.get(k), (int, float)) for k in spec['td'])]
        return {'games': len(rows),
                'snapPct': round(sum(r['snapPct'] for r in rows) / len(rows), 3),
                'volume': {key: round(total(key) / coverage[key], 1) if coverage[key] else None for key in spec['volume']},
                'redZone': total(red),
                'redZoneGames': sum(1 for r in rows if (r.get(red) or 0) > 0) if coverage[red] else None,
                'inside10': total(inside) if inside else None,
                'touchdowns': sum(sum(r[k] for k in spec['td']) for r in td_rows) if td_rows else None,
                'coverage': coverage, 'redZoneObserved': coverage[red], 'touchdownObserved': len(td_rows)}

    return {'role': f'{group}{role}', 'group': group, 'season': season, 'roleUsage': summarize(selected),
            'playerUsage': summarize(personal) if personal else None,
            'player': str(athlete) if athlete else None,
            'definition': f'No. {role} {group} by offensive snaps in each game',
            'sources': ['nflverse offensive snaps', 'ESPN play-by-play']}


def team_names(records, slate):
    """ESPN team ID -> abbreviation, display name and FBS flag, from what we store."""
    teams = {}
    for game in slate.get('games', []):
        for side in ('home', 'away'):
            team = game[side]
            teams[(game['league'], str(team['id']))] = {'abbr': team.get('abbreviation'), 'name': team.get('name'),
                                                        'short': team.get('short')}
    for game in records:
        for side in ('home', 'away'):
            key = (game['league'], game[side]['id'])
            teams.setdefault(key, {'abbr': game[side]['abbreviation'], 'name': game[side]['abbreviation'],
                                   'short': game[side]['abbreviation']})
    return teams


@lru_cache(maxsize=1)
def cfb_colours():
    """ESPN's colours for every college team, fetched once (data/team-colors-cfb.json): {team id: {color, alternateColor}}."""
    return read(ROOT / 'data' / 'team-colors-cfb.json', {}).get('teams') or {}


def team_colours(league, team):
    """(primary, alternate) for a team: the slate's own ESPN colours, else the stored college table; None when unknown."""
    def fix(c):
        c = str(c or '').strip().lower()
        return ('#' + c.lstrip('#')) if len(c.lstrip('#')) == 6 else None
    primary, alternate = fix(team.get('color')), fix(team.get('alternateColor'))
    if not primary and league == 'CFB':
        stored = cfb_colours().get(str(team.get('id'))) or {}
        primary, alternate = fix(stored.get('color')), fix(stored.get('alternateColor'))
    return primary, alternate


def color(league, abbr, identities):
    return NFL_COLORS.get(abbr, NEUTRAL) if league == 'NFL' else identities.get(abbr, NEUTRAL)


# ------------------------------------------------------------------ today and games

def market(game):
    """The book's current spread (home side) and total, next to the book's own opening numbers.

    Our first observation is not the open: on this slate it differs from the
    book's opener on more than half the games, so it is never labelled one.
    """
    raw = game.get('market') or {}
    if not raw:
        return None
    spread, opened = number(raw.get('spread')), number(raw.get('spreadOpen'))
    book = provider_book(BOOKS.get((raw.get('provider') or '').strip(), raw.get('provider')))
    return {'book': book, 'displayBook': display_book(book), 'spread': spread,
            'spreadOpen': opened, 'spreadMove': round(spread - opened, 1) if spread is not None and opened is not None
            else None, 'total': number(raw.get('total')), 'totalOpen': number(str(raw.get('totalOpen') or '').lstrip('ou')),
            'spreadOdds': american(raw.get('spreadOdds')),
            'awaySpreadOdds': american(raw.get('awaySpreadOdds')), 'overOdds': american(raw.get('overOdds')),
            'underOdds': american(raw.get('underOdds')), 'homeML': american(raw.get('homeML')),
            'awayML': american(raw.get('awayML')), 'retrievedAt': game.get('marketRetrievedAt')}


def v2_summary(snapshot):
    if not snapshot:
        return None
    return {'home': snapshot['home']['points'], 'away': snapshot['away']['points'],
            'margin': rnd(snapshot['margin']), 'total': rnd(snapshot['total']),
            'winProb': snapshot['homeWinProb'], 'range': snapshot['range80'], 'sparse': snapshot.get('sparse'),
            'publishedAt': snapshot['publishedAt'], 'model': snapshot['model'],
            **({'adjusted': True} if snapshot.get('bowlAdjustment') else {})}


def lean(v2, mkt, league=None, sd=None, paused=()):
    """How far v2 sits from the market, from the home side and on the total, with the calibrated chance of each lean.

    The chances use pricing.CALIBRATION, so a chip on a game card means the same thing as a grade on the board.
    """
    if not v2 or not mkt:
        return None
    out = {}
    if mkt.get('spread') is not None:
        points = round(v2['margin'] - (-mkt['spread']), 1)
        out['spread'] = points
        out['side'] = 'home' if points > 0 else 'away' if points < 0 else None
        if sd and out['side']:
            home, push, away = pricing.chances(v2['margin'], sd['margin'], -mkt['spread'])
            out['spreadChance'] = calibrated(league, 'spread', home if out['side'] == 'home' else away)
    if mkt.get('total') is not None:
        out['total'] = round(v2['total'] - mkt['total'], 1)
        if sd and out['total']:
            over, push, under = pricing.chances(v2['total'], sd['total'], mkt['total'])
            out['totalChance'] = calibrated(league, 'total', over if out['total'] > 0 else under)
    for market in ('spread', 'total'):
        if f'{league}/{market}' in paused:
            out[f'{market}Caution'] = True       # recent performance raises the bar; it does not erase the read
    return out


def calibrated(league, market, raw):
    k = pricing.CALIBRATION.get((league, market))
    return round(0.5 + k * (raw - 0.5), 3) if k is not None else round(raw, 3)


def rating_ranks(ratings):
    """Current model offense/defense rank within a league; No. 1 is strongest.

    Offense adds to points scored, so larger is better. Defense is the opponent-points effect,
    so smaller is better. Ties share a rank and the next rank skips the tied positions.
    """
    if not ratings:
        return {}

    def places(field, reverse):
        ordered = sorted(((float(row[field]), str(team)) for team, row in ratings.items()),
                         key=lambda item: ((-item[0] if reverse else item[0]), item[1]))
        out, previous, place = {}, None, 0
        for index, (value, team) in enumerate(ordered, 1):
            if previous is None or value != previous:
                place = index
                previous = value
            out[team] = place
        return out

    offense, defense = places('off', True), places('def', False)
    total = len(ratings)
    return {team: {'offense': offense[team], 'defense': defense[team], 'teams': total}
            for team in ratings}


def game_card(game, forecasts_v1, snapshot, names, identities, market_block=None, paused=(), values=None,
              strength=None):
    league = game['league']

    def side(key):
        team = game[key]
        return {**card_side(league, team, identities), 'score': team.get('score'),
                'strength': (strength or {}).get(str(team['id']))}

    v1 = forecasts_v1.get(game['id'])
    mkt = market(game)
    v2 = v2_summary(snapshot)
    return {'id': game['id'], 'league': league, 'week': game.get('week'), 'seasonType': game.get('seasonType'),
            'season': game.get('season'), 'kickoff': game['kickoff'], 'state': game.get('state'),
            'completed': bool(game.get('completed')), 'status': game.get('status'), 'neutral': bool(game.get('neutral')),
            'home': side('home'), 'away': side('away'), 'market': mkt,
            'v1': {'home': v1['home'], 'away': v1['away'], 'publishedAt': v1['publishedAt']} if v1 else None,
            'v2': v2, 'lean': lean(v2, mkt, league, snapshot.get('sd') if snapshot else None, paused),
            # Best captured, price-aware spread and total reads for the weekly projection sheet. These are built
            # from the same multi-book rows as the Board; no price means no highlighted value.
            'value': {kind: reader_grade(row) for kind, row in values.items()} if values else None,
            # The market as evidence beside our number, never inside it (scripts/market_read.py).
            'marketRead': market_block}


def hold_card(card):
    """A postseason game without a clear lineup check: no projected score, winner, chance, lean or value read."""
    for key in ('v2', 'lean', 'value', 'marketRead', 'upsetWatch', 'whyDiffer'):
        card[key] = None
    return card


def hold_lineup(row, game, checks):
    """Drop the model grade from a board row whose game is a postseason CFB game without a clear check."""
    block = bowl_checks.state(game, checks) if game else None
    # An adjusted game keeps graded game lines (from the adjusted margin and total), but its player projections
    # do not know who opted out, so player rows wait.
    if block and (block['held'] or (block['adjusted'] and row.get('athleteId'))):
        row['grade'] = None
        row['gradeNote'] = bowl_checks.grade_note(block, bool(row.get('athleteId'))) \
            if row.get('state') == 'open' else row.get('gradeNote')
    return row


def slate_card(card):
    """Keep slate and projection-sheet fields. Matchup files own the detailed model evidence."""
    summary = {key: value for key, value in card.items() if key != 'v1'}
    summary['whyDiffer'] = game_context.card_summary(card['whyDiffer'])
    if card['v2']:
        summary['v2'] = {key: value for key, value in card['v2'].items()
                         if key not in ('range', 'model')}
    if card['marketRead']:
        summary['marketRead'] = {'ourGap': {
            market: {key: value for key, value in read.items()
                     if key in ('percentile', 'gapsThisLargeVsClose')}
            for market, read in (card['marketRead'].get('ourGap') or {}).items() if read
        }}
    if card['value']:
        summary['value'] = {
            market: {key: value for key, value in read.items() if key not in ('chance', 'needs')}
            for market, read in card['value'].items()
        }
    return summary


def recent_form(team, league, logs, before, count=5):
    rows = [r for r in logs.get(team, []) if features.when(r['kickoff']) < before][-count:]
    out = []
    for r in reversed(rows):
        off, dfn = r['offense'], r['defense']
        pbp = off.get('pbp') or {}
        out.append({'gameId': f"{league}-{r['eventId']}", 'date': day(r['kickoff']), 'opp': r['opp'], 'home': r['home'],
                    'pf': r['pointsFor'], 'pa': r['pointsAgainst'], 'yards': off.get('yards'),
                    'yardsAllowed': dfn.get('yards'), 'plays': pbp.get('plays'),
                    'success': rnd(pbp['successes'] / pbp['successPlays'], 3) if pbp.get('successPlays') else None,
                    'turnovers': off.get('turnovers'), 'close': r['close']})
    return out


def defense_table(league, defense_logs, season, last=None):
    """Per defense: observed averages and denominators for each position/stat.

    An absent field is not a shutout. These are display summaries only; neither
    the forecast model nor the append-only result ledgers are changed here.
    """
    out = {}
    for team, rows in defense_logs.items():
        rows = [r for r in rows if r['season'] == season and r['seasonType'] == 2]
        rows = rows[-last:] if last else rows
        if not rows:
            continue
        entry = {'g': len(rows), 'coverage': {}}
        for pos, keys in ALLOWED_KEYS.items():
            entry[pos], entry['coverage'][pos] = {}, {}
            for key in keys:
                values = [(r.get('allowed', {}).get(pos) or {}).get(key) for r in rows]
                values = [v for v in values if isinstance(v, (int, float))
                          and not isinstance(v, bool) and math.isfinite(v)]
                entry[pos][key] = rnd(sum(values) / len(values)) if values else None
                entry['coverage'][pos][key] = len(values)
        out[team] = entry
    return out


def pregame(snapshots, kickoff):
    """Snapshots published before kickoff. One published after (a kickoff moved earlier) is never the forecast."""
    start = features.when(kickoff)
    return [s for s in snapshots if features.when(s['publishedAt']) < start]


def league_injuries(context):
    """Keep provider team IDs inside their league for every public injury reader."""
    out = {}
    for league in ('NFL', 'CFB'):
        teams = ((context.get('leagues') or {}).get(league) or {}).get('teams') or {}
        out[league] = {
            str(team): [{k: p.get(k) for k in ('id', 'name', 'position', 'status', 'injury', 'reportedAt')}
                        for p in data.get('players', []) if str(p.get('status', '')).lower() != 'active']
            for team, data in teams.items()
        }
    return out


def injury_roles(players, chart, now):
    """Exact athlete-ID join only; absence from a chart never means backup."""
    roles = {}
    try:
        fresh = chart and chart.get('status') == 'ok' and timedelta(0) <= now - features.when(chart['checkedAt']) <= timedelta(hours=48)
    except (KeyError, TypeError, ValueError):
        fresh = False
    if fresh:
        for slot in chart.get('rolePositions', chart.get('positions', [])):
            for p in slot.get('players') or []:
                if p.get('id') and isinstance(p.get('order'), int) and p['order'] > 0:
                    key = str(p['id'])
                    roles[key] = min(roles.get(key, p['order']), p['order'])
    return [{**p, 'depthRole': ('starter' if roles[str(p.get('id'))] == 1 else 'depth')
             if str(p.get('id')) in roles else 'unknown',
             'roleCheckedAt': chart.get('checkedAt') if fresh else None,
             'roleSource': chart.get('source') if fresh else None} for p in players]


def matchup_market_players(player_ids, player_index, game, depth_charts, now, *, final_box=None):
    """Assign quoted players using the game's final box or verified pregame depth."""
    teams = {str(game[side]['id']): game[side] for side in ('home', 'away')}
    through = min(now, features.when(game['kickoff']))
    observed = defaultdict(list)
    if game['league'] == 'NFL':
        final_box = final_box or {}
        captured = instant(final_box.get('retrievedAt'))
        if (game.get('state') == 'post'
                and f"{final_box.get('league')}-{final_box.get('eventId')}" == game.get('id')
                and captured and features.when(game['kickoff']) <= captured <= now):
            for player in final_box.get('players', []):
                athlete = str(player.get('id') or '')
                if athlete in player_ids:
                    observed[athlete].append((str(player.get('team')), player.get('name'), player.get('pos')))
        final_players = set(observed)
        for team_id, chart in depth_charts.items():
            if chart.get('status') != 'ok' or not chart.get('checkedAt'):
                continue
            try:
                age = through - features.when(chart['checkedAt'])
            except (TypeError, ValueError):
                continue
            if not timedelta(0) <= age <= timedelta(hours=48):
                continue
            for slot in chart.get('positions') or []:
                for player in slot.get('players') or []:
                    athlete = str(player.get('id') or '')
                    if athlete in player_ids and athlete not in final_players:
                        observed[athlete].append((str(team_id), player.get('name'), slot.get('group')))

    entries = []
    for athlete in player_ids:
        matches = observed.get(athlete, [])
        team_ids = {match[0] for match in matches}
        if len(team_ids) > 1:
            continue  # A conflicting source cannot assign a current team.
        if team_ids:
            team_id = next(iter(team_ids))
            team = teams.get(team_id)
            if not team:
                continue
            prior = player_index.get(athlete)
            name = (prior[1] if prior else None) or next((m[1] for m in matches if m[1]), None)
            position = next((m[2] for m in matches if m[2] in ('QB', 'RB', 'FB', 'WR', 'TE')), None)
            if name and position:
                entries.append([athlete, name, position, team_id, team.get('abbreviation') or team.get('abbr')])
        elif athlete in player_index:
            entries.append(player_index[athlete][:5])
    return sorted(entries, key=lambda entry: (entry[1] or '', entry[0]))


def matchup_first_quarter(game, player_index, shards, depth_charts, now, final_box):
    if game['league'] != 'NFL':
        return []
    teams = {str(game[side]['id']) for side in ('home', 'away')}
    cutoff = day(min(now, features.when(game['kickoff'])).isoformat())
    season = game.get('season')
    stats = ('passYds', 'cmp', 'att', 'rushYds', 'car', 'recYds', 'rec')
    players = matchup_market_players(player_index.keys(), player_index, game, depth_charts, now,
                                     final_box=final_box)
    rows = []
    for athlete, name, position, team, abbr in players:
        if team not in teams or position not in ('QB', 'RB', 'FB', 'WR', 'TE'):
            continue
        profile = shards.get(int(athlete) % SHARDS['NFL'], {}).get(athlete, {})
        logs = []
        for row in sorted(profile.get('firstQuarter', []), key=lambda row: row['date'], reverse=True):
            if row['season'] != season or row['seasonType'] != 2 or row['date'] >= cutoff:
                continue
            values = {key: row['stats'][key] for key in stats if type(row['stats'].get(key)) in (int, float)}
            if values:
                logs.append({'date': row['date'], 'opp': row['opp'], 'stats': values})
        if logs:
            rows.append({'id': athlete, 'name': name, 'team': abbr, 'logs': logs})
    return rows


def first_quarter_slate_rows(game, players):
    """Compact summaries from the same verified history as the matchup view."""
    rows = []
    for player in players:
        averages = {}
        for key in ('rec', 'rushYds', 'recYds'):
            values = [row['stats'][key] for row in player['logs'] if key in row['stats']]
            if values:
                averages[key] = [sum(values) / len(values), len(values)]
        if averages:
            rows.append({'id': player['id'], 'name': player['name'], 'team': player['team'],
                         'gameId': game['id'], 'kickoff': game['kickoff'], 'averages': averages})
    return rows


def game_detail(card, game, record, snapshots, captures, lines, picks, names, team_logs, defense, injuries, depth_charts,
                records, snap_players, now, grading, favorites=None, trends=None, reads=None, alternates=None):
    """snapshots: this game's pregame v2 snapshots, oldest first."""
    league = card['league']
    detail = dict(card)
    final = snapshots[-1] if snapshots else None
    kickoff = features.when(game['kickoff'])
    if final:
        people = {}
        for side in ('home', 'away'):
            block = final['players'].get(side) or {}
            people[side] = {'volume': block.get('volume'), 'players': [
                {**p, 'name': names.get(p['id'], p['id'])} for p in block.get('players', [])]}
        detail['forecast'] = {'publishedAt': final['publishedAt'], 'range': final['range80'],
                              'players': people,
                              'history': [{'at': s['publishedAt'], 'margin': rnd(s['margin']), 'total': rnd(s['total']),
                                           **({'late': True} if s.get('late') else {})}
                                          for s in snapshots]}
    capture = captures[-1] if captures else None
    if capture:
        detail['props'] = {'capturedAt': capture['retrievedAt'], 'lines': capture['lines'],
                           'source': capture['source'], 'provider': capture['provider']}
    detail['market'] = card['market']
    detail['marketHistory'] = [{'at': h.get('retrievedAt'), 'spread': number(h.get('spread')), 'total': number(h.get('total')),
                                'phase': h.get('phase')} for h in game.get('marketHistory') or []]
    detail['teams'] = {}
    for side in ('home', 'away'):
        team = card[side]['id']
        opponent = card['away' if side == 'home' else 'home']['id']
        # The captured depth-chart store is NFL-only; ESPN IDs repeat across leagues.
        chart = depth_charts.get(team) if league == 'NFL' else None
        unavailable = {str(p.get('id')) for p in injuries.get(team, [])
                       if re.search(r'out|doubtful|suspension|injured reserve|physically unable',
                                    str(p.get('status', '')), re.I)}
        unavailable.update(str(player.get('id')) for slot in (chart or {}).get('positions') or []
                           for player in slot.get('players') or []
                           if (player.get('availability') or {}).get('unavailable'))
        forecast_side = (((detail.get('forecast') or {}).get('players') or {}).get(side) or {})
        if forecast_side.get('players'):
            forecast_side['players'] = [player for player in forecast_side['players']
                                        if str(player.get('id')) not in unavailable]
        usage = {}
        if game.get('league') == 'NFL' and not card.get('completed') and chart:
            for slot in chart.get('positions') or []:
                for index, player in enumerate(slot.get('players') or []):
                    if str(player.get('id')) not in unavailable:
                        continue
                    next_player = next((p for p in slot['players'][index + 1:]
                                        if str(p.get('id')) not in unavailable), None)
                    if next_player:
                        summary = depth_role_usage(records, snap_players, team, slot.get('group'), index + 1,
                                                   game['kickoff'], game.get('season'), next_player.get('id'))
                        if summary:
                            usage[str(player.get('id'))] = summary
        detail['teams'][side] = {'form': recent_form(team, league, team_logs, kickoff),
                                 'defense': defense.get(team), 'opponentDefense': defense.get(opponent),
                                 'injuries': injury_roles(injuries.get(team, []), chart, now), 'depthChart': chart,
                                 'depthUsage': usage}
    detail['lines'] = [l for l in lines if l.get('gameId') == card['id'] and not l.get('gameMarket')]
    detail['picks'] = [p for p in picks if p.get('gameId') == card['id']]
    detail['favoriteLines'] = favorites or []
    available = {str(p['id']) for side in ('home', 'away')
                 for p in (((detail.get('forecast') or {}).get('players') or {}).get(side) or {}).get('players', [])}
    detail['alternateLines'] = [r for r in alternates or [] if str(r.get('athleteId')) in available]
    detail['modelReads'] = reads or []
    detail['seasonTrends'] = trends or []
    for row in detail['modelReads'] + detail['favoriteLines']:
        if row.get('stat') in ('passYds', 'att', 'cmp', 'recYds', 'rec'):
            row['qbNews'] = qb_news(injuries.get(str(row.get('team')), [])) or None
            if row.get('qbNews') and row.get('comparison'):
                row['comparison'] += ' QB news: ' + row['qbNews'] + '.'
    detail['scorerResearch'] = research_views.scorer_research(
        game, detail.get('forecast'), records, names, now, injuries=injuries)
    detail['researchStatus'] = {'moneyline': 'Winner research only; moneyline value not calibrated.',
                               'teamTotals': 'Research trial only; no validated public team-total prices.',
                               'touchdowns': 'Scoring opportunities, not TD probabilities or priced recommendations.'}
    if record:
        detail['final'] = {'home': record['home']['score'], 'away': record['away']['score'],
                           'periods': {'home': record['home'].get('periods'), 'away': record['away'].get('periods')},
                           'close': (record.get('market') or {}).get('close'), 'open': (record.get('market') or {}).get('open'),
                           'provider': (record.get('market') or {}).get('provider'),
                           'leaders': leaders(record, names), 'source': record['sources']['page']}
        detail['grades'] = grading.get(card['id'], [])
    return detail


def leaders(record, names):
    """Top passer, rushers and receivers from the stored box score."""
    out = []
    players = record['players']
    for key, label, count in (('passYds', 'passing', 1), ('rushYds', 'rushing', 2), ('recYds', 'receiving', 3)):
        for team in (record['away']['id'], record['home']['id']):
            best = sorted((p for p in players if p.get('team') == team and p.get(key)), key=lambda p: -p[key])[:count]
            for p in best:
                out.append({'id': p['id'], 'name': p.get('name') or names.get(p['id'], p['id']), 'team': team,
                            'pos': p.get('pos'), 'kind': label,
                            'line': {k: p[k] for k in ('cmp', 'att', 'passYds', 'passTD', 'int', 'car', 'rushYds',
                                                       'rushTD', 'rec', 'tgt', 'recYds', 'recTD') if k in p}})
    return out


# ------------------------------------------------------------------ players and teams

LEADER_KEYS = ('passYds', 'rushYds', 'recYds', 'rec')


def season_leaders(logs, index, season):
    """This season's top eight in a few headline stats, so the players page can be browsed.

    Regular season only, and only what the box-score store already holds.
    """
    totals, games = defaultdict(lambda: defaultdict(float)), defaultdict(int)
    for pid, rows in logs.items():
        for r in rows:
            if r['season'] != season or r.get('seasonType') != 2:
                continue
            games[pid] += 1
            for key in LEADER_KEYS:
                value = r['stats'].get(key)
                if isinstance(value, (int, float)):
                    totals[pid][key] += value
    meta = {row[0]: row for row in index}
    out = {}
    for key in LEADER_KEYS:
        ranked = sorted((pid for pid in totals if totals[pid].get(key) and pid in meta),
                        key=lambda pid: -totals[pid][key])[:8]
        out[key] = [[pid, meta[pid][1], meta[pid][4] or meta[pid][2] or '', round(totals[pid][key], 1), games[pid]]
                    for pid in ranked]
    return out


def build_players(league, records, snaps, teams_meta, trends=None):
    logs = features.player_logs(records)
    index, shards = [], defaultdict(dict)
    first_quarter = defaultdict(list)
    for g in records:
        if g.get('league') != 'NFL':
            continue
        for player in g.get('players', []):
            pid = player['id']
            if pid in g.get('firstQuarter', {}):
                first_quarter[pid].append({
                    'eventId': g['eventId'], 'date': day(g['kickoff']), 'season': g['season'],
                    'seasonType': g['seasonType'], 'team': player['team'],
                    'opp': g['away']['id'] if player['team'] == g['home']['id'] else g['home']['id'],
                    'stats': g['firstQuarter'][pid], 'source': g.get('quarterSource', g['sources']['page']),
                    'checkedAt': g.get('quarterCapturedAt', g['retrievedAt'])})
    trend_contexts = defaultdict(dict)
    for row in trends or []:
        if row.get('league') != league or row.get('kind') != 'main' or not row.get('athleteId'):
            continue
        key = (row.get('gameId'), row.get('stat'), number(row.get('line')), row.get('direction'))
        trend_contexts[str(row['athleteId'])][key] = {
            field: row.get(field) for field in ('gameId', 'kickoff', 'stat', 'line', 'direction', 'dvp',
                                                'vsQuality', 'opponentAdjustment', 'includesPriorSeason')}
    latest_season = max((g['season'] for g in records), default=None)
    for pid, rows in logs.items():
        # A corrected/partial box-score line can omit the athlete name even
        # when an earlier row identified the same ESPN athlete. The old
        # last-row name check dropped that athlete's entire profile, while
        # the matchup chart still showed their history and linked to a 404.
        # Keep the newest game for team/date and the newest available
        # identity for display. Sorting here also makes the public directory
        # independent of caller order.
        rows = sorted(rows, key=lambda r: (r.get('kickoff') or '', r.get('eventId') or ''))
        last = rows[-1]
        name = next((r['name'] for r in reversed(rows) if r.get('name')), None) or f'Player {pid}'
        pos = next((r['pos'] for r in reversed(rows) if r.get('pos')), None)
        if last['season'] < latest_season - 1:
            continue
        table = []
        for r in rows:
            stats = dict(r['stats'])
            if league == 'NFL' and r['eventId'] in snaps and pid in snaps[r['eventId']]:
                stats['snaps'], stats['snapPct'] = snaps[r['eventId']][pid]
            table.append([r['eventId'], day(r['kickoff']), r['season'], r['week'], r['seasonType'], r['team'], r['opp'],
                          1 if r['home'] is True else 0 if r['home'] is False else -1]
                         + [stats.get(k) for k in LOG_KEYS])
        team = last['team']
        index.append([pid, name, pos, team, teams_meta.get((league, team), {}).get('abbr'), day(last['kickoff']), len(rows)])
        upcoming = list(trend_contexts.get(str(pid), {}).values())
        shards[int(pid) % SHARDS[league]][pid] = {'name': name, 'pos': pos, 'rows': table,
                                                  'upcomingTrends': upcoming,
                                                  'firstQuarter': first_quarter.get(pid, [])}
    index.sort(key=lambda row: (row[1] or '', row[0]))
    return index, shards, season_leaders(logs, index, latest_season), latest_season


def basketball_projection(rows, season=None):
    """Transparent current-season player baseline for basketball research.

    The estimate is role-aware but intentionally simple: recent and season
    per-minute production multiplied by recent median minutes. It is never a
    win probability, price edge or automatic pick. Thin and unstable roles are
    labeled so the browser can keep them out of an edge shortlist.
    """
    if season is None:
        season = max((row.get('season') for row in rows if row.get('seasonType') == 2
                      and isinstance(row.get('season'), int)), default=None)
    games = [row for row in rows if row.get('season') == season and row.get('seasonType') == 2
             and isinstance(row.get('stats', {}).get('min'), (int, float))
             and row['stats']['min'] > 0]
    if len(games) < 3:
        return {'status': 'held', 'reason': 'Fewer than three current-season appearances', 'games': len(games)}
    recent = games[-5:]
    minutes = [row['stats']['min'] for row in recent]
    projected_minutes = .65 * statistics.median(minutes[-3:]) + .35 * statistics.median(minutes)
    if projected_minutes < 10:
        return {'status': 'held', 'reason': 'Recent role is below ten minutes', 'games': len(games)}
    swing = max(minutes) - min(minutes)
    status = 'ready' if len(games) >= 5 and swing <= 12 else 'early'
    reason = None if status == 'ready' else ('Recent minutes are volatile' if swing > 12
                                              else 'Only three or four current-season appearances')
    estimates = {}
    for key in ('pts', 'reb', 'ast', 'fg3m', 'pra', 'pa', 'pr', 'ra'):
        season_rows = [row for row in games if isinstance(row.get('stats', {}).get(key), (int, float))]
        recent_rows = [row for row in recent if isinstance(row.get('stats', {}).get(key), (int, float))]
        season_minutes = sum(row['stats']['min'] for row in season_rows)
        recent_minutes = sum(row['stats']['min'] for row in recent_rows)
        if len(recent_rows) < 3 or season_minutes <= 0 or recent_minutes <= 0:
            continue
        season_rate = sum(row['stats'][key] for row in season_rows) / season_minutes
        recent_rate = sum(row['stats'][key] for row in recent_rows) / recent_minutes
        estimates[key] = round(projected_minutes * (.6 * recent_rate + .4 * season_rate), 1)
    if not estimates:
        return {'status': 'held', 'reason': 'Current box scores do not support a projection', 'games': len(games)}
    recent_values = {key: round(sum(row['stats'][key] for row in recent
                                    if isinstance(row.get('stats', {}).get(key), (int, float))) /
                                len([row for row in recent
                                     if isinstance(row.get('stats', {}).get(key), (int, float))]), 1)
                     for key in estimates
                     if any(isinstance(row.get('stats', {}).get(key), (int, float)) for row in recent)}
    return {'status': status, 'reason': reason, 'games': len(games),
            'minutes': round(projected_minutes, 1), 'values': estimates,
            'recent': recent_values, 'recentMinutes': [row['stats']['min'] for row in recent]}


def build_basketball_players(records, league='NBA'):
    """Build an NBA or CBB player directory from stored official boxes.

    Recommendations and comparison rows use these same box-score inputs. The
    directory never makes a browser-side data request to a third party.
    """
    league = str(league).upper()
    if league not in ('NBA', 'CBB'):
        raise ValueError('Unsupported basketball player directory')
    logs = defaultdict(list)
    for game in sorted(records, key=lambda row: (row.get('kickoff') or '', row.get('eventId') or '')):
        teams = {str(team): data for team, data in (game.get('teams') or {}).items()}
        for player in game.get('players') or []:
            team = str(player.get('team') or '')
            if player.get('dnp') or team not in teams or not player.get('id'):
                continue
            opponent = next((other for other in teams if other != team), None)
            if opponent is None:
                continue
            stats = {key: value for key, value in (player.get('stats') or {}).items()
                     if key in NBA_LOG_KEYS and isinstance(value, (int, float)) and not isinstance(value, bool)}
            logs[str(player['id'])].append({
                'eventId': str(game.get('eventId') or '').removeprefix(league + '-'),
                'kickoff': game.get('kickoff'), 'season': game.get('season'),
                'seasonType': game.get('seasonType'), 'team': team, 'opp': opponent,
                'home': bool(teams[team].get('home')), 'name': player.get('name'),
                'pos': player.get('pos'), 'stats': stats,
                'teamAbbr': teams[team].get('abbr'), 'oppAbbr': teams[opponent].get('abbr'),
            })
    latest_season = max((row.get('season') for rows in logs.values() for row in rows
                         if isinstance(row.get('season'), int)), default=None)
    latest_game = max((row['kickoff'] for rows in logs.values() for row in rows), default=None)
    history_cutoff = boxscores.instant(latest_game) - timedelta(days=30) if latest_game else None
    index, shards = [], defaultdict(dict)
    for pid, rows in logs.items():
        rows.sort(key=lambda row: (row.get('kickoff') or '', row.get('eventId') or ''))
        last = rows[-1]
        if latest_season is not None and last.get('season', 0) < latest_season - 1:
            continue
        name = next((row.get('name') for row in reversed(rows) if row.get('name')), None) or f'Player {pid}'
        pos = next((row.get('pos') for row in reversed(rows) if row.get('pos')), None)
        table = [[row['eventId'], day(row['kickoff']), row.get('season'), 0, row.get('seasonType'),
                  row['team'], row['opp'], 1 if row.get('home') else 0, row.get('oppAbbr')]
                 + [row['stats'].get(key) for key in NBA_LOG_KEYS] for row in rows]
        team = last['team']
        team_abbr = next((row.get('teamAbbr') for row in reversed(rows) if row.get('teamAbbr')), None)
        projection = basketball_projection(rows, latest_season)
        summary = projection if projection and projection.get('status') != 'held' else None
        entry = [pid, name, pos, team, team_abbr, day(last['kickoff']), len(rows), summary]
        # Recent history can still be useful when the projection is held.
        if summary is None and history_cutoff and boxscores.instant(last['kickoff']) >= history_cutoff:
            minutes = [row['stats']['min'] for row in rows if row['team'] == team
                       and row['season'] == latest_season and row['seasonType'] == 2
                       and row['stats'].get('min', 0) > 0]
            if minutes:
                entry.append(minutes[-3:])
        index.append(entry)
        shards[int(pid) % SHARDS[league]][pid] = {'name': name, 'pos': pos, 'rows': table,
                                                  **({'projection': projection} if projection else {})}
    index.sort(key=lambda row: (row[1] or '', row[0]))
    return index, shards, latest_season


def build_nba_players(records):
    return build_basketball_players(records, 'NBA')


def write_player_shards(league, index, shards, season, keys):
    """Include the directory fields a direct player chart needs in each history shard."""
    directory = {str(player[0]): [player[3], player[4]] for player in index}
    for shard, players in shards.items():
        write(OUT / 'players' / league / f'{shard}.json', {
            'keys': list(keys), 'players': players, 'season': season,
            'directory': {pid: directory[pid] for pid in players},
        })


def matchup_player_rows(index):
    by_team = defaultdict(list)
    for player in index:
        by_team[str(player[3])].append(player)
    return by_team


def football_position_games(game, records, snap_players, now):
    """Last five stored regular-season games for each defense, before this matchup."""
    cutoff = min(now, features.when(game['kickoff']))
    result = {}
    for side in ('away', 'home'):
        defense = game[side]['id']
        history = [box for box in records if box['season'] == game['season'] and box['seasonType'] == 2
                   and defense in (box['home']['id'], box['away']['id']) and features.when(box['kickoff']) < cutoff]
        games = []
        for box in sorted(history, key=lambda b: features.when(b['kickoff']), reverse=True)[:5]:
            offense = box['away'] if box['home']['id'] == defense else box['home']
            nfl = game['league'] == 'NFL'
            snaps = snap_players.get(box['eventId'], {}) if nfl else {}
            players = []
            # Include an NFL skill player with recorded offensive snaps even if he had no box-score line.
            lines = {p['id']: p for p in box['players'] if p.get('team') == offense['id']}
            participants = dict(lines)
            for pid, snap in snaps.items():
                if snap.get('team') == offense['id'] and snap.get('snaps', 0) > 0:
                    participants.setdefault(pid, snap)
            for pid, player in participants.items():
                snap = snaps.get(pid, {})
                if snap.get('team') != offense['id']:
                    snap = {}
                pos = player.get('pos') or snap.get('pos')
                if pos not in ('QB', 'RB', 'FB', 'WR', 'TE', 'K', 'PK') or not player.get('name'):
                    continue
                stats = {}
                if pid in lines:
                    stats.update({k: player[k] for k in LOG_KEYS if isinstance(player.get(k), (int, float))})
                    stats.update(features.unified(player, game['league'], box.get('quality', {}).get('plays') == 'ok'))
                    if 'rushTD' in stats or 'recTD' in stats:
                        stats['anyTD'] = stats.get('rushTD', 0) + stats.get('recTD', 0)
                if snap:
                    stats.update(snaps=snap['snaps'], snapPct=snap['pct'])
                players.append({'name': player['name'], 'position': pos, 'stats': stats})
            games.append({'event': box['eventId'], 'date': day(box['kickoff']),
                          'team': offense.get('abbreviation') or offense['id'], 'players': players})
        result[defense] = games
    return result


def opponent_position_games(records, season):
    """Index regular-season box scores by the team that faced the listed players."""
    history = defaultdict(list)
    for box in records:
        if box.get('season') != season or box.get('seasonType') != 2:
            continue
        teams = box.get('teams') or {}
        if len(teams) != 2 or not box.get('kickoff'):
            continue
        appearances = [p for p in box['players'] if not p.get('dnp')]
        for defending, attacking in (tuple(teams), tuple(reversed(teams))):
            opponents = [p for p in appearances if p.get('team') == attacking and p.get('name')]
            if not opponents:
                continue
            history[defending].append({
                'event': str(box['eventId']).split('-')[-1], 'kickoff': box['kickoff'], 'date': day(box['kickoff']),
                'team': teams[attacking].get('abbr'),
                'defenders': [p['name'] for p in appearances if p.get('team') == defending and p.get('name')],
                'players': [{'name': p['name'], 'position': p.get('group') or p.get('pos'),
                             'stats': {k: p['stats'][k] for k in ('pts', 'reb', 'ast', 'fg3m', 'pra', 'pa', 'pr', 'ra', 'min')
                                       if isinstance((p.get('stats') or {}).get(k), (int, float))}}
                            for p in opponents],
            })
    for games in history.values():
        games.sort(key=lambda g: instant(g['kickoff']), reverse=True)
    return history


def keep_pregame_projections(overview, scoreboard, path, now):
    """Carry only the last published numbers for the same teams and tip through the game."""
    previous = read(path, {}) if path else {}
    snapshots = {}
    schedule = {g['id']: g for g in (scoreboard or {}).get('games', [])}
    listed = {g['id']: g for g in overview['games']}
    extra = []
    for gid, game in (schedule | listed).items():
        tip = instant(game.get('kickoff'))
        teams = [(game.get('teams', {}).get(side) or {}).get('id') for side in ('away', 'home')]
        if not tip or not all(teams) or tip < now - timedelta(days=2):
            continue
        key = [stamp(tip), *map(str, teams)]
        status = game.get('status', 'scheduled')
        if status in ('postponed', 'cancelled', 'canceled'):
            continue
        if now < tip and status == 'scheduled':
            if game.get('projection') and not game.get('hold'):
                game['projectedAt'] = overview['generatedAt']
                snapshots[gid] = dict(match=key, at=game['projectedAt'], projection=game['projection'])
            continue
        saved = previous.get(gid, {})
        at = instant(saved.get('at'))
        if saved.get('match') != key or not at or not at < tip or at > now:
            continue
        snapshots[gid] = saved
        if gid not in listed:
            game = {k: game[k] for k in ('id', 'kickoff', 'teams', 'status', 'statusDetail', 'scores') if k in game}
            extra.append(game)
        game.update(projectedAt=saved['at'], projection=saved['projection'])
    if extra:
        overview['startedGames'] = extra
    if path:
        write(path, snapshots)


def short_lists(nba, overview, boxes, cards, league_data, injuries, picks, now):
    """({NBA game: with/without table and line history}, the Favorite lines list). See scripts/best_lines.py."""
    import best_lines
    import book_gaps
    plain = best_lines.football.plain
    tonight = [game for game in overview['games'] if (game.get('status') or 'scheduled') == 'scheduled'
               and instant(game['kickoff']) > now]
    season = now.year + (now.month > 6)
    regulars, rosters = best_lines.history(boxes, season)
    quotes = defaultdict(list)
    for path in (DATA / 'nba-capture/quotes').glob('*.jsonl'):
        for row in boxscores.read_store(path):
            quotes[f"NBA-{row['eventId']}"].append(row)
    extras = {game['id']: {'without': best_lines.without_table(game, regulars, rosters),
                           'lineHistory': best_lines.line_history(quotes.get(game['id'], []))} for game in tonight}
    by_id = {card['id']: card for card in cards}

    def player(name, game_id):
        game = by_id.get(game_id)
        if not game:
            return None
        sides = {str(game[side]['id']) for side in ('away', 'home')}
        for pid, rows in league_data[game_id[:3]]['player_logs'].items():
            mine = [row for row in rows if row.get('season') == game.get('season') and row.get('seasonType') == 2]
            if mine and str(mine[-1].get('team')) in sides and plain(mine[-1].get('name')) == plain(name):
                return pid, mine
        return None

    def listed(game, name):
        teams = injuries.get(game['league']) or {}
        hurt = [row.get('name') for side in ('away', 'home') for row in teams.get(str(game[side]['id'])) or []]
        note = plain((game.get('bowlCheck') or {}).get('note'))
        return plain(name) in {plain(who) for who in hurt} or plain(name) in note

    found = best_lines.basketball(nba['playerProps']['rows'], tonight, boxes, season, now,
                                  best_lines.recent_quotes(now, {game['id'][4:] for game in tonight}))
    found += best_lines.gridiron(book_gaps.board(now), cards, player, now, listed)
    return extras, best_lines.choose(found, picks, now, day)


# The ACC, Big 12, Big Ten and SEC come from the stored football list (ESPN shares team ids); these are the rest.
HOOPS_POWER = {'41', '46', '87', '156', '222', '269', '305', '2086', '2250', '2507', '2550', '2599', '2752'}    # Big East, Gonzaga, Notre Dame


def mark_big_games(games):
    """Power-conference college games lead the board; the small-school slate folds up under them (owner, Dec 30)."""
    conferences = read(DATA / 'team-conferences-cfb.json', {}).get('teams') or {}

    def power(team):
        return str(team.get('id')) in HOOPS_POWER or conferences.get(str(team.get('id'))) in ('1', '4', '5', '8')

    for game in games:
        count = sum(power(game['teams'][side]) for side in ('away', 'home'))
        if count:
            game['big'] = count + (.5 if abs((game.get('projection') or {}).get('margin') or 99) <= 10 else 0)


def write_basketball_matchups(league, overview, scoreboard, index, picks, position_games=None, histories=None, extras=None):
    by_team = matchup_player_rows(index)
    open_picks = defaultdict(list)
    for pick in picks:
        if pick.get('posted') and not pick.get('result') and pick.get('athleteId'):
            open_picks[pick['gameId']].append({
                field: pick[field] for field in ('league', 'gameId', 'posted', 'athleteId',
                                                 'market', 'line', 'book', 'direction', 'odds')
            })
    games = {game['id']: (game, False) for game in (scoreboard or {}).get('games', []) if game.get('id')}
    games.update({game['id']: (game, True) for game in (*overview['games'], *overview.get('startedGames', []))})
    priced = set(overview.get('matchupPropEvents', []))
    for game_id, (game, research) in games.items():
        if not re.fullmatch(fr'{league}-[0-9]+', game_id):
            continue
        teams = game.get('teams') or {}
        if not all(teams.get(side) for side in ('away', 'home')):
            continue
        team_ids = {str(teams[side].get('id')) for side in ('away', 'home')}
        recent = {}
        if position_games and game.get('kickoff') and (game.get('status') or 'scheduled') == 'scheduled':
            cutoff = instant(game['kickoff'])
            if cutoff:
                for team in team_ids:
                    recent[team] = [box for box in position_games.get(team, [])
                                    if instant(box['kickoff']) < cutoff][:5]
        values = recent_box_values(histories or {}, {str(entry[0]) for team in team_ids for entry in by_team[team]},
                                   instant(game.get('kickoff')))
        write(OUT / 'games' / f'{game_id}.json', {
            'game': game, 'research': research, 'generatedAt': overview['generatedAt'],
            **({'recentValues': values} if values else {}),
            'players': [entry for team in sorted(team_ids) for entry in by_team[team]],
            **({'positionGames': recent} if recent else {}),
            **{key: value for key, value in ((extras or {}).get(game_id) or {}).items() if value},
            'picks': open_picks[game_id],
            'matchupPropEvents': [game_id[4:]] if game_id[4:] in priced else [],
        })


def validate_player_coverage(league, charts, index, shards):
    """Every linked matchup-chart athlete with history must have a player page.

    This is a build-time product invariant, not a feed-quality claim. It keeps
    an incomplete directory from publishing a player card whose click ends at
    "Player not found".
    """
    indexed = {str(row[0]) for row in index}
    sharded = {str(pid) for players in shards.values() for pid in players}
    missing = sorted({str(player.get('id')) for player in charts.get('players', [])
                      if player.get('rows') and (str(player.get('id')) not in indexed
                                                 or str(player.get('id')) not in sharded)})
    if missing:
        sample = ', '.join(missing[:10])
        raise RuntimeError(f'{league} player coverage missing {len(missing)} linked profiles: {sample}')
    return len(indexed)


def build_player_charts(league, games, forecasts, player_logs, season, lines, now):
    """Compact current-slate player histories for the visual cheat sheet.

    The full directory remains sharded for player pages.  This payload only keeps
    players in the latest pregame role forecast for an upcoming game, their
    current regular-season rows, and one current main line per stat.  That makes
    a college slate practical on a phone without another request or data feed.
    """
    games = sorted((g for g in games if g.get('league') == league and g.get('state') == 'pre'
                    and features.when(g['kickoff']) > now), key=lambda g: (g['kickoff'], g['id']))
    game_ids = {g['id'] for g in games}
    word_to_key = {word: key for key, word in pricing.WORDS.items()}
    current_lines = {}
    state_rank = {'open': 0, 'reference': 1, 'unpriced': 2}
    for row in lines:
        if row.get('gameId') not in game_ids or not row.get('athleteId') or row.get('state') not in state_rank:
            continue
        key = row.get('stat') or word_to_key.get(str(row.get('market') or '').lower())
        if key not in LOG_KEYS:
            continue
        slot = (row['gameId'], str(row['athleteId']), key)
        prior = current_lines.get(slot)
        score = (state_rank[row['state']], -int(instant(row.get('observedAt')).timestamp()) if instant(row.get('observedAt')) else 0)
        prior_score = (state_rank[prior['state']], -int(instant(prior.get('observedAt')).timestamp()) if instant(prior.get('observedAt')) else 0) if prior else None
        if prior is None or score < prior_score:
            current_lines[slot] = row

    projection_key = {value: key for key, value in pricing.PROJECTED.items()}
    roster = defaultdict(list)
    for pid, rows in player_logs.items():
        latest = next((r for r in reversed(rows) if r.get('season') == season and r.get('seasonType') == 2), None)
        if latest and latest.get('team') is not None and latest.get('pos') in {'QB', 'RB', 'FB', 'WR', 'TE', 'PK'}:
            roster[str(latest['team'])].append({'id': str(pid), 'name': latest.get('name'), 'pos': latest.get('pos')})
    out_games, out_players = [], []
    seen = set()
    for game in games:
        snapshot = (pregame(forecasts.get(game['id'], []), game['kickoff']) or [None])[-1]
        if not snapshot:
            continue
        out_games.append({'id': game['id'], 'kickoff': game['kickoff'], 'day': day(game['kickoff']),
                          'away': {k: game['away'].get(k) for k in ('id', 'name', 'abbreviation', 'color', 'alternateColor')},
                          'home': {k: game['home'].get(k) for k in ('id', 'name', 'abbreviation', 'color', 'alternateColor')}})
        for side in ('away', 'home'):
            team = str(game[side]['id'])
            opponent = str(game['home' if side == 'away' else 'away']['id'])
            projected = (((snapshot.get('players') or {}).get(side) or {}).get('players') or [])
            qb_change = role_sanity.quarterback_change(projected, player_logs, team, season, league, game['kickoff'])
            projected_ids = {str(player.get('id')) for player in projected}
            active = list(projected) + [player for player in roster.get(team, []) if str(player.get('id')) not in projected_ids]
            for forecast in active:
                pid = str(forecast.get('id') or '')
                if not pid or (game['id'], pid) in seen:
                    continue
                seen.add((game['id'], pid))
                log_rows = player_logs.get(pid, [])
                history = []
                for record in log_rows:
                    if record.get('season') != season or record.get('seasonType') != 2 \
                            or features.when(record['kickoff']) >= min(now, features.when(game['kickoff'])):
                        continue
                    values = {key: record['stats'][key] for key in LOG_KEYS
                              if isinstance(record.get('stats', {}).get(key), (int, float))
                              and not isinstance(record['stats'][key], bool) and math.isfinite(record['stats'][key])}
                    if values:
                        history.append({'date': day(record['kickoff']), 'opp': str(record['opp']),
                                        'home': 1 if record.get('home') is True else 0 if record.get('home') is False else -1,
                                        'stats': values})
                # Keep the complete observed regular season. A rolling-window
                # control must never silently shorten the Season sample.
                history.sort(key=lambda row: row['date'])
                projections = {}
                under_review = []
                for source, key in projection_key.items():
                    value = forecast.get(source)
                    if isinstance(value, (list, tuple)) and value and isinstance(value[0], (int, float)):
                        caution = role_sanity.assess(forecast, log_rows, team, key, season)
                        if caution or role_sanity.affected_by_qb_change(pid, forecast.get('pos'), key, qb_change):
                            under_review.append(key)
                        else:
                            projections[key] = round(value[0], 1)
                player_lines = {}
                for key in LOG_KEYS:
                    row = current_lines.get((game['id'], pid, key))
                    if row:
                        player_lines[key] = {k: row.get(k) for k in ('line', 'odds', 'book', 'direction', 'state', 'observedAt', 'pair')
                                             if k != 'pair' or row.get('pair')}
                if not history and not projections and not player_lines:
                    continue
                quote = next((current_lines.get((game['id'], pid, key)) for key in LOG_KEYS
                              if current_lines.get((game['id'], pid, key))), None)
                name = forecast.get('name') or next((r.get('name') for r in reversed(log_rows) if r.get('name')), None) \
                    or (quote or {}).get('player') or f'Player {pid}'
                pos = forecast.get('pos') or next((r.get('pos') for r in reversed(log_rows) if r.get('pos')), None) \
                    or (quote or {}).get('position')
                out_players.append({'id': pid, 'name': name, 'pos': pos,
                                    'team': team, 'opp': opponent, 'gameId': game['id'], 'side': side,
                                    'rows': history, 'projection': projections, 'underReview': under_review,
                                    'lines': player_lines})
    return {'generatedAt': stamp(now), 'season': season, 'keys': list(LOG_KEYS),
            'games': out_games, 'players': out_players}


KVB_STATS = {'recYds', 'rushYds', 'passYds', 'rec', 'car', 'cmp', 'att'}
KVB_FLOORS = {'recYds': 15.5, 'rushYds': 15.5, 'passYds': 100, 'rec': 1.5,
              'car': 5.5, 'cmp': 10.5, 'att': 15.5}


def build_kvb_charts(charts, lines, picks, now):
    """Only the history Today needs for its three Kook-vs-Book cards.

    The full player-chart payload can be hundreds of kilobytes (and much larger
    for college). Today must not download that directory to draw three small
    charts. Keep every player who can honestly enter the shortlist plus any open
    official prop, then retain only stats each player can show on a card.
    """
    official = {(p.get('gameId'), str(p.get('athleteId'))) for p in picks
                if p.get('athleteId') and not p.get('result') and not p.get('historicalImport')
                and features.when(p.get('kickoff')) > now}
    eligible = defaultdict(set)
    for row in lines:
        stat, grade = row.get('stat'), row.get('grade') or {}
        key = (row.get('gameId'), str(row.get('athleteId') or ''))
        if (row.get('state') != 'open' or not key[1] or stat not in KVB_STATS
                or row.get('roleSuspect') or row.get('priceSuspect')):
            continue
        if key in official:
            eligible[key].add(stat)
            continue
        line, projection = row.get('line'), grade.get('projection')
        if (grade.get('calibrated') is not True or grade.get('thin') or grade.get('limited')
                or not isinstance(line, (int, float)) or line < KVB_FLOORS[stat]):
            continue
        if not isinstance(projection, (int, float)):
            eligible[key].add(stat)
            continue
        if grade.get('performanceCaution'):
            continue
        direction = str(row.get('direction') or '').lower()
        if (direction == 'under' and projection >= line) or (direction != 'under' and projection <= line):
            continue
        ratio = abs(projection - line) / max(abs(line), 1)
        tier, edge = grade.get('view') or grade.get('tier'), grade.get('edge')
        has_value = tier in {'lean', 'strong'} and isinstance(edge, (int, float)) and edge > 0
        if ratio > 1 or (ratio > .5 and not has_value):
            continue
        eligible[key].add(stat)
    players = []
    for player in charts.get('players') or []:
        stats = eligible.get((player.get('gameId'), str(player.get('id'))))
        if not stats:
            continue
        rows = []
        for row in player.get('rows') or []:
            values = {stat: value for stat, value in (row.get('stats') or {}).items() if stat in stats}
            if values:
                rows.append({'date': row.get('date'), 'stats': values})
        players.append({key: player.get(key) for key in ('gameId', 'id', 'side')} | {'rows': rows})
    return {'generatedAt': stamp(now), 'players': players}


def build_teams(league, records, team_logs, defense_logs, teams_meta, identities, current):
    fbs = {team for team, rows in team_logs.items() if sum(1 for r in rows if r['season'] >= current - 1) >= 8} \
        if league == 'CFB' else set(team_logs)
    directory = {}
    for team in sorted(team_logs):
        meta = teams_meta.get((league, team), {})
        directory[team] = {'abbr': meta.get('abbr'), 'name': meta.get('name'), 'short': meta.get('short'),
                           'color': color(league, meta.get('abbr'), identities), 'fbs': team in fbs}
    table = {'season': current, 'rows': defense_table(league, defense_logs, current),
             'last5': defense_table(league, defense_logs, current, 5),
             'prior': {'season': current - 1, 'rows': defense_table(league, defense_logs, current - 1)}}
    files = {}
    for team in fbs:
        games = [{'gameId': f"{league}-{r['eventId']}", 'date': day(r['kickoff']), 'season': r['season'], 'week': r['week'],
                  'seasonType': r['seasonType'], 'opp': r['opp'], 'home': r['home'], 'pf': r['pointsFor'],
                  'pa': r['pointsAgainst'], 'close': r['close'],
                  'off': {k: r['offense'].get(k) for k in ('yards', 'passYds', 'rushYds', 'turnovers', 'plays')},
                  'def': {k: r['defense'].get(k) for k in ('yards', 'passYds', 'rushYds', 'turnovers')}}
                 for r in team_logs[team] if r['season'] >= current - 1]
        allowed = [{'gameId': f"{league}-{r['eventId']}", 'date': day(r['kickoff']), 'season': r['season'],
                    'week': r['week'], 'opp': r['opp'], 'allowed': r['allowed']}
                   for r in defense_logs.get(team, []) if r['season'] >= current - 1]
        files[team] = {'id': team, **directory[team], 'games': games, 'defense': allowed}
    return {'teams': directory, 'defense': table}, files


# Research benchmarks, not sportsbook lines or betting probabilities.
QUARTER_FAMILIES = (('att', 'cmp', 'passYds'), ('car', 'rushYds'), ('rec', 'recYds'))
QUARTER_BENCHMARKS = {'passYds': (25, 50, 75), 'cmp': (3, 5), 'att': (5, 8),
                      'rushYds': (5, 10, 20), 'car': (2, 4), 'recYds': (5, 10, 20), 'rec': (1, 2)}


def quarter_defenses(records, season, now):
    """Observed position totals per defensive game, never full-game DVP/probability.

    A game enters a stat family only if every official participant has a known
    position and reconciled quarter family. Missing families never become zero.
    Rank only a complete32-team cohort with at least5 games per defense.
    """
    families = QUARTER_FAMILIES
    samples = defaultdict(dict)
    teams = set()
    for record in records:
        if record.get('league') != 'NFL' or record.get('season') != season or record.get('seasonType') != 2 \
                or features.when(record['kickoff']) >= now \
                or not instant(record.get('quarterCapturedAt') or record.get('retrievedAt')) \
                or instant(record.get('quarterCapturedAt') or record.get('retrievedAt')) > now:
            continue
        ids = {str(record.get(side, {}).get('id') or '') for side in ('away', 'home')}
        if len(ids) != 2 or '' in ids:
            continue
        teams.update(ids)
        for offense in ids:
            defense = next(team for team in ids if team != offense)
            players = [p for p in record.get('players', []) if str(p.get('team')) == offense]
            for family in families:
                eligible = [p for p in players if any(key in p for key in family)]
                if not eligible:
                    continue
                totals = defaultdict(float)
                valid = True
                for player in eligible:
                    quarter = record.get('firstQuarter', {}).get(str(player['id']), {})
                    position = player.get('pos')
                    if not position or any(not isinstance(quarter.get(key), (int, float))
                            or isinstance(quarter.get(key), bool) or not math.isfinite(quarter[key]) for key in family):
                        valid = False
                        break
                    position = 'RB' if position == 'FB' else position
                    for key in family:
                        totals[(position, key)] += quarter[key]
                if not valid:
                    continue
                for position in ('QB', 'RB', 'WR', 'TE'):
                    for stat in family:
                        samples[(defense, position, stat)][record['eventId']] = totals[(position, stat)]
    out = {}
    for (team, position, stat), games in samples.items():
        if len(games) < 5:
            continue
        cohort = {other: values for (other, pos, key), values in samples.items()
                  if pos == position and key == stat and len(values) >= 5}
        average = sum(games.values()) / len(games)
        row = {'period': '1Q', 'position': position, 'stat': stat, 'games': len(games),
               'average': round(average, 2), 'rank': None, 'of': len(cohort), 'supports': False}
        if len(teams) == 32 and set(cohort) == teams:
            row['rank'] = 1 + sum(sum(values.values()) / len(values) < average for values in cohort.values())
            row['supports'] = row['rank'] >= 23 and average > 0
        out[(team, position, stat)] = row
    return out


def quarter_trends(charts, records, now):
    """Current-slate NFL history only; retain absent games as unknown sample gaps."""
    games = {g['id']: g for g in charts.get('games', [])}
    defenses = quarter_defenses(records, charts.get('season'), now)
    observed = defaultdict(dict)
    for record in records:
        if record.get('league') != 'NFL' or record.get('season') != charts.get('season') \
                or record.get('seasonType') != 2 or features.when(record['kickoff']) >= now or (instant(record.get('quarterCapturedAt') or record.get('retrievedAt')) or now) > now:
            continue
        for pid, stats in record.get('firstQuarter', {}).items():
            observed[str(pid)][record['eventId']] = {'date': day(record['kickoff']), 'stats': stats,
                'source': record.get('quarterSource'), 'checkedAt': record.get('quarterCapturedAt')}
    rows = []
    for player in charts.get('players', []):
        game = games.get(player['gameId'])
        if not game or features.when(game['kickoff']) <= now:
            continue
        team = game[player['side']]
        opponent = game['home' if player['side'] == 'away' else 'away']
        position = 'RB' if player.get('pos') == 'FB' else player.get('pos')
        for stat, thresholds in QUARTER_BENCHMARKS.items():
            history = []
            for item in observed.get(str(player['id']), {}).values():
                value = item['stats'].get(stat)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) \
                        and item['date'] < day(game['kickoff']):
                    history.append({'date': item['date'], 'value': value})
            known = {item['date']: item for item in history}
            history = [known.get(item['date'], {'date': item['date'], 'value': None})
                       for item in player.get('rows', []) if item.get('date')]
            history.sort(key=lambda item: item['date'])
            if not any(item['value'] is not None for item in history):
                continue
            for threshold in thresholds:
                rows.append({'league': 'NFL', 'season': charts['season'], 'period': '1Q',
                    'athleteId': player['id'], 'player': player['name'], 'team': team,
                    'gameId': game['id'], 'kickoff': game['kickoff'],
                    'matchup': f"{game['away'].get('abbreviation')} at {game['home'].get('abbreviation')}",
                    'stat': stat, 'kind': 'milestone', 'direction': 'at-least', 'line': threshold,
                    'teamGames': len(player.get('rows', [])), 'history': history,
                    'quarterRoleCaution': any(key in (player.get('underReview') or [])
                        for key in next(family for family in QUARTER_FAMILIES if stat in family)),
                    'quarterDefense': dict(defenses[(str(opponent['id']), position, stat)],
                        opponent=opponent.get('abbreviation')) if (str(opponent['id']), position, stat) in defenses else None})
    return rows


def trend_payload(rows):
    """One history and one player/game context per player/stat; threshold rows point to them."""
    histories, contexts, compact = {}, {}, []
    shared = ('league', 'season', 'athleteId', 'player', 'team', 'gameId', 'kickoff', 'matchup',
              'teamGames', 'rosterAsOf', 'injuryStatus', 'stat', 'projection', 'uncertainGap', 'qbNews', 'period', 'quarterDefense', 'quarterRoleCaution')
    for source in rows:
        row = dict(source)
        key = '|'.join(str(row.get(name) or '') for name in ('league', 'season', 'athleteId', 'stat'))
        if key not in histories:
            histories[key] = row.get('history') or []
        contexts.setdefault(key, {name: row.get(name) for name in shared if row.get(name) is not None})
        row.pop('history', None)
        for name in shared:
            row.pop(name, None)
        row['contextKey'] = key
        compact.append(row)
    return {'rows': compact, 'contexts': contexts, 'histories': histories}


def write_trends(rows, now):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row['league'], day(row['kickoff']), row.get('kind') == 'milestone', row.get('period', 'full'))].append(row)
    files = []
    for (league, game_day, milestones, period), values in sorted(grouped.items()):
        suffix = ('-1Q' if period == '1Q' else '') + ('-milestones' if milestones else '')
        # Split complete player/stat groups before the two-megabyte warning.
        # No threshold or history is dropped, and the index already supports many files per day.
        groups = defaultdict(list)
        for row in values:
            groups[(row.get('athleteId'), row.get('stat'))].append(row)
        chunks, chunk = [], []
        for group in groups.values():
            trial = chunk + group
            size = len(json.dumps({'generatedAt': stamp(now), **trend_payload(trial)}, separators=(',', ':'),
                                  sort_keys=True, ensure_ascii=False).encode('utf-8')) + 1
            if chunk and size > 1024 * 1024:
                chunks.append(chunk)
                chunk = list(group)
            else:
                chunk = trial
        if chunk:
            chunks.append(chunk)
        for index, chunk in enumerate(chunks, 1):
            part = f'-part-{index}' if len(chunks) > 1 else ''
            name = f'{league}-{game_day}{suffix}{part}.json'
            write(OUT / 'trends' / name, {'generatedAt': stamp(now), **trend_payload(chunk)})
            files.append({'league': league, 'date': game_day, 'kind': 'milestone' if milestones else 'priced',
                          'file': name, 'rows': len(chunk), 'period': period})
    write(OUT / 'trends' / 'index.json', {'generatedAt': stamp(now), 'files': [f for f in files if f['period'] == 'full']})
    write(OUT / 'trends' / 'quarter-index.json', {'generatedAt': stamp(now), 'files': [f for f in files if f['period'] == '1Q']})


def recent_picks(picks, now):
    cutoff = now - timedelta(hours=72)
    return [{key: value for key, value in pick.items() if key != 'dossier'}
            for pick in picks if not pick.get('result') or
            (instant(pick.get('settledAt') or pick.get('publishedAt')) or datetime.min.replace(tzinfo=timezone.utc)) >= cutoff]


def active_community_tickets(payload, now):
    """Owner-submitted public slips for Today only, never the official record.

    These are community posts backed by the owner's ticket image.  They expire
    at kickoff and deliberately never enter ``picks``/record.json.
    """
    rows = payload.get('tickets') if isinstance(payload, dict) else []
    return [dict(row, community=True) for row in rows or []
            if row.get('status', 'active') == 'active' and instant(row.get('kickoff'))
            and instant(row['kickoff']) > now]


def cutoff_fields(pick, *, current_straight=False):
    """Display limits parsed from the original pricing cutoff, never a new entry rule."""
    if current_straight:
        probability = pick.get('probabilityAtPublication') or {}
        chance = probability.get('anchoredChance', probability.get('chance'))
        if not pricing.clears_straight_price(chance, pick.get('odds')):
            return dict(cutoff=None, cutoffOdds=None, cutoffLine=None, cutoffBoundary=None)
    text = str(pick.get('cutoff') or '')
    price = re.search(r'(?:or|off the card) at ([+-]\d+) or worse at ([+-]?\d+(?:\.\d+)?)', text)
    boundary = re.search(r'(?:Closed to new entries|off the card) at ([+-]?\d+(?:\.\d+)?)', text, re.I)
    if not price:
        return {'cutoffOdds': None, 'cutoffLine': None, 'cutoffBoundary': None}
    cents = pricing.cents(int(price[1])) + 1
    # The legacy generic price tolerance was not a fresh value check. For the
    # fitted game and repaired learned-prop families, never advertise a worse price than
    # the actual publication quote. Preserve the original append-only rule.
    probability = pick.get('probabilityAtPublication') or {}
    checked_quote_only = probability.get('calibrationMethod') in ('neutral-centered-held-out', 'neutral-centered-fitted') and isinstance(pick.get('odds'), (int, float))
    if current_straight or checked_quote_only:
        cents = max(cents, pricing.cents(pick['odds']))
    fields = {'cutoffOdds': cents - 100 if cents < 0 else cents + 100,
            'cutoffLine': float(price[2]), 'cutoffBoundary': float(boundary[1]) if boundary else None}
    if (pick.get('marketType') or pick.get('market')) == 'moneyline':
        # Zero is the internal moneyline placeholder, not a point spread.
        # Keep the published price limit but never close it on a +/-0.5 line.
        fields['cutoffBoundary'] = None
    if current_straight:
        line_note = '' if (pick.get('marketType') or pick.get('market')) == 'moneyline' else f" at the same line ({float(price[2]):g})"
        fields['cutoff'] = f"At {pick['odds']:+g} or better{line_note}. A worse price needs a fresh review."
    elif checked_quote_only:
        fields['cutoff'] = (f"Price check applies at {pick['odds']:+g} or better at {float(price[2]):g}. "
                            "A worse price or a different line needs a new check; the original generic tolerance "
                            "is not a current value recommendation.")
    return fields


def qb_news(injuries):
    return '; '.join(f"{row.get('name') or row.get('player') or 'Quarterback'} {row['status']}" for row in injuries
                     if str(row.get('position') or row.get('pos') or '').upper() == 'QB'
                     and re.search(r'out|doubtful|questionable|inactive', str(row.get('status') or ''), re.I))


# ------------------------------------------------------------------ Today's first paint

HERO_BYTES = 3584          # the hero stays a few kilobytes so a cold phone paints the bet before today.json arrives
HERO_ROWS = 6              # the weekend card cap is five straight plays; one spare covers a late addition
HERO_FIELDS = ('id', 'league', 'kind', 'displayTitle', 'market', 'marketType', 'athleteId', 'position', 'line',
               'direction', 'odds', 'book', 'kickoff', 'featured', 'status', 'entryNote', 'expiresAt',
               'cutoffOdds', 'cutoffLine', 'gameId', 'side', 'ticketWhy', 'ticketBut', 'hitStrip', 'held',
               'quote', 'lane', 'riskUnits', 'selectionPolicy', 'dailyChefDay')


def hero_parlay(pick):
    return pick.get('kind') == 'parlays' or bool(pick.get('legs')) or bool(pick.get('parlayType'))


def hero_pulled(pick):
    """Withdrawn, or pulled over news before its post went out (the same test as Today's "Pulled before kickoff")."""
    note = str(pick.get('entryNote') or '')
    return pick.get('status') == 'withdrawn' or 'before its post went out' in note or note.startswith('Pulled before posting:')


def hero_card(pick, now, potd=None):
    """The share card the hosted feed draws for this play (feed.card_items), or None when it draws none.

    feed.py runs after this build, so this is the card's published path, not proof the image exists yet."""
    postable = (pick.get('favorite') is True or bool(pick.get('modelLean')) or bool(pick.get('legs'))
                or pick.get('parlayType') == 'longshot')
    kickoff = instant(pick.get('kickoff'))
    if (not postable or pick.get('historicalImport') or pick.get('result') or pick.get('entryNote')
            or (pick.get('status') or 'active') != 'active' or not kickoff or kickoff <= now):
        return None
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', str(pick.get('id') or '')):
        return None
    return f"data/cards/{pick['id']}{'-potd' if pick['id'] == potd else ''}.png"


def record_card(pick):
    """The published card path for a play that went out (X or Discord evidence) and is still open, for the calendar.

    feed.py draws cards only for open, postable plays (card_items); once a play is graded the hosted build no
    longer carries its image, and the durable copy is the Discord attachment. A link for a settled play would
    point at a missing file, so it gets none. This is the path, never proof the image exists."""
    delivery = pick.get('delivery') or {}
    went_out = bool(pick.get('posted')) or bool(delivery.get('xAt')) or bool(delivery.get('discordAt'))
    postable = (pick.get('favorite') is True or bool(pick.get('modelLean')) or bool(pick.get('legs'))
                or pick.get('parlayType') == 'longshot')
    if (not went_out or not postable or pick.get('historicalImport') or pick.get('result') or pick.get('entryNote')
            or (pick.get('status') or 'active') != 'active'
            or not re.fullmatch(r'[A-Za-z0-9_.-]+', str(pick.get('id') or ''))):
        return None
    return f"data/cards/{pick['id']}.png"


def public_probability(pick):
    """The immutable publication chance, only when it really beat the price.

    Older records can contain pre-anchor numbers at or below the posted
    price's hurdle.  The record remains untouched, but no current page repeats
    a losing number as if it were value.
    """
    value = pick.get('probabilityAtPublication')
    if not isinstance(value, dict):
        return None
    chance, needed = value.get('chance'), value.get('breakEven')
    if not all(isinstance(number, (int, float)) for number in (chance, needed)) or chance <= needed:
        return None
    return {key: value[key] for key in ('chance', 'breakEven', 'calibrated', 'edgePoints') if key in value}


def hero_bet(pick, now, potd=None, teams=None):
    row = {key: pick.get(key) for key in HERO_FIELDS}
    # Both teams' names and colours, as the game card carries them, so the first paint draws the same team panel.
    row['teams'] = (teams or {}).get(pick.get('gameId'))
    row['displayTitle'] = pick.get('displayTitle') or pick.get('title')
    row['featured'] = pick.get('featured') is True or None
    if pick.get('reviewed'):
        row['reviewed'], row['ticketWhy'] = True, pick.get('ticketWhy') or pick.get('reason')
    if not row['teams']:
        row['matchup'] = pick.get('matchup')
    row['status'] = None if (pick.get('status') or 'active') == 'active' else pick.get('status')
    probability = public_probability(pick) or {}
    chance = {key: probability.get(key) for key in ('chance', 'breakEven')
              if isinstance(probability.get(key), (int, float))}
    if chance:
        if probability.get('calibrated') is False:
            chance['calibrated'] = False
        row['probabilityAtPublication'] = chance
    row['card'] = hero_card(pick, now, potd)
    return {key: value for key, value in row.items() if value is not None}


def hero_units(pick):
    """Units as core.js unitsFor counts them: saved units stand; older plays are summed at the posted price."""
    if pick.get('accountingUnknown') or pick.get('priceAssumed') or record_scope.is_unpriced_import(pick):
        return None
    odds = pick.get('odds')
    if not isinstance(odds, (int, float)) or not odds or pick.get('result') not in ('win', 'loss', 'push'):
        return None
    if isinstance(pick.get('units'), (int, float)) and not pick.get('earlyExit'):
        return pick['units']
    risk = pick.get('riskUnits')
    stake = risk if isinstance(risk, (int, float)) and risk > 0 else 1
    if pick['result'] == 'win':
        return stake * (odds / 100 if odds > 0 else 100 / abs(odds))
    if pick['result'] == 'loss':
        return 0 if pick.get('earlyExit') else -stake
    return 0


def hero_last_slate(picks, today):
    """The most recent graded game day before today: straight best bets only, as Today's "Last game day" counts."""
    graded = [p for p in picks if p.get('result') and not p.get('historicalImport') and not hero_parlay(p)
              and record_scope.is_headline(p) and p.get('kickoff') and day(p['kickoff']) < today]
    if not graded:
        return None
    last = max(day(p['kickoff']) for p in graded)
    rows = [p for p in graded if day(p['kickoff']) == last]
    priced = [u for u in (hero_units(p) for p in rows) if u is not None]
    return {'day': last, 'kickoff': max(str(p['kickoff']) for p in rows), 'wins': sum(p['result'] == 'win' for p in rows),
            'losses': sum(p['result'] == 'loss' for p in rows), 'pushes': sum(p['result'] == 'push' for p in rows),
            'units': round(sum(priced), 4) if priced else None}


def hero_climb(picks, now=None):
    """Compact first-paint status derived from the same ledger as the Climb route."""
    import ladder
    rungs = {pick['id']: pick for pick in picks if pick.get('parlayType') == 'ladder'}
    state = ladder.state(rungs, {}, now)
    history = state['history']
    out = {'run': state['run'], 'step': state['step'], 'riding': state['stake'], 'banked': state['banked'],
           'settled': len(history), 'saved': state['saved'], 'net': state['accounting']['net']}
    if state['fullRollover']:
        out['fullRollover'] = True
    if history:
        out['last'] = {key: history[-1][key] for key in ('result', 'step')}
    if pick := state['open']:
        info = pick.get('ladder') or {}
        out['open'] = {'step': info.get('step') or state['step'], 'league': pick.get('league')}
        out['riding'] = info.get('stake') or state['stake']
        out['banked'] = info.get('banked') if info.get('banked') is not None else state['banked']
    return out

def hero_next_day(rows):
    """The earliest later game day's plays still on the card (a play closed after its line moved is off it)."""
    on_card = [p for p in rows if not p.get('entryNote')]
    first = min((day(p['kickoff']) for p in on_card), default=None)
    return [p for p in on_card if day(p['kickoff']) == first]


def today_hero(picks, now, potd=None, teams=None, strips=None):
    """app/today-hero.json: the few facts Today paints first, while the full today.json is still loading.

    Today's unsettled best bets, the Climb's status and the last graded game day's W-L. Future plays never enter
    the first paint: active game days are about today, while explicitly labeled prep lives in the full page on
    off-days. Everything is copied from the published rows; nothing is new."""
    today = eastern_date(now).isoformat()
    straight = [p for p in picks if not p.get('community') and not p.get('result') and not p.get('historicalImport') and not hero_parlay(p)
                and not hero_pulled(p) and p.get('kickoff') and day(p['kickoff']) >= today]
    order = lambda p: (not p.get('featured'), str(p.get('kickoff')), str(p.get('id')))
    bets = sorted((p for p in straight if day(p['kickoff']) == today), key=order)
    chosen = bets[:HERO_ROWS]
    rows = [hero_bet({'hitStrip': (strips or {}).get(p.get('id')), **p}, now, potd, teams) for p in chosen]
    payload = {'generatedAt': stamp(now), 'day': today, 'bets': rows, 'more': len(bets) - len(rows),
               'climb': hero_climb(picks, now), 'last': last_slates(picks, today), 'since': since_records(picks),
               'season': season_records(picks, now)}
    size = lambda: len(json.dumps(payload, separators=(',', ':'), sort_keys=True, ensure_ascii=False).encode('utf-8'))
    # Never let a crowded slate grow the first paint: the full card still lists every play with its bars and reason.
    for field in ('hitStrip', 'ticketWhy'):
        for row in reversed(payload['bets']):
            if size() > HERO_BYTES:
                row.pop(field, None)
    while payload['bets'] and size() > HERO_BYTES:
        payload['bets'].pop()
        payload['more'] += 1
    return payload


# ------------------------------------------------------------------ Kitchen Ticket fields (OWNER-DECISIONS item 22)
#
# Everything the Today ticket, the Prep List and the date line need is chosen here, at build time, from saved
# fields. The browser lays it out; it never writes a reason, picks a research row or re-implements a hold.

RUN_PLIST = ROOT / 'deployment' / 'mac' / 'com.keenroudy.sports.run.plist'
VOLUME_WORDS = {'targets': 'targets', 'carries': 'carries', 'att': 'pass attempts'}
ROLE_RANKED = re.compile(r'^Role: (\d+)(?:st|nd|rd|th) of \d+ (\S+) (QB|RB|FB|WR|TE)s by projected (\w+), ([\d.]+) a game\.$')
ROLE_PLAIN = re.compile(r'^Role: projected for ([\d.]+) (\w+) a game\.$')
LABEL_PREFIX = re.compile(r'^(?:Defense|Matchup|Weather|Usage|Volume|Injury|Checked before publishing|'
                          r'Statistical counterpoint|Prop lean): ')
POSITION_AGAINST = re.compile(r"^(?:The opponent's positional allowance points against this side|"
                              r'The defense leans against this side)\b')
NO_MORE_THAN = re.compile(r'^(.+?) is allowing [\d.]+ points per game and has not allowed more than (\d+) points '
                          r'in a game this season\.$')
FEW_HITS = re.compile(r'^Only (\d+) of the last (\d+) games cleared this side of the line; recent results oppose it\.$')
THIN_HISTORY = 'Fewer than five stored games at this line; history is limited.'
LAST_N = re.compile(r'\bof (?:his|their|the) last \d+\b', re.I)
NOT_TICKET_TEXT = re.compile(r'guarantee|\block\b|\d+(?:\.\d+)?% likely|uncalibrated|breaks even at', re.I)
HELD_WORDS = re.compile(r'\bproject|\bchance\b|\bedge\b|\bmodel\b|\bfair\b|\d%', re.I)


def first_sentence_of(text):
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“])', ' '.join(str(text or '').split()), maxsplit=1)
    return parts[0] if parts and parts[0] else ''


def fit_ticket_text(text):
    """The saved words exactly as written (whitespace collapsed). Free text is never cut: the Today ticket clamps it
    on screen and the play page prints it whole. Only the named templates below are ever reworded."""
    text = ' '.join(str(text or '').split())
    return text or None


def ticket_safe(text):
    """Keep unsafe/private copy and chance claims off the ticket without applying caption-only vocabulary rules."""
    import voice
    return text if text and not voice.card_lint(text) and not NOT_TICKET_TEXT.search(text) else None


def held_text(text):
    """A held play's words may not carry the number the hold questions: no projection, chance, edge or model figure."""
    return bool(text) and bool(ROLE_RANKED.match(text) or ROLE_PLAIN.match(text) or HELD_WORDS.search(text))


def ticket_why(pick, held=False):
    """WHY: the play's saved reason, else the first saved context line, else nothing (decision 8). Never a later line.
    The row is left off when that line is a projection, chance or edge on a held play (decision 9), or when it is the
    saved Defense line and a saved caution says that same positional allowance points against the side: opposing
    evidence never becomes support."""
    reasoning = pick.get('reasoning') if isinstance(pick.get('reasoning'), dict) else {}
    reason = pick.get('reason')
    if isinstance(reason, str) and reason.strip():
        source = reason
    else:
        source = next((c for c in reasoning.get('context') or [] if isinstance(c, str) and c.strip()), None)
    if not source:
        return None
    text = ' '.join(source.split())
    if held and held_text(text):
        return None
    cautions = [' '.join(c.split()) for c in reasoning.get('cautions') or [] if isinstance(c, str)]
    if text.startswith('Defense: ') and any(POSITION_AGAINST.match(c) for c in cautions):
        return None
    ranked, plain = ROLE_RANKED.match(text), ROLE_PLAIN.match(text)
    if ranked:
        rank, team, position, volume, value = ranked.groups()
        place = f"{team}'s top {position}" if rank == '1' else f'No. {rank} among {team} {position}s'
        text = f'I project {float(value):g} {VOLUME_WORDS.get(volume, volume)}, {place}.'
    elif plain:
        value, volume = plain.groups()
        text = f'I project {float(value):g} {VOLUME_WORDS.get(volume, volume)}.'
    else:
        text = LABEL_PREFIX.sub('', text)
    out = ticket_safe(fit_ticket_text(text))
    return None if held and held_text(out) else out


def ticket_but(pick, teams=None):
    """BUT: the first saved counterpoint (reasoning.cautions[0]), else nothing (decision 8)."""
    reasoning = pick.get('reasoning') if isinstance(pick.get('reasoning'), dict) else {}
    source = next(iter(reasoning.get('cautions') or []), None)
    if not isinstance(source, str) or not source.strip():
        return None
    text = ' '.join(source.split())
    side = pick.get('side')
    opponent = ((teams or {}).get('away' if side == 'home' else 'home') or {}).get('abbr') if side in ('home', 'away') else None
    direction = str(pick.get('direction') or '').lower()
    if POSITION_AGAINST.match(text):
        if opponent and pick.get('position') and direction in ('over', 'under'):
            return ticket_safe(f"{opponent}'s {pick['position']} defense points against the {direction}.")
        text = first_sentence_of(text)
    elif NO_MORE_THAN.match(text):
        team, most = NO_MORE_THAN.match(text).groups()
        text = f'No team has scored over {most} on {team}.'
    elif FEW_HITS.match(text):
        hits, games = FEW_HITS.match(text).groups()
        text = f'Only {hits} of his last {games} games cleared this line.'
    elif text == THIN_HISTORY:
        text = 'Fewer than five games at this line.'
    else:
        text = LABEL_PREFIX.sub('', text)
    return ticket_safe(fit_ticket_text(text))


def card_side(league, team, identities):
    """One team as the game card names and colours it (shared by today.json games and the hero rows)."""
    colours = team_colours(league, team)
    return {'id': str(team.get('id')), 'abbr': team.get('abbreviation'), 'name': team.get('short') or team.get('name'),
            'color': colours[0] or color(league, team.get('abbreviation'), identities), 'alt': colours[1]}


def player_side(pick, game, forecasts, player_logs):
    """'home' or 'away' for a prop: the latest pregame forecast's roster, else the player's last stored team."""
    snapshots = pregame(forecasts.get(game['id'], []), game['kickoff'])
    if snapshots:
        side, _ = pricing.player_line(snapshots[-1], pick['athleteId'])
        if side:
            return side
    last = next((r for r in reversed(player_logs.get(str(pick['athleteId']), [])) if r.get('team') is not None), None)
    if last:
        for side in ('home', 'away'):
            if str((game.get(side) or {}).get('id')) == str(last['team']):
                return side
    return None


def hit_strip(pick, game, logs):
    """The ticket's compact hit strip: the last five current-season regular-season values before kickoff, plus
    the season count and the last-ten count (playoffs included) against the posted line. Stored box scores only."""
    words = {word: key for key, word in pricing.WORDS.items()}
    market = pick.get('market') if pick.get('market') in LOG_KEYS else words.get(str(pick.get('market') or '').lower())
    line, side = number(pick.get('line')), str(pick.get('direction') or '').lower()
    kickoff = str(pick.get('kickoff') or game.get('kickoff') or '')
    if not market or line is None or side not in ('over', 'under') or not kickoff:
        return None
    # Regular season and postseason games before kickoff (never preseason). The bars and the season count are this
    # regular season; the last-ten count includes the playoffs, as the desk's saved "in 8 of his last 10" reason does.
    rows = sorted((r for r in logs if r.get('seasonType') in (2, 3) and str(r.get('kickoff') or '') < kickoff
                   and isinstance((r.get('stats') or {}).get(market), (int, float))), key=lambda r: r.get('kickoff') or '')
    season = [r['stats'][market] for r in rows if r.get('season') == game.get('season') and r.get('seasonType') == 2]
    if not season:
        return None
    hit = lambda v: v > line if side == 'over' else v < line
    recent = [r['stats'][market] for r in rows[-10:]]
    return {'v': season[-5:], 'season': [sum(map(hit, season)), len(season)], 'last10': [sum(map(hit, recent)), len(recent)]}


SLIP_URL = re.compile(r'https://sportsbook\.draftkings\.com/(?:event/\d+)?\?outcomes=[\w%+.\-#]+')


def slip_urls(posts):
    """Each play's one-tap DraftKings link: the one in our own reply under it, or the one found since (slip_links.py)."""
    return {entry['id']: found.group(0) for entry in posts if entry.get('id')
            and (found := SLIP_URL.search(str(entry.get('slipUrl') or entry.get('slipReply') or '')))}


def slip_worse(posts):
    """The plays whose own book pays more than the DraftKings button does: the site says so beside it."""
    return {entry['id']: True for entry in posts if entry.get('id')
            and (entry.get('slipWorse') or 'has the better price' in str(entry.get('slipReply') or ''))}


def nba_hit_strip(pick, boxes):
    """The same five bars for an NBA player's play: games he played this season before tip, oldest first."""
    line, side, stat, tip = number(pick.get('line')), pick.get('direction'), pick.get('market'), instant(pick.get('kickoff'))
    if line is None or side not in ('over', 'under') or not tip or not pick.get('athleteId'):
        return None
    games = []
    for box in boxes:
        start = instant(box.get('kickoff'))
        if box.get('season') != pick.get('season') or box.get('seasonType') not in (2, 3) or not start or start >= tip:
            continue
        for player in box.get('players') or []:
            value = (player.get('stats') or {}).get(stat)
            if (str(player.get('id')) == str(pick['athleteId']) and not player.get('dnp')
                    and isinstance(value, (int, float)) and not isinstance(value, bool)):
                games.append((start, value))
    values = [value for _, value in sorted(games)]
    if not values:
        return None
    hits = sum(v > line if side == 'over' else v < line for v in values)
    return {'v': values[-5:], 'season': [hits, len(values)]}


BOX_VALUES = ('pts', 'reb', 'ast', 'fg3m', 'min')


def box_histories(boxes, season):
    """Every basketball player's games he played this season, oldest first: {player: [(start, his five numbers)]}."""
    out = defaultdict(list)
    for box in boxes:
        start = instant(box.get('kickoff'))
        if box.get('season') != season or box.get('seasonType') not in (2, 3) or not start:
            continue
        for player in box.get('players') or []:
            values = [number((player.get('stats') or {}).get(key)) for key in BOX_VALUES]
            if not player.get('dnp') and None not in values and values[-1]:
                out[str(player.get('id'))].append((start, [int(v) if v == int(v) else v for v in values]))
    return {pid: sorted(rows, key=lambda row: row[0]) for pid, rows in out.items()}


def recent_box_values(histories, ids, tip):
    """What each listed player did in his last ten games before this one, oldest first, for the game page."""
    out = {}
    for pid in ids:
        rows = [values for start, values in histories.get(pid, []) if tip and start < tip][-10:]
        if rows:
            out[pid] = {key: list(column) for key, column in zip(BOX_VALUES, zip(*rows))}
    return out


def recent_player_values(game, ids, player_logs):
    """This regular season's values for each listed player, oldest first, so a game page can show what he has done
    against any line (owner, Dec 3: our formula said 3.6 beside a play on over 4.5)."""
    out, kickoff = {}, str(game.get('kickoff') or '')
    for pid in ids:
        rows = sorted((row for row in player_logs.get(str(pid), []) if row.get('seasonType') == 2
                       and row.get('season') == game.get('season') and str(row.get('kickoff') or '') < kickoff),
                      key=lambda row: row.get('kickoff') or '')
        values = {stat: kept for stat in RECENT_STATS
                  if (kept := [row['stats'][stat] for row in rows if isinstance((row.get('stats') or {}).get(stat), (int, float))])}
        if values:
            out[str(pid)] = values
    return out


def annotate_tickets(picks, by_id, forecasts, league_data, identities):
    """side, ticketWhy and ticketBut on each straight play; returns {gameId: teams} for the first paint."""
    teams = {}
    for pick in picks:
        if hero_parlay(pick):
            continue
        game = by_id.get(pick.get('gameId'))
        if game and game.get('home') and game.get('away') and pick.get('gameId') not in teams:
            teams[pick['gameId']] = {key: card_side(game.get('league'), game[key], identities) for key in ('away', 'home')}
        if pick.get('athleteId') and game:
            logs = (league_data.get(game.get('league')) or {}).get('player_logs', {})
            pick['side'] = player_side(pick, game, forecasts, logs)
            pick['hitStrip'] = hit_strip(pick, game, logs.get(str(pick['athleteId']), []))
        elif pick.get('marketType') == 'spread' and pick.get('direction') in ('home', 'away'):
            pick['side'] = pick['direction']
        pick['ticketWhy'] = ticket_why(pick)
        pick['ticketBut'] = ticket_but(pick, teams.get(pick.get('gameId')))
        # The desk counts a game with no catch as a zero; the site's stored logs leave it unrecorded. When WHY already
        # quotes the desk's last-N count, the strip drops its own last-ten line so one ticket never shows two counts.
        if pick.get('hitStrip') and LAST_N.search(pick.get('ticketWhy') or ''):
            pick['hitStrip'].pop('last10', None)
    return teams


def posted_last_slate(picks, today):
    """Match Calendar / All plays: every released ticket once, Climb dollars separate."""
    rows = list({p['id']: p for p in picks if p.get('id') and record_scope.counts_public(p)
                 and not record_scope.is_unpriced_import(p) and not p.get('historicalImport')
                 and p.get('parlayType') != 'ladder' and p.get('result') in record_scope.RESULTS
                 and p.get('kickoff') and day(p['kickoff']) < today}.values())
    if not rows:
        return None
    last = max(day(p['kickoff']) for p in rows)
    rows = [p for p in rows if day(p['kickoff']) == last]
    return {'day': last, 'kickoff': max(p['kickoff'] for p in rows), **tally(rows), 'straights': tally(straights(rows))}


def straights(rows):
    """The plays the X recap counts ("2-3 on straights"): best bets of any tier, never a ticket."""
    return [p for p in rows if not p.get('parlayType') and record_scope.is_headline(p)]


def tally(rows):
    priced = [u for u in map(hero_units, rows) if u is not None]
    return {'wins': sum(p['result'] == 'win' for p in rows), 'losses': sum(p['result'] == 'loss' for p in rows),
            'pushes': sum(p['result'] == 'push' for p in rows), 'units': round(sum(priced), 4) if priced else None}


SINCE_DAY = '2026-11-29'     # the day the new kitchen opened; the same start as Results (app-more.js SINCE_DAY)


def since_records(picks):
    """Every straight graded since SINCE_DAY: the same line the X menu and recap print (receipts.running_record)."""
    rows = straights({p['id']: p for p in picks if p.get('id') and record_scope.counts_public(p)
                      and not record_scope.is_unpriced_import(p) and not p.get('historicalImport')
                      and p.get('result') in record_scope.RESULTS and p.get('kickoff') and day(p['kickoff']) >= SINCE_DAY}.values())
    scopes = {league: [p for p in rows if league == 'ALL' or p.get('league') == league] for league in ('ALL', 'NFL', 'CFB')}
    return {league: tally(kept) for league, kept in scopes.items() if kept}


def last_slates(picks, today):
    """The full posted day's W-L for the date line, with football leagues kept in scope."""
    out = {}
    for league in ('ALL', 'NFL', 'CFB'):
        slate = posted_last_slate([p for p in picks if league == 'ALL' or p.get('league') == league], today)
        if slate:
            out[league] = slate
    return out


def season_records(picks, now=None):
    """The stub's best-bet record: the site's current-season, current-stage headline (record_scope mirrors core.js)."""
    out = {}
    for league in ('ALL', 'NFL', 'CFB'):
        rows = [p for p in picks if league == 'ALL' or p.get('league') == league]
        # No as-of cut: the stub shows the record as the site's Record page counts it now.
        summary = record_scope.summary(rows, None)
        phases = {record_scope.phase_of(p) for p in record_scope.current_rows(rows, None)}
        out[league] = {key: summary.get(key, 0) for key in ('wins', 'losses', 'pushes')}
        out[league]['playoffs'] = phases == {'playoffs'}
        # Units at posted prices, as core.js recordBreakdown.captured: a promo refund never softens a losing pick.
        priced = [u for p in straights(record_scope.current_rows(rows, None))
                  if (u := hero_units({**p, 'units': -(p.get('riskUnits') or 1), 'earlyExit': False}
                                      if p.get('earlyExit') and p.get('result') == 'loss' else p)) is not None]
        if priced:
            out[league]['units'] = round(sum(priced), 4)
    return out


def desk_runs(path=RUN_PLIST):
    """Private desk run times (Eastern) from the launchd job for owner-only status.

    Read with a narrow pattern, not plistlib: launchd accepts the file's comments, which a strict XML parser rejects."""
    try:
        text = Path(path).read_text(encoding='utf-8')
    except OSError:
        return []
    block = re.search(r'<key>StartCalendarInterval</key>\s*<array>(.*?)</array>', re.sub(r'<!--.*?-->', '', text, flags=re.S), re.S)
    runs = []
    for item in re.findall(r'<dict>(.*?)</dict>', block.group(1) if block else '', re.S):
        values = dict((key, int(value)) for key, value in re.findall(r'<key>(\w+)</key>\s*<integer>(\d+)</integer>', item))
        if 'Hour' in values and 'Minute' in values:
            runs.append({'h': values['Hour'], 'm': values['Minute'], **({'wd': values['Weekday']} if 'Weekday' in values else {})})
    return sorted(runs, key=lambda r: (r['h'], r['m'], r.get('wd', -1)))


# The Prep List on the site (decision 6): the playbook's section 7 exclusions plus the role and price holds.
PREP_ROLE = {'WR': (('pbpTgt', 'targets'), 5), 'TE': (('pbpTgt', 'targets'), 5), 'RB': (('car',), 12), 'FB': (('car',), 12)}
PREP_ROWS = 6
PREP_PRICE_FLOOR = -200


def prep_history_ok(row, rules):
    """5-9 games at the short-sample rate; 10 or more at the last-ten count and the season rate."""
    history = row.get('history') or []
    if row.get('league') == 'CFB':
        history = [h for h in history if h.get('opponentQuality') != 'fcs']
        adjusted = row.get('opponentAdjustment') or {}
        if adjusted and (adjusted.get('against') or not adjusted.get('supports')):
            return False
    values = [h.get('value') for h in history if isinstance(h.get('value'), (int, float))]
    line, side = row.get('line'), row.get('direction')
    if len(values) < 5 or not isinstance(line, (int, float)) or side not in ('over', 'under'):
        return False
    hit = [(v > line) if side == 'over' else (v < line) for v in values]
    if len(values) < 10:
        return sum(hit) >= rules['short'] * len(values)
    return sum(hit[-10:]) >= rules['lastTen'] and sum(hit) >= rules['season'] * len(values)


def prep_role_ok(athlete, team, league_info, season, kickoff):
    """The playbook's role floor from stored box scores; missing usage is unknown, so the row stays off."""
    logs = league_info.get('player_logs', {})
    rows = sorted((r for r in logs.get(str(athlete), []) if str(r.get('team')) == str(team) and r.get('seasonType') == 2
                   and r.get('season') == season and str(r.get('kickoff') or '') < str(kickoff)),
                  key=lambda r: r.get('kickoff') or '')[-3:]
    if len(rows) < 3:
        return False
    position = rows[-1].get('pos')
    snaps = [(r.get('stats') or {}).get('snapPct') for r in rows]
    if all(isinstance(v, (int, float)) for v in snaps) and sum(snaps) / 3 < 0.6:
        return False
    if position in PREP_ROLE:
        keys, floor = PREP_ROLE[position]
        values = [next((r['stats'][k] for k in keys if isinstance((r.get('stats') or {}).get(k), (int, float))), None)
                  for r in rows]
        return all(v is not None for v in values) and sum(values) / 3 >= floor
    if position == 'QB':
        # The usual starter (starters.py): the modal top passer over the team's last four games before kickoff.
        import starters
        cutoff = instant(kickoff)
        records = league_info.get('records') or []
        return bool(cutoff and records) and starters.usual_starter(records, team, cutoff) == str(athlete)
    return False


def prep_list(trends, lines, picks, league_data, now, rules=None):
    """{league: {'day', 'rows', 'next'?}}: up to six Prep List rows on the next football game day that has any, and
    up to six for the game day after it ('next', when one has rows).

    Every row is a fresh main line already in the trend shards, so no request or price is new."""
    import research_posts
    if rules is None:
        try:
            import direction
            import learning
            rules = direction.prep_rules(learning.load_policy(), now)
        except Exception:                                  # a missing or unreadable policy keeps the baseline
            import direction
            rules = dict(direction.PREP_BASE, dropped=[], clearsOnly=False)
    floors, dropped = rules.get('floors') or {}, set(rules.get('dropped') or [])
    held = {(r.get('gameId'), str(r.get('athleteId')), r.get('stat')) for r in lines
            if r.get('athleteId') and (r.get('roleSuspect') or r.get('priceSuspect'))}
    graded = {(r.get('gameId'), str(r.get('athleteId')), r.get('stat'), r.get('direction'), r.get('line'),
               r.get('book'), r.get('odds')): r.get('grade') or {} for r in lines if r.get('athleteId')}
    words = {word: key for key, word in pricing.WORDS.items()}
    on_card = {(p.get('gameId'), str(p.get('athleteId')), p.get('market') if p.get('market') in pricing.WORDS
                else words.get(str(p.get('market') or '').lower()))
               for p in picks if p.get('athleteId') and not p.get('result') and not p.get('historicalImport')
               and not hero_parlay(p) and not hero_pulled(p)}
    today = eastern_date(now).isoformat()
    by_league = defaultdict(list)
    for row in trends:
        athlete, stat, line, odds = str(row.get('athleteId')), row.get('stat'), row.get('line'), row.get('odds')
        seen, kickoff = instant(row.get('observedAt')), instant(row.get('kickoff'))
        team = (row.get('team') or {}).get('id')
        key = (row.get('gameId'), athlete, stat)
        if (row.get('kind') != 'main' or row.get('league') not in ('NFL', 'CFB') or not kickoff or kickoff <= now
                or day(row['kickoff']) < today or row.get('roleSuspect') or row.get('priceSuspect') or key in held
                or row.get('injuryStatus') or key in on_card or stat in dropped
                or not isinstance(line, (int, float)) or line == 0.5 or line < floors.get(stat, 0)
                or not isinstance(odds, (int, float)) or abs(odds) < 100 or odds < PREP_PRICE_FLOOR
                or row.get('book') not in research_posts.PUBLIC_BOOKS
                or not seen or seen > now or now - seen > timedelta(hours=4)
                or not prep_history_ok(row, rules)
                or not prep_role_ok(athlete, team, league_data.get(row['league'], {}), row.get('season'), row['kickoff'])):
            continue
        grade = graded.get((row.get('gameId'), athlete, stat, row.get('direction'), line, row.get('book'), odds)) or {}
        clears = (grade.get('calibrated') is True and (grade.get('view') or grade.get('tier')) in ('lean', 'strong')
                  and not grade.get('thin') and not grade.get('limited') and (grade.get('edge') or 0) > 0)
        if rules.get('clearsOnly') and not clears:
            continue
        logs = (league_data.get(row['league']) or {}).get('player_logs', {}).get(athlete, [])
        position = next((r.get('pos') for r in reversed(logs) if r.get('pos')), None)
        history_rows = row.get('history') or []
        if row.get('league') == 'CFB':
            history_rows = [h for h in history_rows if h.get('opponentQuality') != 'fcs']
        values = [h['value'] for h in history_rows if isinstance(h.get('value'), (int, float))]
        hits = sum(1 for v in values if (v > line if row['direction'] == 'over' else v < line))
        by_league[row['league']].append({
            'league': row['league'], 'gameId': row.get('gameId'), 'kickoff': row['kickoff'], 'athleteId': athlete,
            'player': row.get('player'), 'team': (row.get('team') or {}).get('abbreviation'),
            'teamColor': (row.get('team') or {}).get('color'), 'pos': position, 'stat': stat,
            'direction': row['direction'], 'line': line, 'odds': odds, 'book': row.get('book'),
            'observedAt': row.get('observedAt'), 'hits': hits, 'games': len(values), 'clears': clears,
            'dvp': row.get('dvp'), 'vsQuality': row.get('vsQuality'),
            'opponentAdjustment': row.get('opponentAdjustment'),
            'includesPriorSeason': bool(row.get('includesPriorSeason')),
            'projection': row.get('projection')})
    def pick(rows, on):
        chosen, players = [], set()
        for row in sorted((r for r in rows if day(r['kickoff']) == on),
                          key=lambda r: (-r['hits'] / r['games'], -r['games'], str(r['player']), -r['odds'])):
            if row['athleteId'] not in players:
                players.add(row['athleteId'])
                chosen.append(row)
        return chosen[:PREP_ROWS]

    out = {}
    for league, rows in by_league.items():
        days = sorted({day(r['kickoff']) for r in rows})
        out[league] = {'day': days[0], 'rows': pick(rows, days[0])}
        # The following game day rides along under the same rules, so the site rolls forward once the first day's
        # kickoffs pass instead of showing an empty Prep List until the next hosted build.
        if len(days) > 1:
            out[league]['next'] = {'day': days[1], 'rows': pick(rows, days[1])}
    return out


# The ticket's quote and hold (decision 9, the A-22/A-23 hold rule), chosen here so the first paint, the full card
# and the play page all say the same thing. The browser still applies the four-hour window and the cutoff.
QUOTE_FRESH = timedelta(hours=4)


def line_market(row):
    return row.get('stat') or pricing.market_of(row)


def ticket_hold(rows):
    """The hold on a player market from its board rows (any book, either side), as the player page words it:
    a workload hold with its three real full-game volumes, a quarterback change, a role hold, or a price hold."""
    held = [r for r in rows if r.get('roleSuspect') or r.get('priceSuspect') or r.get('roleHold')]
    if not held:
        return None
    work = next((r for r in held if r.get('roleHold') == 'workload' and len(r.get('recentFull') or []) == 3), None)
    if work:
        return {'kind': 'workload', 'recentFull': work['recentFull'], 'volume': work.get('recentVolume')}
    if any(r.get('roleHold') == 'qb' for r in held):
        return {'kind': 'qb'}
    return {'kind': 'role' if any(r.get('roleSuspect') or r.get('roleHold') for r in held) else 'price'}


def spread_side(row, game):
    side = row.get('side')
    if side in ('home', 'away'):
        return side
    team = str(row.get('title') or '').strip().split(' ')[0]
    for key in ('home', 'away'):
        if team and team == ((game or {}).get(key) or {}).get('abbreviation'):
            return key
    return None


def held_words(pick):
    """Decision 9 on the ticket's saved words: a held play's WHY and BUT never quote the projection, chance or edge
    the hold questions. Such a WHY or BUT is left off; WHY never falls through to a later saved line."""
    if 'ticketWhy' in pick:
        pick['ticketWhy'] = ticket_why(pick, held=True)
        if pick.get('hitStrip') and LAST_N.search(pick.get('ticketWhy') or ''):
            pick['hitStrip'].pop('last10', None)
    if held_text(pick.get('ticketBut')):
        pick['ticketBut'] = None


def annotate_quotes(picks, lines, games, now):
    """held and quote on each open straight play. A play whose market is under review gets held and no quote, so
    no page can call it still good; otherwise quote is the latest fresh same-book row for its market and side."""
    for pick in picks:
        pick.pop('held', None)
        pick.pop('quote', None)
        kickoff = instant(pick.get('kickoff'))
        if pick.get('result') or hero_parlay(pick) or not kickoff or kickoff <= now:
            continue
        game_rows = [r for r in lines if r.get('gameId') == pick.get('gameId')]
        if pick.get('athleteId'):
            market = pricing.market_of(pick)
            volume = role_sanity.VOLUME.get(market)
            mine = [r for r in game_rows if str(r.get('athleteId')) == str(pick['athleteId'])]
            # A hand-picked play never came from the projection, so a projection under review says nothing about it.
            hold = None if pick.get('reviewed') else ticket_hold([r for r in mine if line_market(r) == market or (
                volume and role_sanity.VOLUME.get(line_market(r)) == volume and r.get('roleSuspect'))])
            if hold:
                delivered = pick.get('delivery') or {}
                after_posting = bool(delivered.get('discordAt') or delivered.get('xAt'))
                if after_posting:
                    hold['afterPosting'] = True
                    print(f"after-posting hold: {pick.get('id')} ({hold['kind']})")
                pick['held'] = hold
                if not after_posting:
                    held_words(pick)
                    continue
            same = [r for r in mine if line_market(r) == market
                    and str(r.get('direction') or '').lower() == str(pick.get('direction') or '').lower()]
        elif pick.get('marketType') == 'total':
            same = [r for r in game_rows if not r.get('athleteId') and r.get('market') == 'total points'
                    and str(r.get('direction') or '').lower() == str(pick.get('direction') or '').lower()]
        elif pick.get('marketType') == 'spread':
            game = games.get(pick.get('gameId'))
            same = [r for r in game_rows if not r.get('athleteId') and r.get('market') == 'point spread'
                    and spread_side(r, game) == pick.get('direction')]
        else:
            continue
        book = provider_book(pick.get('book'))
        fresh = [r for r in same if r.get('state') == 'open' and provider_book(r.get('book')) == book and book
                 and isinstance(r.get('odds'), (int, float)) and instant(r.get('observedAt'))
                 and now - QUOTE_FRESH <= instant(r['observedAt']) <= now
                 and (pick.get('held', {}).get('afterPosting') or
                      (pick.get('reviewed') and not r.get('priceSuspect')) or
                      not (r.get('roleSuspect') or r.get('priceSuspect') or r.get('roleHold')))]
        if fresh:
            best = max(fresh, key=lambda r: (instant(r['observedAt']), number(r.get('line')) == number(pick.get('line'))))
            pick['quote'] = {'odds': best['odds'], 'line': best.get('line'), 'observedAt': best['observedAt']}


# ------------------------------------------------------------------ research

def build_research(context, reports, now, depth_charts=None):
    out = {'injuries': {}, 'changes': [], 'notes': []}
    for league in ('NFL', 'CFB'):
        block = (context.get('leagues') or {}).get(league) or {}
        teams = {}
        for team, data in (block.get('teams') or {}).items():
            listed = []
            for p in data.get('players', []):
                if str(p.get('status', '')).lower() == 'active':
                    continue
                try:
                    fresh = p.get('reportedAt') and now - features.when(p['reportedAt']) <= timedelta(days=21)
                except ValueError:
                    fresh = False
                if fresh:
                    listed.append({k: p.get(k) for k in ('id', 'name', 'position', 'status', 'injury', 'reportedAt', 'source')})
            if listed:
                chart = (depth_charts or {}).get(str(team)) if league == 'NFL' else None
                teams[team] = {'name': data.get('name'), 'players': injury_roles(listed, chart, now)}
        out['injuries'][league] = {'teams': teams, 'checkedAt': block.get('checkedAt'), 'status': block.get('status'),
                                   'coverage': block.get('coverage')}
        out['changes'] += [{'league': league, **c} for c in (block.get('changes') or [])][-40:]
    recent = sorted(reports, key=lambda r: r.get('publishedAt') or '', reverse=True)[:12]
    for report in recent:
        note = {'league': report.get('league'), 'publishedAt': report.get('publishedAt'),
                'title': report.get('title') or report.get('headline'),
                'takeaways': report.get('takeaways') or [], 'weeklyReview': report.get('weeklyReview') or [],
                'watch': [{k: w.get(k) for k in ('id', 'title', 'gameId', 'why', 'needs', 'nextReviewAt', 'player')}
                          for w in report.get('gameWatch') or []]}
        if note['takeaways'] or note['weeklyReview'] or note['watch']:
            out['notes'].append(note)
    return out


# ------------------------------------------------------------------ build

def santa_revisions(entries):
    """Every stored line of the games Secret Santa has used, oldest first, so a step keeps its first settlement time."""
    import hoops_store
    used = {(leg['league'], str(leg['eventId'])) for row in entries for leg in row.get('legs') or [row]
            if leg.get('league') and leg.get('eventId')}
    out = []
    for league in sorted({league for league, _ in used}):
        events = {event for name, event in used if name == league}
        folders = (hoops_store.STORE, ROOT / 'data' / 'sport-box') if league in ('NBA', 'CBB') else (boxscores.STORE,)
        for folder in folders:
            for path in sorted(folder.glob(f'{league.lower()}-*.jsonl')):
                rows = (json.loads(text) for text in boxscores.read_lines(path) if any(event in text for event in events))
                out += [row for row in rows if str(row['eventId']).split('-')[-1] in events]
    return out


def build(now=None):
    asset_versions.sync(ROOT / 'site', check=True)
    now = now or datetime.now(timezone.utc)
    slate = read(DATA / 'slate.json', {'games': []})
    reports = read(DATA / 'research.json', [])
    community = read(ROOT / 'data' / 'community.json', {'tickets': []})
    contract_bonus_reports = read(ROOT / 'data' / 'nfl-contract-bonuses.json', {})
    catalog = read(DATA / 'market-lines.json', {})
    identities = identity_colors(read(DATA / 'player-identity.json', {}))
    context = read(DATA / 'research-context.json', {})
    depth_charts = read(DATA / 'depth-charts.json', {}).get('teams', {})
    scoreboard = read(DATA / 'scoreboard.json', {})
    forecasts_v1 = {f['gameId']: f for f in read(DATA / 'forecasts.json', [])}
    records = features.load()
    weather_rows = weather.stored()
    stored = {f"{g['league']}-{g['eventId']}": g for g in records}
    forecasts = load_store('forecasts')
    captures = load_store('props')
    snap_players = snap_players_by_event()
    snaps = snaps_by_event(snap_players)
    names = {}
    for game in records:
        for p in game['players']:
            if p.get('name'):
                names[p['id']] = p['name']
    teams_meta = team_names(records, slate)
    # The current slate eventually rolls to the next season. Keep completed historical games available so an
    # older published play never loses its season/week/postseason identity when that happens.
    by_id = {key: {**game, 'id': key} for key, game in stored.items()}
    by_id.update({g['id']: g for g in slate.get('games', [])})
    first, latest = first_publications(reports)
    slip_store = betslips.load()
    odds_store = load_store('odds')
    books = {gid: rows[-1] for gid, rows in odds_store.items()}
    prop_store = load_store('prop-odds')
    prop_prices = {gid: rows[-1] for gid, rows in prop_store.items()}
    picks = [betslips.decorate(p, now=now, store=slip_store, odds=books, props=prop_prices)
             for p in board_picks(first, latest, by_id, identities, now)]
    import result_display
    for row in picks:
        if not row.get('result'):
            continue
        row['actual'] = result_display.clean_actual(row)
        row['resultDetail'] = result_display.detail(row, stored.get(row.get('gameId')))
    lines = catalog_lines(catalog, by_id, identities, now) + game_market_lines(slate, now, books, prop_prices)
    # College postseason projections stay off the board and out of selection until a person has checked
    # both rosters (owner, Dec 18: FAU 33-30 over UConn on the board; UConn led 28-0 at half).
    bowl = bowl_checks.load()
    # A "changed" check with an adjustment moves this build's in-memory copy of that game's v2 snapshots
    # (margin, total, both scores, win chance), so the card, its lean and every graded game line agree.
    # data/forecasts is never rewritten; the adjustment lives only in the append-only check store.
    for game_id, rows in forecasts.items():
        lineup = bowl_checks.state(by_id.get(game_id), bowl)
        if lineup and lineup['adjusted']:
            points = {key: lineup['adjustment'][key] for key in ('homePoints', 'totalPoints')}   # the line comes later
            forecasts[game_id] = [bowl_checks.adjust_snapshot(row, {**lineup, 'adjustment': points}) for row in rows]

    if OUT.exists():
        shutil.rmtree(OUT)
    window = [g for g in slate.get('games', []) if g.get('league') in ('NFL', 'CFB')
              and now - WINDOW_BACK <= features.when(g['kickoff']) <= now + WINDOW_AHEAD]
    grading = defaultdict(list)
    for row in (read(DATA / 'scoreboard-games.json', {}) or {}).values():
        for r in row:
            grading[r['gameId']].append({k: r.get(k) for k in ('model', 'margin', 'total', 'side', 'ou', 'closeMargin',
                                                                'closeTotal', 'closerMargin', 'closerTotal')})
    cards = []
    league_data = {}
    for league in ('NFL', 'CFB'):
        league_records = [g for g in records if g['league'] == league]
        current = max((g['season'] for g in league_records), default=now.year)
        team_logs = features.team_logs(league_records)
        defense_logs = features.defense_logs(league_records)
        rank_model = model_v2.Model(league, league_records, now, current, targets=('margin',))
        active = [team for team, games in rank_model.counts.items() if games and not rank_model.fcs(team)]
        strength = rating_ranks({str(team): rank_model.margin.team(team) for team in active})
        league_data[league] = {'team_logs': team_logs, 'player_logs': features.player_logs(league_records),
                               'defense': defense_table(league, defense_logs, current),
                               'defense_logs': defense_logs, 'strength': strength,
                               'fbs': sorted(model_v2.fbs_teams(league_records)) if league == 'CFB' else [],
                               'current': current, 'records': league_records}
    ticket_teams = annotate_tickets(picks, by_id, forecasts, league_data, identities)
    injuries_by_league = league_injuries(context)
    # Grade every open line before anything is written, so the board and the game pages agree.
    appearances = defaultdict(int)
    last_season = defaultdict(int)     # (player, team) -> games the season before this one
    for game in records:
        current = league_data[game['league']]['current']
        for player in game['players']:
            if game['season'] == current:
                appearances[player['id']] += 1
            elif game['season'] == current - 1 and player.get('team') is not None:
                last_season[(player['id'], str(player['team']))] += 1
    # A role is thin when this season has under three games AND last season did not settle it either:
    # a player with eight or more games for the same team last year is not a one-game guess.
    established = {key for key, n in last_season.items() if n >= ESTABLISHED_GAMES}
    cfb = league_data['CFB']
    fbs = model_v2.fbs_teams([g for g in cfb['records'] if g['season'] >= cfb['current'] - 1])
    paused = learned_pauses()
    import learning
    game_calibration = learning.load_policy().get('calibration') or {}
    for line in lines:
        game = by_id.get(line.get('gameId'))
        snapshot = (pregame(forecasts.get(game['id'], []), game['kickoff']) or [None])[-1] if game else None
        fcs = bool(game) and game['league'] == 'CFB' and not {str(game['home']['id']), str(game['away']['id'])} <= fbs
        thin = bool(snapshot and snapshot.get('sparse')) \
            or bool(line.get('athleteId')) and appearances[str(line['athleteId'])] < 3
        # v2 compresses FBS-FCS blowouts badly enough that any chance it gives there would mislead.
        line['grade'] = None if fcs else grade_line(line, snapshot, thin, game_calibration)
        if line['grade'] and f"{game['league']}/{'spread' if line.get('market') == 'point spread' else 'total'}" in paused:
            line['grade']['performanceCaution'] = True
            line['grade']['performanceNeed'] = 3.0
            if (line['grade'].get('edge') or 0) < 3.0:
                line['grade']['tier'] = 'pass'
        line['gradeNote'] = 'FBS vs FCS: v2 is not reliable here' if fcs and line.get('state') == 'open' else None
        hold_lineup(line, game, bowl)
    # College players have no ESPN feed of main lines: their board rows come from the priced feed's own main numbers.
    captures = {**feed_captures(prop_store, by_id, forecasts, names), **captures}
    # A stored capture can hold a line the game cannot produce; clean it before it reaches the board.
    for record in prop_prices.values():
        for book in (record.get('books') or {}).values():
            sharp_odds.drop_impossible(book.get('markets') or {})
    prop_calibration = learned_prop_calibration()
    lines += prop_rows(captures, by_id, forecasts, names, appearances, identities, now, prop_prices, established,
                       calibration=prop_calibration)
    for row in lines:
        hold_lineup(row, by_id.get(row.get('gameId')), bowl)
    for row in lines:
        if row.get('athleteId') and row.get('grade'):
            segment = f"{row['league']}/prop:{row.get('stat')}"
            market_record = next((r for r in (scoreboard.get('props') or {}).get('markets', [])
                                  if r.get('market') == row.get('stat')), {})
            closeness = market_record.get('closerThanLine') or [0, 0]
            behind = row['league'] == 'NFL' and market_record.get('graded', 0) >= 30 and closeness[0] < closeness[1]
            if segment in paused or behind:
                row['grade']['performanceCaution'] = True
                row['grade']['performanceNeed'] = 5.0
                if (row['grade'].get('edge') or 0) < 5.0:
                    row['grade']['tier'] = 'pass'
                    row['grade']['view'] = 'pass'
    guard_player_lines(lines, by_id, forecasts, league_data, now, prop_prices=prop_prices)
    for row in lines:
        if not row.get('roleSuspect'):
            continue
        game = by_id.get(row.get('gameId')) or {}
        snapshots = pregame(forecasts.get(row.get('gameId'), []), game.get('kickoff')) if game else []
        _, player = pricing.player_line(snapshots[-1], row.get('athleteId')) if snapshots else (None, None)
        role = role_sanity.VOLUME.get(row.get('stat'))
        if player and role:
            explanation = ('The starting quarterback or passing role is uncertain.'
                           if row.get('roleHold') == 'qb' else
                           'Projected workload is below the player’s recent role.')
            for stat, volume in role_sanity.VOLUME.items():
                field = pricing.PROJECTED.get(stat)
                if volume == role and field and field not in player.setdefault('underReview', []):
                    player['underReview'].append(field)
                if volume == role and field:
                    player.setdefault('reviewReasons', {})[field] = explanation
    for row in lines:
        game = by_id.get(row.get('gameId'))
        if game and row.get('grade') and row.get('books'):
            snapshot = (pregame(forecasts.get(game['id'], []), game['kickoff']) or [None])[-1]
            review_book_quotes(row, snapshot, game_calibration, prop_calibration, prop_prices.get(game['id']))
        if row.get('athleteId') and row.get('state') == 'open':
            pair = prop_pair(row, prop_prices.get(row.get('gameId')))
            if pair:
                row['pair'] = pair
            pairs = book_pairs(row, prop_prices.get(row.get('gameId')))
            if len(pairs) == 2:
                row['bookPairs'] = pairs
    lines = public_lines(lines, now)
    for row in lines:
        if row.get('athleteId'):
            listed_game = by_id.get(row.get('gameId')) or {}
            listed_spread = number((listed_game.get('market') or {}).get('spread'))
            row['garbageTime'] = bool(listed_game.get('league') == 'CFB' and listed_spread is not None
                                      and abs(listed_spread) >= 21)
    for row in lines:
        if row.get('athleteId') and row.get('stat') in ('passYds', 'att', 'cmp', 'recYds', 'rec'):
            game = by_id.get(row.get('gameId')) or {}
            snapshots = forecasts.get(row.get('gameId')) or []
            if game and snapshots:
                context_row = player_matchup_context(game, snapshots[-1], row)
                row['qbNews'] = qb_news(injuries_by_league.get(game['league'], {}).get(
                    str(context_row.get('team')), [])) or None
    values = sheet_values(lines, now)
    trend_injuries = {league: {team: block.get('players', []) for team, block in
                      ((context.get('leagues') or {}).get(league, {}).get('teams') or {}).items()}
                      for league in ('NFL', 'CFB')}
    trends = season_trends.build(window, league_data, lines, prop_prices, now, trend_injuries)
    line_lookup = {(row.get('gameId'), str(row.get('athleteId')), row.get('stat'), row.get('direction'),
                    row.get('line'), row.get('book'), row.get('odds')): row for row in lines}
    for row in trends:
        matched = line_lookup.get((row.get('gameId'), str(row.get('athleteId')), row.get('stat'), row.get('direction'),
                                   row.get('line'), row.get('book'), row.get('odds')))
        if matched and (matched.get('roleSuspect') or matched.get('priceSuspect')):
            row['roleSuspect'] = bool(matched.get('roleSuspect'))
            row['priceSuspect'] = bool(matched.get('priceSuspect'))
        grade = (matched or {}).get('grade') or {}
        if isinstance(grade.get('projection'), (int, float)):
            row['projection'] = grade['projection']
            history_values = [h['value'] for h in (row.get('history') or [])[-10:] if isinstance(h.get('value'), (int, float))]
            average = sum(history_values) / len(history_values) if history_values else None
            row['uncertainGap'] = bool(average and abs(row['projection'] - average) / average > .3)
        row['priceClears'] = bool(grade.get('calibrated') is True
                                  and (grade.get('view') or grade.get('tier')) in ('lean', 'strong')
                                  and not grade.get('thin') and not grade.get('limited')
                                  and (grade.get('edge') or 0) > 0)
        if row.get('stat') in ('passYds', 'att', 'cmp', 'recYds', 'rec'):
            team = str((row.get('team') or {}).get('id') or '')
            row['qbNews'] = qb_news(trend_injuries.get(row['league'], {}).get(team, [])) or None
    # The play page and its compact hit strip use the same opponent-adjusted evidence as Trends and the Prep List.
    for pick in picks:
        if not pick.get('athleteId'):
            continue
        stat = pricing.market_of(pick)
        matched = next((row for row in trends if row.get('gameId') == pick.get('gameId')
                        and str(row.get('athleteId')) == str(pick.get('athleteId')) and row.get('stat') == stat
                        and number(row.get('line')) == number(pick.get('line'))
                        and row.get('direction') == pick.get('direction')), None)
        if matched:
            pick['dvp'] = matched.get('dvp')
            pick['vsQuality'] = matched.get('vsQuality')
            pick['opponentAdjustment'] = matched.get('opponentAdjustment')
            pick['includesPriorSeason'] = bool(matched.get('includesPriorSeason'))
            if pick.get('hitStrip') is not None:
                pick['hitStrip'].update(dvp=matched.get('dvp'), vsQuality=matched.get('vsQuality'),
                                        opponentAdjustment=matched.get('opponentAdjustment'),
                                        includesPriorSeason=bool(matched.get('includesPriorSeason')))
    prep = prep_list(trends, lines, picks, league_data, now)
    nfl_info = league_data['NFL']
    quarter_charts = build_player_charts('NFL', window, forecasts, nfl_info['player_logs'], nfl_info['current'], [], now)
    write_trends(trends + quarter_trends(quarter_charts, nfl_info['records'], now), now)
    football_players = {league: build_players(
        league, league_data[league]['records'], snaps if league == 'NFL' else {}, teams_meta, trends)
        for league in ('NFL', 'CFB')}
    football_indexes = {league: {str(entry[0]): entry for entry in data[0]}
                        for league, data in football_players.items()}
    write(OUT / 'contract-bonuses.json', {'reports': contract_bonus_index(
        by_id, contract_bonus_reports, {g['id'] for g in window}, football_indexes['NFL'])})
    gap_rows = market_read.load_rows()
    first_quarter_slate = []
    # Every displayed score meets the current line halfway, so each new report shows up with the next build
    # (owner, Dec 30). The last pregame line is kept through the game the way the basketball numbers are.
    archive = os.environ.get('KOOKN_PROJECTION_CACHE')
    line_cache = Path(archive) / 'football-lines.json' if archive else None
    met_lines = live_line.football_lines(window, read(line_cache, {}) if line_cache else {}, now, instant, market)
    if line_cache:
        write(line_cache, met_lines)
    for game in sorted(window, key=lambda g: (g['kickoff'], g['id'])):
        snaps_for = pregame(forecasts.get(game['id'], []), game['kickoff'])
        latest_snap = snaps_for[-1] if snaps_for else None
        block = market_read.read(game, latest_snap, books.get(game['id']), gap_rows) if game.get('state') == 'pre' else None
        lineup = bowl_checks.state(game, bowl)
        met = met_lines.get(game['id']) or (lineup or {}).get('adjustment') or {}
        if latest_snap:
            shown = live_line.snapshot(latest_snap, met.get('homeLine'), met.get('bookTotal'))
            snaps_for, latest_snap = [*snaps_for[:-1], shown], shown
        card = game_card(game, forecasts_v1, latest_snap, names, identities, block, paused, values.get(game['id']),
                         league_data[game['league']]['strength'])
        card['fcs'] = game['league'] == 'CFB' and not {str(game['home']['id']), str(game['away']['id'])} <= fbs
        if lineup and lineup['adjustment']:
            lineup['adjustment'] = {**lineup['adjustment'], **{key: met[key] for key in ('homeLine', 'bookTotal')
                                                               if met.get(key) is not None}}
        if lineup:
            card['bowlCheck'] = {key: lineup[key] for key in ('status', 'held', 'adjusted', 'adjustment', 'title',
                                                              'note', 'checkedAt', 'sources')}
        if lineup and lineup['held']:
            # The stored forecast is untouched; the board just does not show or use it.
            hold_card(card)
            snaps_for, latest_snap = [], None
        elif lineup and lineup['adjusted']:
            # Backtest gap percentiles describe the raw model, not a hand adjustment.
            card['marketRead'] = None
            if 'homeLine' in lineup['adjustment']:
                card['lean'] = card['value'] = None   # it already meets the book halfway
        card['upsetWatch'] = research_views.upset_watch(card, now, latest_snap)
        if card['upsetWatch'] and lineup and lineup['adjusted']:
            card['upsetWatch']['warnings'].append(f"{lineup['title']}: {lineup['note']}")
        # Player reads come from player projections that do not know who opted out.
        player_snap = None if lineup and (lineup['held'] or lineup['adjusted']) else latest_snap
        info = league_data[game['league']]
        injuries = injuries_by_league[game['league']]
        card.update(game_context.navigator(game, card, lines, picks, now))
        if lineup and lineup['held']:
            card['plainGap'] = None     # its "older than four hours" fallback would misstate why no number shows
        card['whyDiffer'] = game_context.why_differ(game, card, latest_snap, info['team_logs'],
                                                     info['strength'], injuries, lines, now,
                                                     weather_rows.get(game['id'])) \
            if not (lineup and (lineup['held'] or lineup['adjusted'])) else None
        cards.append(slate_card(card))
        favorites = favorite_lines(game, player_snap, lines, now, info['player_logs'])
        detail = game_detail(card, game, stored.get(game['id']), snaps_for, captures.get(game['id'], []), lines, picks,
                          names, info['team_logs'], info['defense'], injuries, depth_charts, info['records'],
                          snap_players, now, grading, favorites,
                          [r for r in trends if r['gameId'] == game['id']],
                          model_reads(game, player_snap, lines, now, info['player_logs'])
                          if game.get('state') == 'pre' and features.when(game['kickoff']) > now else
                          archived_model_reads(game, player_snap, captures.get(game['id'], []), names,
                                               now, info['player_logs']),
                          alternate_research(game, player_snap, prop_prices.get(game['id']), names,
                                             info['player_logs'], now, [r for r in lines if r.get('gameId') == game['id']]))
        market_players = {str(pid) for pid in (detail.get('props') or {}).get('lines', {})}
        market_players.update(str(row['athleteId']) for row in detail['lines'] + detail['modelReads']
                              if row.get('athleteId'))
        detail['bookLines'] = listed_props.rows(
            game, prop_prices.get(game['id']), football_indexes[game['league']].values(),
            {(str(row['athleteId']), row.get('stat')) for row in detail['lines']
             if row.get('athleteId') and row.get('line') is not None and not row.get('alternate')
             and not row.get('priceSuspect') and row.get('odds') is not None}) if features.when(game['kickoff']) > now else []
        market_players.update(row['athleteId'] for row in detail['bookLines'])
        detail['marketPlayers'] = matchup_market_players(
            market_players, football_indexes[game['league']], game, depth_charts, now,
            final_box=stored.get(game['id']))
        if game['league'] == 'NFL':
            detail['firstQuarterPlayers'] = matchup_first_quarter(
                game, football_indexes['NFL'], football_players['NFL'][1], depth_charts, now, stored.get(game['id']))
            if day(game['kickoff']) >= day(now.isoformat()) and game.get('seasonType') in (2, 3):
                first_quarter_slate.extend(first_quarter_slate_rows(game, detail['firstQuarterPlayers']))
        if game.get('state') == 'pre' and features.when(game['kickoff']) > now:
            listed = {str(row.get('id')) for side in ('away', 'home')
                      for row in (((detail.get('forecast') or {}).get('players') or {}).get(side) or {}).get('players') or []}
            detail['recentValues'] = recent_player_values(game, sorted(listed | market_players), info['player_logs'])
            detail['positionGames'] = football_position_games(game, info['records'], snap_players, now)
        detail['lines'] = [reader_line(row) for row in detail['lines']]
        bonuses = contract_bonus_rows(card, contract_bonus_reports, football_indexes['NFL'])
        if bonuses:
            detail['contractBonuses'] = bonuses
        write(OUT / 'games' / f"{game['id']}.json", detail)
    write(OUT / 'first-quarter-slate.json', {'players': first_quarter_slate})
    summary = {'live': [{k: g[k] for k in ('league', 'model', 'season', 'summary')} for g in scoreboard.get('live', [])],
               'backtest': [{k: g[k] for k in ('league', 'model', 'season', 'summary')} for g in scoreboard.get('backtest', [])],
               'picks': (scoreboard.get('picks') or {}).get('summary')}
    freshness = {'slate': slate.get('updatedAt'),
                 'boxscores': max((g['retrievedAt'] for g in records), default=None),
                 'forecasts': max((s['publishedAt'] for rows in forecasts.values() for s in rows), default=None),
                 'injuries': ((context.get('leagues') or {}).get('NFL') or {}).get('checkedAt'),
                 'props': max((c['retrievedAt'] for rows in captures.values() for c in rows), default=None)}
    annotate_quotes(picks, lines, by_id, now)
    # Keep operational timing available to the owner locally, never in the hosted app payloads.
    write(ROOT / 'work' / 'desk-status.json', {'generatedAt': stamp(now), 'deskRuns': desk_runs(),
                                               'afterPostingHolds': [p['id'] for p in picks if (p.get('held') or {}).get('afterPosting')]})
    community_records = __import__('community_record').build(ROOT)
    # Today is a complete all-sports publication feed, not a football feed that
    # depends on a second browser request to reconstruct basketball.  The sport
    # ledgers remain the immutable sources; these receipt-backed adapters are
    # merged only for presentation and de-duplicated by original play id.
    cbb_public = cbb_record_picks(now)
    import hoops_store
    nba_finals = hoops_store.load('NBA')
    nba_public = nba_record_picks(now, team_finals=nba_finals)
    nba_fun = nba_fun_picks(now)
    nba_boxes = list({row['eventId']: row for path in (ROOT / 'data' / 'sport-box').glob('nba-*.jsonl')
                      for row in boxscores.read_store(path)}.values())
    # Today only: record.json keeps the audited rows exactly as the NBA ledger gives them.
    strips = {p['id']: strip for p in nba_public if not p.get('result') and (strip := nba_hit_strip(p, nba_boxes))}
    posted_records = list({p['id']: p for p in picks + cbb_public + nba_public + community_records + nba_fun}.values())
    open_ids = {p['id'] for p in posted_records if not p.get('result')}
    posted_log = read(ROOT / 'data/x-posted.json', {}).get('posts', [])
    slips = {key: url for key, url in slip_urls(posted_log).items() if key in open_ids}
    worse_slips = {key: True for key in slip_worse(posted_log) if key in slips}
    import daily_potd
    daily_potd.mark_delivered(posted_records, read(ROOT / 'data/x-posted.json', {}).get('posts', []), ROOT, now)
    import morning_brief
    write(OUT / 'today.json', {'generatedAt': stamp(now), 'freshness': freshness,
                               'morningBrief': morning_brief.public_brief(now),
                               'health': research_views.health(freshness, now), 'games': cards,
                               'picks': recent_picks(posted_records, now),
                               'historyFile': 'record.json', 'model': summary, 'strips': strips, 'slips': slips,
                               'slipWorse': worse_slips,
                               # Kitchen Ticket Today (decision 22): Prep List rows, the date line's last W-L, the
                               # stub's season record, all chosen here, never in the browser.
                               'prep': prep, 'lastSlate': last_slates(posted_records, eastern_date(now).isoformat()),
                               'since': since_records(posted_records),
                               'season': season_records(posted_records, now)})
    import featured as featured_store     # the day's Pick of the Day, whose card feed.py draws under its -potd name
    write(OUT / 'today-hero.json', today_hero(posted_records, now, featured_store.of_day(eastern_date(now).isoformat()),
                                              ticket_teams, strips))
    import ticket_climb_route  # ladder/gates use build_site constants; import after this module is initialized
    route_state, _ = ticket_climb_route.from_stores(ticket_climb_route.gates.Stores(), now)
    import same_day
    write(OUT / 'record.json', {'generatedAt': stamp(now),
                                'picks': [{**pick, 'card': record_card(pick)} for pick in picks],
                                # Basketball has immutable sport ledgers, but Results is the all-sports public
                                # truth. Keep the football array byte-compatible for record_audit and publish only
                                # rows with an observed Discord or X receipt in separately audited adapters.
                                'cbbPicks': cbb_public,
                                'nbaPicks': nba_public,
                                'funPicks': nba_fun,
                                'communityPicks': community_records,
                                'climbRoute': ticket_climb_route.public_route(route_state),
                                'climbBreak': climb_break(now),
                                'sameDay': same_day.public()})
    generated = stamp(now)
    line_index = line_payload.manifest(lines, generated)
    for league, name in line_index['files'].items():
        write(OUT / name, {'generatedAt': generated, 'league': league,
                           'lines': [reader_line(row, book_reviews=True) for row in lines if row.get('league') == league]})
    for league in ('NFL', 'CFB'):
        info = league_data[league]
        charts = build_player_charts(league, window, forecasts, info['player_logs'], info['current'], lines, now)
        index, shards, leaders, leader_season = football_players[league]
        validate_player_coverage(league, charts, index, shards)
        write(OUT / 'player-charts' / f'{league}.json', charts)
        write(OUT / f'kvb-{league}.json', build_kvb_charts(charts,
              [row for row in lines if row.get('league') == league],
              [pick for pick in picks if pick.get('league') == league], now))
        write(OUT / 'players' / f'{league}.json', {'keys': list(LOG_KEYS), 'shards': SHARDS[league], 'players': index,
                                                   'leaders': leaders, 'season': leader_season})
        write_player_shards(league, index, shards, leader_season, LOG_KEYS)
        directory, files = build_teams(league, info['records'], info['team_logs'], info['defense_logs'], teams_meta,
                                       identities, info['current'])
        if league == 'CFB':
            defense = directory.pop('defense')
            directory['defenseFile'] = 'teams/CFB-defense.json'
            write(OUT / 'teams' / 'CFB-defense.json', {'generatedAt': stamp(now), 'defense': defense})
        write(OUT / 'teams' / f'{league}.json', directory)
        for team, payload in files.items():
            write(OUT / 'teams' / league / f'{team}.json', payload)
    write(OUT / 'research.json', {'generatedAt': stamp(now), **build_research(context, reports, now, depth_charts)})
    write(OUT / 'sport-research.json', sport_research.build(now))
    import cbb_today
    cbb = cbb_today.build(now)
    for game in cbb['games']:
        live_line.hoops(game)
    import cbb_picks
    cbb['picks'] = cbb_picks.payload(delivered=cbb_public)
    cbb_sheets, cbb['sheets'] = cbb_today.exports(cbb)
    cbb['modelCheck'] = hoops_model_check('CBB')
    mark_big_games(cbb['games'])
    sports_scoreboard = read(DATA / 'sports.json', {}).get('leagues') or {}
    archive = os.environ.get('KOOKN_PROJECTION_CACHE')
    keep_pregame_projections(cbb, sports_scoreboard.get('CBB'), Path(archive) / 'cbb.json' if archive else None, now)
    write(OUT / 'cbb.json', cbb)
    for filename, svg in cbb_sheets.items():
        (OUT / filename).write_text(svg, encoding='utf-8')
    import nba_today
    nba_scoreboard = sports_scoreboard.get('NBA')
    nba = nba_today.build(now, boxes=nba_boxes, delivered=nba_public, scoreboard=nba_scoreboard,
                          team_finals=nba_finals, prop_limit=None)
    nba['morningBrief'] = morning_brief.public_brief(now)
    nba_overview, nba_props = nba_today.public_payloads(nba)
    nba_matchup_props = nba_today.matchup_prop_payloads({
        'generatedAt': nba['generatedAt'], 'rows': nba['playerProps']['rows'],
    })
    nba_overview['matchupPropEvents'] = list(nba_matchup_props)
    nba_overview['modelCheck'] = hoops_model_check('NBA')
    # The short Favorite lines list, who does more without a teammate, and how tonight's lines have moved.
    try:
        nba_extras, short_list = short_lists(nba, nba_overview, nba_boxes, cards, league_data, injuries_by_league,
                                             [*posted_records, *nba_public, *cbb_public, *nba_fun], now)
    except (ArithmeticError, AttributeError, LookupError, OSError, TypeError, ValueError) as error:
        # An extra must never hold back the site.
        print(f'best lines: HELD - {type(error).__name__}: {error}')
        nba_extras, short_list = {}, []
    write(OUT / 'best-lines.json', {'generatedAt': stamp(now), 'lines': short_list})
    draft_games = {row.get('gameId') for row in lines}
    draft_games.update(f"NBA-{row['eventId']}" for row in nba_props.get('rows', []) if row.get('eventId'))
    line_index['matchups'] = {g['id']: label for g in (*cards, *nba_overview['games'])
                              if g.get('id') in draft_games and (label := matchup_label(g))}
    write(OUT / 'lines.json', line_index)
    for game in nba_overview['games']:
        if (game.get('status') or 'scheduled') == 'scheduled' and instant(game['kickoff']) > now:
            live_line.hoops(game)
    keep_pregame_projections(nba_overview, nba_scoreboard, Path(archive) / 'nba.json' if archive else None, now)
    write(OUT / 'nba.json', nba_overview)
    write(OUT / 'nba-props.json', nba_props)
    for event, payload in nba_matchup_props.items():
        write(OUT / 'nba-props' / f'{event}.json', payload)
    nba_index, nba_shards, nba_season = build_nba_players(nba_boxes)
    write(OUT / 'players' / 'NBA.json', {'keys': list(NBA_LOG_KEYS), 'shards': SHARDS['NBA'],
                                         'players': nba_index, 'season': nba_season})
    write_player_shards('NBA', nba_index, nba_shards, nba_season, NBA_LOG_KEYS)
    write_basketball_matchups('NBA', nba_overview, nba_scoreboard, nba_index, nba_public,
                              opponent_position_games(nba_boxes, nba_season), box_histories(nba_boxes, nba_season),
                              nba_extras)
    cbb_boxes = list({row['eventId']: row for path in (ROOT / 'data' / 'sport-box').glob('cbb-*.jsonl')
                      for row in boxscores.read_store(path)}.values())
    import secret_santa
    santa_entries = read(ROOT / 'data' / 'secret-santa.json', [])
    santa_finals = {'NBA': nba_finals, 'CBB': hoops_store.load('CBB')} if santa_entries else {}
    try:
        santa = secret_santa.build(santa_entries, records, santa_finals, now, nba_boxes + cbb_boxes,
                                   santa_revisions(santa_entries))
    except ValueError as error:                 # an unlisted page must never hold back the public site
        print(f'secret santa: HELD - {error}')
        santa = {'held': True}
    write(OUT / 'secret-santa.json', santa)
    cbb_index, cbb_shards, cbb_season = build_basketball_players(cbb_boxes, 'CBB')
    write(OUT / 'players' / 'CBB.json', {'keys': list(NBA_LOG_KEYS), 'shards': SHARDS['CBB'],
                                         'players': cbb_index, 'season': cbb_season,
                                         'projectionNote': 'Kook’n research projections use recorded player performance and minutes.'})
    write_player_shards('CBB', cbb_index, cbb_shards, cbb_season, NBA_LOG_KEYS)
    write_basketball_matchups('CBB', cbb, sports_scoreboard.get('CBB'), cbb_index, [],
                              opponent_position_games(cbb_boxes, cbb_season), box_histories(cbb_boxes, cbb_season))
    import shutil as nba_copy
    nba_preview = ROOT / 'design/final/nba-trial-preview.png'
    if nba_preview.exists():
        (ROOT / 'site/data/cards').mkdir(parents=True, exist_ok=True)
        nba_copy.copyfile(nba_preview, ROOT / 'site/data/cards/nba-trial-preview.png')
    write_vegas(now, records)
    return len(cards)


def write_vegas(now, records):
    """Vegas vs reality is one optional history panel. A failure drops only its file, so payload_budget reports
    vegas:missing and the view shows its retry state; it never blocks the publish of the record and the site."""
    try:
        payload = vegas.build(now, football=records)
    except Exception as error:
        print(f'Vegas vs reality skipped: {type(error).__name__}: {error}', file=sys.stderr)
        return False
    write(OUT / 'vegas.json', payload)
    return True


# Week 1's "My final five", from the screenshot import, which predates the favorite flag. The report is
# part of the record and is never edited, so the five are named here, as the old site named them.
FAVORITES_BEFORE_FLAG = {'w1-loveland-rec', 'w1-mayfield-pass', 'w1-otton-rec', 'w1-pollard-carries', 'w1-bateman-rec'}


def first_of(pick, recent, field):
    """A published field as first published; only when the first publication left it empty, a later report's."""
    return pick.get(field) if pick.get(field) is not None else recent.get(field)


def original_x_post(attempts, now):
    """Return the first verified public status URL for this pick's own attempts."""
    matches = []
    for entry in attempts:
        if entry.get('kind') not in ('buffer:play', 'buffer:nba-trial', 'buffer:cbb-pick'):
            continue
        if entry.get('cancelledAt') or entry.get('deletedAt'):
            continue
        sent = instant(entry.get('sentAt'))
        if sent is None or sent > now:
            continue
        match = re.fullmatch(r'https://(?:x\.com|twitter\.com)/'
                             r'(?:keenkooks|1753110091912413184)/status/([0-9]{15,22})/?',
                             str(entry.get('link') or ''), re.IGNORECASE)
        if match and match[1] == str(entry.get('tweetId') or ''):
            matches.append((sent, match[1]))
    if matches:
        return f'https://x.com/keenkooks/status/{min(matches)[1]}'
    return None


# Owner, Nov 30: the Climb is on break until Secret Santa ends. Dated, so it lifts by itself; the Climb page shows the
# note only while no step is open. The ladder ledger and its record are untouched.
# Owner, Dec 7 ended the break early for the public Christmas Tasting Menu, so the note stops on Dec 7.
CLIMB_BREAK = {'until': '2026-12-07', 'note': 'The Climb is on break. Back after Christmas.'}


def climb_break(now):
    """The Climb page's break note while the dated pause lasts, else None."""
    return dict(CLIMB_BREAK) if eastern_date(now).isoformat() < CLIMB_BREAK['until'] else None


def hoops_model_check(league, root=ROOT):
    """How the basketball model's side and total did against the closing line whenever it disagreed by at least half
    a point, replayed over past seasons (data/model/hoops-backtest-<league>.json). Shown to readers as evidence beside
    the model's numbers; it is a count of results, never a probability."""
    rows = read(root / 'data' / 'model' / f'hoops-backtest-{league.lower()}.json', {}).get('rows') or []
    check = {}
    for name, model, close, actual in (('side', 'margin', 'closeMargin', 'actualMargin'),
                                       ('total', 'total', 'closeTotal', 'actualTotal')):
        won = lost = 0
        for row in rows:
            values = (row.get(model), row.get(close), row.get(actual))
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
                continue
            mine, line, final = values
            if abs(mine - line) < 0.5:
                continue
            result = (final - line) * (1 if mine > line else -1)
            won, lost = won + (result > 0), lost + (result < 0)
        check[name] = [won, lost]
    # The straight-up winner the model's margin picked, and the same for only the games where it picked the team the
    # closing spread had as the underdog (the Games board's upset alerts).
    for name, upset_only in (('winner', False), ('upset', True)):
        won = lost = 0
        for row in rows:
            mine, line, final = row.get('margin'), row.get('closeMargin'), row.get('actualMargin')
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (mine, final)) or not mine or not final:
                continue
            if upset_only and (not isinstance(line, (int, float)) or isinstance(line, bool) or not line or (mine > 0) == (line > 0)):
                continue
            won, lost = won + ((mine > 0) == (final > 0)), lost + ((mine > 0) != (final > 0))
        check[name] = [won, lost]
    seasons = sorted({row['season'] for row in rows if isinstance(row.get('season'), int)})
    return {'basis': 'replayed', 'seasons': seasons, **check} if seasons and sum(check['side']) else None


MARKET_MOVE_MIN_AFTER = timedelta(minutes=30)   # earlier than this, the market has had no time to move


def nba_quote_index(events, root=ROOT):
    """Stored main-line player quotes for the given NBA events, keyed by (event, athlete, stat, book)."""
    index = defaultdict(list)
    for path in sorted((root / 'data' / 'nba-capture' / 'player-quotes').glob('nba-*.jsonl')):
        with path.open(encoding='utf-8') as handle:
            for line in handle:
                if not any(f'"eventId":"{event}"' in line for event in events):
                    continue
                quote = json.loads(line)
                if quote.get('kind') == 'main':
                    index[(str(quote.get('eventId')), str(quote.get('athleteId')), quote.get('stat'),
                           quote.get('book'))].append(quote)
    return index


def market_move(pick, quotes, now):
    """Did the market move toward a posted NBA prop before tip? The last stored quote at the pick's own book, taken
    at least 30 minutes after posting and before the start, against the posted line and price. Line moves decide by
    direction; at the same line, the side's break-even chance must move by half a point. Shown with how long
    before tip the quote was taken; it is a market read, never a result, and only once the game has started."""
    side, odds, line = pick.get('direction'), pick.get('odds'), pick.get('line')
    tip, posted = instant(pick.get('kickoff')), instant(pick.get('publishedAt'))
    if side not in ('over', 'under') or type(odds) is not int or not isinstance(line, (int, float)) \
            or not tip or not posted or tip > now:
        return None
    event = str(pick.get('gameId') or '').removeprefix('NBA-')
    seen = [q for q in quotes.get((event, str(pick.get('athleteId')), pick.get('market'), pick.get('book')), [])
            if (at := instant(q.get('retrievedAt'))) and posted + MARKET_MOVE_MIN_AFTER <= at < tip
            and type(q.get(side)) is int and isinstance(q.get('line'), (int, float))]
    if not seen:
        return None
    last = max(seen, key=lambda q: q['retrievedAt'])
    if last['line'] != line:
        points = None
        moved = 'toward' if (last['line'] > line) == (side == 'over') else 'against'
    else:
        change = 100 * (pricing.break_even(last[side]) - pricing.break_even(odds))
        points = round(change, 1)
        moved = 'toward' if change >= 0.5 else 'against' if change <= -0.5 else 'flat'
    return {'line': last['line'], 'odds': last[side], 'at': last['retrievedAt'], 'moved': moved, 'points': points,
            'minutesBefore': int((tip - instant(last['retrievedAt'])).total_seconds() // 60)}


def public_delivery(entry):
    """Public delivery clocks only; pick links are validated separately."""
    discord = entry.get('discord') or {}
    cancelled = bool(entry.get('cancelledAt') or entry.get('deletedAt'))
    return {'discordAt': discord.get('sentAt') if discord.get('state') == 'sent' else None,
            'xAt': entry.get('sentAt'),
            'restoredAt': entry.get('restoredAt'), 'cancelled': cancelled, 'failed': bool(entry.get('error'))}


def matchup_label(game):
    teams = game.get('teams') or game
    names = []
    for side in ('away', 'home'):
        team = teams.get(side) or {}
        name = team.get('shortName') or team.get('short') or team.get('name') or team.get('abbreviation')
        if not name:
            return None
        names.append(name)
    return (' vs ' if game.get('neutral') else ' at ').join(names)


def pick_source_facts(review, valid_url):
    """Publish the cited fact and its public page, without the rest of the review packet."""
    facts = []
    for source in review.get('sources') or []:
        if not isinstance(source, dict):
            continue
        url, fact = source.get('url'), source.get('fact')
        # A note in desk shorthand stays in the stored review; the public page shows only plain game facts.
        if isinstance(fact, str) and fact.strip() and valid_url(url) and not public_copy.issues(fact):
            facts.append({'url': url, 'fact': fact.strip()})
    return facts


def cbb_record_picks(now=None, root=ROOT):
    """Normalize delivered college-basketball picks for the shared Results surface."""
    import cbb_picks

    now = now or datetime.now(timezone.utc)
    log = read(root / 'data' / 'x-posted.json', {'posts': []})
    receipts_by_id = defaultdict(list)
    for entry in log.get('posts') or []:
        if entry.get('kind') == 'buffer:cbb-pick' and entry.get('cbbPick') is True and entry.get('id'):
            receipts_by_id[entry['id']].append(entry)

    rows = []
    for play in cbb_picks.public_rows(root / 'data' / 'cbb-picks'):
        published = instant(play.get('publishedAt'))
        if not published or published > now:
            continue
        attempts = receipts_by_id.get(play['id'], [])
        discord_at = max((instant((entry.get('discord') or {}).get('sentAt')) for entry in attempts
                          if (entry.get('discord') or {}).get('state') == 'sent'), default=None)
        x_at = max((instant(entry.get('sentAt')) for entry in attempts if entry.get('sentAt')), default=None)
        if not discord_at and not x_at:
            continue

        row = dict(play)
        settled = instant(row.get('settledAt'))
        if not settled or settled > now:
            for key in ('result', 'actual', 'settledAt', 'resultSource'):
                row.pop(key, None)
        game = row.get('game') if isinstance(row.get('game'), dict) else {}
        review = row.get('review') if isinstance(row.get('review'), dict) else {}
        sources = [source.get('url') for source in review.get('sources') or []
                   if isinstance(source, dict) and str(source.get('url') or '').startswith('https://')]
        title = cbb_picks.selection(row)
        result_detail = None
        if row.get('result') and row.get('actual') is not None:
            margin = abs(float(row['actual']) + float(row['line'])) if row.get('marketType') == 'spread' else abs(float(row['actual']) - float(row['line']))
            verb = 'cleared' if row['result'] == 'win' else 'missed' if row['result'] == 'loss' else 'landed'
            result_detail = f"{cbb_picks.result_detail(row)} · {verb} by {margin:g}"
        rows.append(betslips.decorate({
            'id': row['id'], 'league': 'CBB', 'kind': 'gamePicks', 'lane': 'best_bet',
            'title': title, 'displayTitle': title, 'matchup': matchup_label(game), 'marketType': row.get('marketType'),
            'direction': row.get('direction'), 'line': row.get('line'), 'odds': row.get('odds'),
            'book': row.get('book'), 'displayBook': row.get('book'), 'riskUnits': row.get('riskUnits'),
            'kickoff': row.get('kickoff') or game.get('kickoff'), 'publishedAt': row.get('publishedAt'),
            'quotedAt': (row.get('quote') or {}).get('checkedAt'), 'settledAt': row.get('settledAt'),
            'result': row.get('result'), 'actual': row.get('actual'), 'resultDetail': result_detail,
            'season': row.get('season') or game.get('season'), 'seasonType': row.get('seasonType') or game.get('seasonType'),
            'gameId': row.get('eventId') or game.get('id'),
            'gameIds': row.get('gameIds') or [row.get('eventId') or game.get('id')], 'posted': True,
            'status': 'settled' if row.get('result') else 'active', 'modelLean': False,
            'selectionPolicy': row.get('selectionMethod'), 'reason': review.get('why'), 'why': review.get('why'),
            'risk': review.get('countercase'), 'sources': list(dict.fromkeys(sources)),
            'sourceFacts': pick_source_facts(review, cbb_picks.web),
            'delivery': {'discordAt': stamp(discord_at) if discord_at else None,
                         'xAt': stamp(x_at) if x_at else None,
                         'originalX': original_x_post(attempts, now),
                         'restoredAt': None, 'cancelled': False, 'failed': False},
            'card': None,
        }, now=now))
    return sorted(rows, key=lambda row: (str(row.get('kickoff') or ''), row['id']))


def reviewed_case(pick):
    """A play the desk chose by hand: the site shows its reason and facts, never a formula number next to them."""
    if not (pick.get('sourceReview') or {}).get('why'):
        return {}
    case = play_case.facts(pick)
    return {'reviewed': True, **({'case': case} if case else {})}


def nba_fun_picks(now=None, root=ROOT):
    import nba_fun_record
    posts = read(root / 'data/x-posted.json', {'posts': []})['posts']
    return nba_fun_record.public_rows(root, posts, now or datetime.now(timezone.utc))


def nba_record_picks(now=None, root=ROOT, *, team_finals=()):
    """Normalize actually delivered NBA picks for the shared Results surface.

    NBA originals remain in their append-only NBA store.  This display adapter does
    not copy a private admission into the public record: a real Discord or X receipt
    is required, and a settlement is exposed only after its recorded settlement time.
    """
    import nba_prop_release
    import nba_reviewed_props
    from nba_today import matched_final_scores
    import nba_trial_runtime

    now = now or datetime.now(timezone.utc)
    log = read(root / 'data' / 'x-posted.json', {'posts': []})
    receipts_by_id = defaultdict(list)
    for entry in log.get('posts') or []:
        if entry.get('kind') == 'buffer:nba-trial' and entry.get('nbaPick') is True and entry.get('id'):
            receipts_by_id[entry['id']].append(entry)

    finals = {str(final.get('eventId')): final for final in team_finals}
    labels = nba_prop_release.STATS
    rows = []
    for play in nba_trial_runtime.public_rows(root / 'data' / 'nba-trial'):
        published = instant(play.get('publishedAt'))
        if not published or published > now:
            continue
        attempts = receipts_by_id.get(play['id'], [])
        discord_at = max((instant((entry.get('discord') or {}).get('sentAt')) for entry in attempts
                          if (entry.get('discord') or {}).get('state') == 'sent'), default=None)
        x_at = max((instant(entry.get('sentAt')) for entry in attempts if entry.get('sentAt')), default=None)
        if not discord_at and not x_at:
            continue

        row = dict(play)
        settled = instant(row.get('settledAt'))
        if not settled or settled > now:
            for key in ('result', 'actual', 'settledAt', 'settlementReason'):
                row.pop(key, None)
        stat_name = labels.get(row.get('stat'), row.get('stat') or 'result')
        title = nba_prop_release.selection(row)
        result_detail = None
        if row.get('result') and row.get('actual') is not None:
            margin = abs(float(row['actual']) - float(row['line']))
            verb = 'cleared' if row['result'] == 'win' else 'missed'
            unit = stat_name[:-1] if row['actual'] == 1 and stat_name.endswith('s') else stat_name
            result_detail = f"{row['actual']:g} {unit} · {verb} by {margin:g}"
        review = row.get('sourceReview') if isinstance(row.get('sourceReview'), dict) else {}
        game = row.get('game') if isinstance(row.get('game'), dict) else {}
        event_id = row.get('eventId') or game.get('id')
        final = finals.get(str(event_id).removeprefix('NBA-'))
        # This reports game status separately from the official prop grade.
        game_final = not row.get('result') and final and matched_final_scores(
            {**game, 'kickoff': row.get('kickoff')}, final, now)
        sources = [source.get('url') for source in review.get('sources') or []
                   if isinstance(source, dict) and str(source.get('url') or '').startswith('https://')]
        if str(row.get('source') or '').startswith('https://'):
            sources.insert(0, row['source'])
        rows.append(betslips.decorate({
            'id': row['id'], 'league': 'NBA', 'kind': 'props', 'lane': 'best_bet',
            'title': title, 'displayTitle': title, 'matchup': matchup_label(game), 'player': row.get('player'),
            'athleteId': row.get('athleteId'), 'market': row.get('stat'), 'marketType': 'prop',
            'direction': row.get('direction'), 'line': row.get('line'), 'odds': row.get('odds'),
            'book': row.get('book'), 'displayBook': row.get('book'), 'riskUnits': row.get('riskUnits'),
            'kickoff': row.get('kickoff'), 'publishedAt': row.get('publishedAt'),
            'quotedAt': row.get('retrievedAt'), 'settledAt': row.get('settledAt'),
            'result': row.get('result'), 'actual': row.get('actual'), 'resultDetail': result_detail,
            'settlementReason': row.get('settlementReason'),
            **({'gameFinal': True} if game_final else {}), 'season': row.get('season'),
            'seasonType': row.get('seasonType'), 'gameId': row.get('eventId') or game.get('id'),
            'gameIds': [row.get('eventId') or game.get('id')], 'posted': True,
            'status': 'settled' if row.get('result') else 'active', 'modelLean': False,
            'selectionPolicy': row.get('selectionMethod'), 'reason': review.get('why') or (row.get('reasons') or [None])[0],
            'why': play_case.after(review.get('why'), row), 'risk': review.get('countercase'), **reviewed_case(row),
            'sources': list(dict.fromkeys(sources)),
            'sourceFacts': pick_source_facts(review, nba_reviewed_props.source),
            'delivery': {'discordAt': stamp(discord_at) if discord_at else None,
                         'xAt': stamp(x_at) if x_at else None,
                         'originalX': original_x_post(attempts, now),
                         'restoredAt': None, 'cancelled': False, 'failed': False},
            'card': None,
        }, now=now))
    # Whether the market moved toward each started play before tip (market_move): derived from stored quotes, so
    # the record audit recomputes the same rows exactly.
    quotes = nba_quote_index({str(row.get('gameId') or '').removeprefix('NBA-') for row in rows}, root)
    for row in rows:
        if move := market_move(row, quotes, now):
            row['marketMove'] = move
    return sorted(rows, key=lambda row: (str(row.get('kickoff') or ''), row['id']))


def public_sentences(*values, limit=4):
    """Small structured display lists from already-published prose; never generates a new claim."""
    out = []
    for value in values:
        if isinstance(value, list):
            pieces = value
        else:
            pieces = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“])|[\r\n]+', str(value or ''))
        for piece in pieces:
            text = re.sub(r'^\s*[-•]\s*', '', str(piece)).strip()
            if text and text not in out:
                out.append(text)
            if len(out) >= limit:
                return out
    return out


def reader_words(value):
    """Display-only cleanup of old record prose; never rewrite a saved publication or its math."""
    if isinstance(value, str):
        text = re.sub(r' at \d{1,2}:\d{2} [AP]M ET(?=[:.;, ]|$)', '', value)
        text = re.sub(r'\b(?:Closed to new entries|New entries paused)\b', 'Off the card', text, flags=re.I)
        text = re.sub(r'\bLadder step\b', '80/20 Climb step', text, flags=re.I)
        return re.sub(r'\.{2,}', '.', text)
    if isinstance(value, list):
        return [reader_words(item) for item in value]
    if isinstance(value, dict):
        return {key: reader_words(item) for key, item in value.items()}
    return value


def reader_grade(grade):
    if not isinstance(grade, dict):
        return grade
    return {key: value for key, value in grade.items()
            if key not in ('raw', 'rawTier', 'model', 'performanceNeed', 'snapshotAt')}


def reader_line(row, book_reviews=False):
    """Keep the public comparison and availability, without raw model inputs."""
    line = {key: value for key, value in row.items() if key != 'marketWindow'}
    if isinstance(line.get('grade'), dict):
        line['grade'] = reader_grade(line['grade'])
    if not book_reviews and 'books' in line:
        line['books'] = [{k: v for k, v in quote.items() if k != 'reviewGrade'} for quote in line['books']]
    return line


def pick_market_type(pick, recent):
    current = pick.get('marketType') or recent.get('marketType')
    if current:
        return current
    if pick.get('athleteId'):
        return 'prop'
    text = f"{pick.get('market') or ''} {pick.get('title') or ''}".lower()
    direction = str(first_of(pick, recent, 'direction') or '').lower()
    if 'team total' in text:
        return 'teamTotal'
    if 'total' in text or direction in ('over', 'under'):
        return 'total'
    if 'spread' in text or re.search(r'\b[+-]\d', text):
        return 'spread'
    if 'moneyline' in text or ' winner' in text:
        return 'moneyline'
    return None


def board_picks(first, latest, by_id, identities, now=None):
    """The board's pick rows (first publication plus latest settlement), newest first.

    A pick is a favorite if it was one when first published; a later report cannot promote or demote it.
    """
    import featured as featured_store
    import fun_ticket_review
    import pick_card
    now=now or datetime.now(timezone.utc)
    try:
        reasons = json.loads((ROOT / 'data' / 'x-reasons.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        reasons = {}
    named = {entry.get('id') for entry in featured_store.load().values() if isinstance(entry, dict)}   # Picks of the Day
    try:                                  # the plays whose post went out on X: the Pick of the Day record counts those
        import receipts
        post_log = json.loads((ROOT / 'data' / 'x-posted.json').read_text(encoding='utf-8'))
        went_out = receipts.served(post_log)
        attempts = defaultdict(list)
        for entry in post_log.get('posts', []):
            if entry.get('id'):
                attempts[entry['id']].append(entry)
        deliveries = {key: dict(public_delivery(entries[-1]), originalX=original_x_post(entries, now))
                      for key, entries in attempts.items()}
    except (OSError, ValueError):
        went_out = set()
        deliveries = {}
    rows = []
    for key, pick in first.items():
        recent = latest.get(key, {})
        game_ids = pick.get('gameIds') or ([pick.get('gameId')] if pick.get('gameId') else [])
        games = [by_id[game_id] for game_id in game_ids if game_id in by_id]
        game = games[0] if games else {}

        def common(field):
            values = {item.get(field) for item in games if item.get(field) is not None}
            return values.pop() if len(values) == 1 else pick.get(field)

        season = common('season')
        if season is None:
            match = re.match(r'^(?:NFL|CFB)-(20\d{2})(?:-|$)', str(key))
            season = int(match.group(1)) if match else None
        delivery = deliveries.get(key)
        restored = bool(delivery and delivery.get('restoredAt') and not recent.get('result'))
        entry_note = None if restored else recent.get('entryNote') or pick.get('entryNote')
        if entry_note:
            entry_note = re.sub(r' at \d{1,2}:\d{2} [AP]M ET', '', str(entry_note))
            entry_note = entry_note.replace('Closed to new entries', 'Off the card').replace('New entries paused', 'Off the card')
            entry_note = re.sub(r'\.{2,}', '.', entry_note)
        status = 'active' if restored else recent.get('status') or pick.get('status')
        reasoning = pick.get('reasoning') if isinstance(pick.get('reasoning'), dict) else {}
        probability = public_probability(pick) or {}
        published_at = instant(pick.get('publishedAt'))
        quoted_at = instant(pick.get('quotedAt'))
        chance = probability.get('chance') if isinstance(probability, dict) else None
        calibrated = probability.get('calibrated') is not False if isinstance(probability, dict) else False
        rows.append({'id': key, 'league': pick.get('league'), 'kind': pick.get('kind'), 'title': pick.get('title'),
                     # The same title and one-line reason the play's X post carries, so the site reads like the post.
                     'displayTitle': pick_card.display_title(pick, game) if game else pick.get('title'),
                     **({'matchup': matchup_label(game)} if game and len(game_ids) == 1 and not pick.get('legs') else {}),
                     'reason': reasons.get(key) if isinstance(reasons, dict) and isinstance(reasons.get(key), str) else None,
                     # A Pick of the Day pulled before its post went out never wears the star.
                     'featured': key in named and (key in went_out or not (recent.get('entryNote') or pick.get('entryNote'))),
                     'posted': key in went_out,
                     'delivery': delivery,
                     'market': pick.get('market') or recent.get('market') or (pricing.market_of(pick) if pick.get('athleteId') else None),
                     'riskUnits': pick.get('riskUnits'), 'modelLean': pick.get('modelLean') is True,
                     'selectionPolicy': pick.get('selectionPolicy'),
                     'lane': pick.get('lane'),
                     'earlyExit': recent.get('earlyExit') is True,
                     'player': pick.get('player'), 'athleteId': pick.get('athleteId'), 'position': pick.get('position'),
                     # The first publication's line and price; a play imported without them takes the ones a later
                     # report filled in (the Week 1 prices, marked assumed), never a change to one that had them.
                     'gameId': game_ids[0] if game_ids else None, 'gameIds': game_ids,
                     'season': season, 'seasonType': common('seasonType'), 'week': common('week'),
                     'line': first_of(pick, recent, 'line'),
                     'direction': first_of(pick, recent, 'direction'), 'book': provider_book(pick.get('book')),
                     'displayBook': display_book(pick.get('book')), 'odds': first_of(pick, recent, 'odds'),
                     'priceAssumed': pick.get('odds') is None and recent.get('priceAssumed') is True,
                     'priceNote': recent.get('priceNote') if pick.get('odds') is None else None,
                     'priceEstimated': pick.get('priceEstimated') is True,
                     'probabilityAtPublication': probability or None,
                     'chefPriceComparison': (__import__('chef_picks').stored_price_comparison(
                         dict(pick,league=pick.get('league'),season=season,
                              kickoff=(game or {}).get('kickoff') or pick.get('kickoff')),now)
                         if pick.get('lane')=='chef_pick' else None),
                     'chefEvidence': ({key: pick['chefEvidence'].get(key) for key in
                                      ('policy',)}
                                      if isinstance(pick.get('chefEvidence'),dict) else None),
                     'reasoning': {key: reasoning[key] for key in ('context', 'cautions', 'history', 'historyNote')
                                   if key in reasoning} or None,
                     'reasons': public_sentences(reasons.get(key) if isinstance(reasons, dict) else None,
                                                 reasoning.get('context'), pick.get('why'), limit=4),
                     'cautions': public_sentences(reasoning.get('cautions'), pick.get('risk'), limit=4),
                     'fairOddsAtPublication': fair_american(chance) if calibrated else None,
                     'quoteAgeMinutes': (max(0, round((published_at - quoted_at).total_seconds() / 60))
                                         if published_at and quoted_at and quoted_at <= published_at else None),
                     'projection': pick.get('projection'), 'confidence': pick.get('confidence'),
                     'favorite': pick.get('favorite') is True or key in FAVORITES_BEFORE_FLAG,
                     'marketType': pick_market_type(pick, recent), 'parlayType': pick.get('parlayType'),
                     **({'parlayStyle': pick['parlayStyle']}
                        if pick.get('parlayStyle') in ('daily-double', 'double-dip', 'first-quarter') else {}),
                     'ladder': pick.get('ladder'),                         # a ladder rung's run, step and dollars (scripts/ladder.py)
                     'cutoff': pick.get('cutoff'), **cutoff_fields(pick, current_straight=bool(
                         now >= pricing.STRAIGHT_PRICE_MARGIN_FROM and pick.get('lane') in ('best_bet', 'chef_pick')
                         and pick.get('selectionPolicy') and not recent.get('result') and instant(game.get('kickoff'))
                         and now < instant(game['kickoff']))), 'why': play_case.after(pick.get('why'), pick),
                     **reviewed_case(pick),
                     'risk': pick.get('risk'), 'edge': pick.get('edge'), 'quotedAt': pick.get('quotedAt'),
                     'whatChanged': __import__('scratch_watch').updates().get(key) or pick.get('whatChanged'),
                     'expiresAt': pick.get('expiresAt'), 'publishedAt': pick.get('publishedAt'),
                     'historicalImport': pick.get('historicalImport'), 'sources': pick.get('sources') or [],
                     'legs': (fun_ticket_review.public_legs(pick)
                              if pick.get('selectionMethod') == fun_ticket_review.METHOD and pick.get('legs')
                              else [leg if not isinstance(leg, dict) else
                                    {k: v for k, v in leg.items() if k not in ('rawChance', 'calibration', 'calibrationN')}
                                    for leg in pick.get('legs') or []]) or None,
                     'correlation': pick.get('correlation'), 'entryNote': entry_note,
                     'status': status,
                     'result': recent.get('result'), 'actual': recent.get('actual'),
                     'actualValue': recent.get('actualValue'), 'settledAt': recent.get('settledAt'),
                     'settlementStats': recent.get('settlementStats'),
                     'correctionOf': recent.get('correctionOf'), 'correctedAt': recent.get('correctedAt'),
                     'units': recent.get('units'),                         # saved when the play was graded
                     'settlementReason': recent.get('settlementReason'),
                     'settlementReviewSources': recent.get('settlementReviewSources'),
                     'injuryPlayers': recent.get('injuryPlayers'), 'resultSource': recent.get('resultSource'),
                     'kickoff': game.get('kickoff'),
                     'color': color(pick.get('league'), (game.get('home') or {}).get('abbreviation'), identities)})
    rows.sort(key=lambda p: p.get('publishedAt') or '', reverse=True)
    for row in rows:
        row['recordAsOfPublication'] = record_scope.summary(rows, row.get('publishedAt'))
    return [reader_words(row) for row in rows]


def grade_line(line, snapshot, thin, calibration=None):
    """v2's read on one open, priced line: its chance at the line, what the price needs, and a tier.

    The same arithmetic as the research desk (scripts/pricing.py). thin: the game or the player has
    too little this season for v2 to read as strong. None when v2 has no number for the line.
    """
    odds = line.get('odds')
    if line.get('state') != 'open' or not snapshot or not isinstance(odds, (int, float)) or abs(odds) < 100 \
            or not isinstance(line.get('line'), (int, float)):
        return None
    if line.get('gameMarket'):
        # A spread row is the home side unless it names the away side; its line is that side's own number.
        market, side, athlete = (('spread', line.get('side') or 'home', None) if line['market'] == 'point spread'
                                 else ('moneyline', line.get('side'), None) if line['market'] == 'moneyline'
                                 else ('total', line.get('direction'), None))
    else:
        market, side, athlete = pricing.market_of(line), str(line.get('direction') or '').lower(), line.get('athleteId')
        if not market or side not in ('over', 'under') or not athlete:
            return None
    try:
        p = pricing.price(snapshot, market, side, float(line['line']), int(odds), athlete)
        p = pricing.calibrated_game(p, (calibration or {}).get(f"{snapshot.get('league') or str(snapshot.get('gameId', '')).split('-')[0]}/{market}"))
    except ValueError:  # no projection for this player or market
        return None
    # Keep one-sided feed prices visible as comparisons, never as qualifying
    # research when selection would refuse the missing exact opposing quote.
    paired = True
    if line.get('gameMarket') and 'oppositeOdds' in line:
        other = line['oppositeOdds']
        paired = (isinstance(other, (int, float)) and not isinstance(other, bool)
                  and math.isfinite(other) and 100 <= abs(other) < 1000
                  and .99 <= pricing.break_even(odds)+pricing.break_even(other) <= 1.15)
    chance_display = p['chance'] if p['calibrated'] and paired and not thin and not line.get('limited') else None
    return {'chance': p['chance'], 'raw': p['rawChance'], 'calibrated': p['calibrated'], 'push': p['push'],
            'needs': p['breakEven'], 'edge': p['edgePoints'],
            'projection': p['projection'], 'thin': thin, 'tier': pricing.tier(p['edgePoints'], thin) if paired else 'pass',
            'pricePaired': paired,
            'model': p['model'], 'snapshotAt': p['snapshotAt'], 'fairOdds': fair_american(p['chance']) if p['calibrated'] else None,
            'ev': p['evPerUnit'], 'chanceDisplay': chance_display,
            'range80': p.get('range80')}


def review_book_quotes(row, snapshot, game_calibration, prop_calibration, capture=None):
    """Grade captured DK/FD quotes at their own threshold and price for the review board."""
    primary = row['grade']
    for quote in row['books']:
        book = provider_book(quote['book'])
        if book not in ('DraftKings', 'FanDuel') or book == provider_book(row['book']):
            continue
        odds, line = quote['odds'], quote['line']
        if not snapshot or type(odds) is not int or not 100 <= abs(odds) < 1000:
            continue
        if row.get('gameMarket'):
            candidate = dict(row, odds=odds, line=line, oppositeOdds=quote.get('oppositeOdds'))
            grade = grade_line(candidate, snapshot, primary.get('thin'), game_calibration)
        else:
            grade = None
            stat, direction = row.get('stat'), row.get('direction')
            if role_sanity.quote_issue(price_quotes(capture, stat, row.get('player'), line),
                                       quote['book'], line, direction, odds):
                continue
            try:
                priced = pricing.price(snapshot, stat, direction, line, odds, row['athleteId'])
            except ValueError:
                continue
            k, minimum = prop_calibration.get(row['league'], (None, 0.0))
            priced = pricing.calibrated_prop(priced, {'k': k})
            if role_sanity.price_suspect(odds, priced['chance'] if k is not None else None):
                continue
            edge = priced['edgePoints']
            liked = (k is not None and priced['rawChance'] >= .6 and edge > 0 and edge >= minimum
                     and not primary.get('thin') and not primary.get('limited'))
            grade = {key: primary[key] for key in ('thin', 'limited', 'unproven') if key in primary}
            grade.update(edge=edge, calibrated=k is not None, projection=priced['projection'],
                         view='lean' if liked else 'pass')
        if grade:
            if primary.get('performanceCaution') and grade['edge'] < primary['performanceNeed']:
                grade.update(tier='pass', view='pass')
            quote['reviewGrade'] = {key: grade[key] for key in
                ('edge', 'projection', 'calibrated', 'tier', 'view', 'pricePaired', 'thin', 'limited', 'unproven')
                if key in grade}


def guard_player_lines(lines, games, forecasts, league_data, now, logger=print, prop_prices=None):
    """Withhold misleading player grades without changing forecasts or history."""
    qb_changes = {}
    for row in lines:
        athlete = str(row.get('athleteId') or '')
        if not athlete:
            continue
        game = games.get(row.get('gameId')) or {}
        snapshots = pregame(forecasts.get(row.get('gameId'), []), game.get('kickoff')) if game else []
        snapshot = snapshots[-1] if snapshots else None
        side, forecast = pricing.player_line(snapshot, athlete) if snapshot else (None, None)
        team = (game.get(side) or {}).get('id') if side else None
        league = game.get('league')
        market = row.get('stat') or pricing.market_of(row)
        all_logs = (league_data.get(league) or {}).get('player_logs', {})
        logs = all_logs.get(athlete, [])
        caution = role_sanity.assess(forecast, logs, team, market, game.get('season'))
        qb_key = (row.get('gameId'), side)
        if qb_key not in qb_changes:
            players = (((snapshot or {}).get('players') or {}).get(side) or {}).get('players') or []
            qb_changes[qb_key] = role_sanity.quarterback_change(players, all_logs, team, game.get('season'), league, game.get('kickoff'))
        qb_caution = qb_changes[qb_key] if forecast and role_sanity.affected_by_qb_change(athlete, forecast.get('pos'), market, qb_changes[qb_key]) else None
        grade = row.get('grade') or {}
        chance = grade.get('chance') if grade.get('calibrated') else None
        bad_price = role_sanity.price_suspect(row.get('odds'), chance)
        quote_problem = None
        if row.get('state') == 'open' and prop_prices is not None:
            quotes = price_quotes(prop_prices.get(row.get('gameId')), market, row.get('player'), row.get('line'))
            quote_problem = role_sanity.quote_issue(quotes, row.get('book'), row.get('line'),
                                                    row.get('direction'), row.get('odds'))
        if caution or qb_caution:
            row['roleSuspect'] = True
            row['grade'] = None
            row['gradeNote'] = 'Projection under review'
            # Which hold, and for a workload hold the real recent full-game volumes (never the held projection).
            row['roleHold'] = 'workload' if caution else 'qb'
            if caution:
                row['recentFull'] = caution['recentFull']
                row['recentVolume'] = caution['volume']
            reason = (f"{caution['projected']:g} {caution['volume']} vs "
                      f"{caution['recentFullAverage']:g} last-three full-game average") if caution else qb_caution['reason']
            logger(f"role-sanity: {row.get('id') or row.get('title')}: {reason}")
        if bad_price or quote_problem:
            row['priceSuspect'] = True
            row['grade'] = None
            row['gradeNote'] = 'Price check failed' if not (caution or qb_caution) else 'Projection and price under review'
            logger(f"price-sanity: {row.get('id') or row.get('title')}: "
                   f"{quote_problem or str(row.get('odds')) + ' outside main-line check'}")


def sheet_values(lines, now=None):
    """game -> best priced side for its spread and total, using the already graded Board rows.

    The line, price and named book stay together. A projection gap alone never becomes a value marker.
    """
    out = defaultdict(dict)
    for row in lines:
        grade = row.get('grade') or {}
        if not row.get('gameMarket') or row.get('state') != 'open' or not grade \
                or not isinstance(row.get('odds'), (int, float)):
            continue
        seen = instant(row.get('observedAt'))
        if now is not None and (seen is None or now - seen > ODDS_FRESH):
            continue
        market = ('spread' if row.get('market') == 'point spread' else
                  'total' if row.get('market') == 'total points' else None)
        side = row.get('side') if market == 'spread' else row.get('direction') if market == 'total' else None
        if not market or side not in ('home', 'away', 'over', 'under'):
            continue
        value = {'side': side, 'line': row.get('line'), 'odds': int(row['odds']), 'book': row.get('book'),
                 'observedAt': row.get('observedAt'),
                 **{k: grade.get(k) for k in ('chance', 'needs', 'edge', 'tier', 'performanceCaution',
                                               'performanceNeed', 'thin')}}
        old = out[row['gameId']].get(market)
        score = value.get('edge') if isinstance(value.get('edge'), (int, float)) else -999
        old_score = old.get('edge') if old and isinstance(old.get('edge'), (int, float)) else -999
        if old is None or score > old_score:
            out[row['gameId']][market] = value
    return dict(out)


def person(name):
    """A player's name, flattened enough to match one book feed against another."""
    text = re.sub(r"[^a-z ]", ' ', str(name or '').lower())
    words = [w for w in text.split() if w not in ('jr', 'sr', 'ii', 'iii', 'iv', 'v')]
    return ' '.join(words)


def prop_pair(row, capture):
    """Both sides' prices at the row's own book and exact line, from the stored capture, or None.

    The public board shows the market's fair (no-vig) chance from this pair, so a one-sided quote never
    pretends to be one: a missing, mismatched or implausible side leaves the pair out."""
    if not row.get('athleteId') or not capture or not isinstance(row.get('line'), (int, float)):
        return None
    book = provider_book(row.get('book'))
    for name, line, over, under in price_quotes(capture, row.get('stat'), row.get('player'), row['line']):
        if provider_book(name) == book and line == row['line'] and all(
                type(odds) is int and 100 <= abs(odds) < 1000 for odds in (over, under)):
            return {'over': over, 'under': under}
    return None


def book_pairs(row, capture):
    """DraftKings and FanDuel's two-sided quotes for one player prop: each book's own line (the same number when its
    ladder has it), over and under. Feeds the Best price board; a book missing either side is left out."""
    if not row.get('athleteId') or not capture or not isinstance(row.get('line'), (int, float)):
        return []
    out = []
    for name, line, over, under in price_quotes(capture, row.get('stat'), row.get('player'), row['line']):
        book = provider_book(name)
        if book in ('DraftKings', 'FanDuel') and isinstance(line, (int, float)) and all(
                type(odds) is int and 100 <= abs(odds) < 1000 for odds in (over, under)):
            out.append({'book': book, 'line': line, 'over': over, 'under': under})
    return sorted(out, key=lambda q: q['book'])


def price_quotes(record, market, name, anchor=None):
    """Every book's quote for one player's market: [(book, line, over, under)].

    ESPN's feed carries the book's main number, so when a book's ladder holds that same
    number it is the rung we price, whatever the odds feed flagged as its main line. One
    feed said a quarterback's main completions line was 34.5 with 19.5 as the alternate.
    """
    if not record:
        return []
    want = person(name)
    out = []
    for book, entry in (record.get('books') or {}).items():
        players = (entry.get('markets') or {}).get(market) or {}
        match = next((q for who, q in players.items() if person(who) == want), None)
        if not match or not isinstance(match.get('line'), (int, float)):
            continue
        if anchor is not None and match['line'] != anchor:
            rung = next((a for a in match.get('alternates') or [] if a.get('line') == anchor), None)
            if rung:
                match = rung
        over, under = match.get('over'), match.get('under')
        if any(role_sanity.price_suspect(odds, None) for odds in (over, under)
               if isinstance(odds, (int, float))):
            continue
        if isinstance(over, (int, float)) and isinstance(under, (int, float)) \
                and not .99 <= pricing.break_even(over) + pricing.break_even(under) <= 1.15:
            continue
        out.append((book, match['line'], match.get('over'), match.get('under')))
    return out


ESTABLISHED_GAMES = 8


def settled_role(athlete, team, appearances, established):
    """Three games this season, or the same job for the same team last season."""
    return appearances[str(athlete)] >= 3 or (str(athlete), str(team)) in (established or set())


def learned_pauses():
    """Legacy `paused` policy flags now mean performance caution and a higher admission threshold."""
    try:
        import learning
        return {segment for segment, entry in (learning.load_policy().get('segments') or {}).items()
                if isinstance(entry, dict) and entry.get('paused')}
    except Exception:
        return set()


def learned_prop_calibration():
    """What the learning loop shipped for each league's player chances (data/learning/policy.json):
    {league: (k, minimum calibrated edge in points)}. The board then shows the chance the desk acts on."""
    try:
        import learning
        policy = learning.load_policy()
    except Exception:                      # no policy yet: the board reads raw, as it always did
        return {}
    need = float(((policy.get('knobs') or {}).get('prop.minCalibratedEdge') or {}).get('value') or 0.0)
    return {key.split('/')[0]: (float(entry['k']), need) for key, entry in (policy.get('calibration') or {}).items()
            if key.endswith('/prop') and isinstance(entry, dict) and entry.get('k') is not None}


PROP_OWN_CALIBRATION = {'CFB'}   # leagues whose player chances wait for their own calibration (gates.OWN_CALIBRATION)
FEED_SOURCE = 'https://sharpapi.io/'


def feed_captures(prop_store, by_id, forecasts, names, leagues=('CFB',)):
    """gameId -> captures in the shape of ESPN's (retrievedAt, source, provider, lines) for games ESPN's feed does not
    carry: one per prop-odds record, each player's main number (sharp_odds.main_lines), matched to the forecast's
    players by name."""
    out = {}
    for gid, rows in prop_store.items():
        game = by_id.get(gid)
        if not game or game.get('league') not in leagues:
            continue
        snapshot = (pregame(forecasts.get(gid, []), game['kickoff']) or [None])[-1]
        if not snapshot:
            continue
        ids = {person(names.get(p['id'])): p['id'] for side in ('home', 'away')
               for p in ((snapshot.get('players') or {}).get(side) or {}).get('players', []) if names.get(p['id'])}
        caps = []
        for record in rows:
            lines = sharp_odds.main_lines(record, lambda name: ids.get(person(name)))
            if lines:
                caps.append({'retrievedAt': record['retrievedAt'], 'source': FEED_SOURCE, 'lines': lines,
                             'provider': 'DraftKings' if 'draftkings' in (record.get('books') or {}) else 'FanDuel'})
        if caps:
            out[gid] = caps
    return out


def prop_rows(captures, by_id, forecasts, names, appearances, identities, now, prices=None, established=None, calibration=None):
    """DraftKings' main player lines for upcoming NFL games as board rows, with v2's lean at each.

    ESPN relays the lines without prices, so the rows carry no odds and cannot join a ticket. They
    are graded on v2's raw chance alone: 60% or better on the lean side reads as a slight lean and
    never stronger, because player projections have no graded history against a line yet. A player
    with under three games this season stays grey: a role set by one or two games is the model's
    most common error, and the biggest early-season gaps are those.

    calibration ({league: (k, minimum edge)}, from learned_prop_calibration) shrinks each raw chance the way the
    graded record says it should (50% + k * (raw - 50%)); the site then shows a priced prop as a lean (grade
    'view') only when that calibrated chance also clears its price, the rule the desk's gates apply before
    publishing. grade 'tier' stays the written raw rule: it chooses what the gates judge, and the refusals it
    produces are the evidence learning uses to ease or tighten.
    """
    calibration = calibration or {}
    rows = []
    for gid, caps in captures.items():
        game = by_id.get(gid)
        if not game or game.get('state') != 'pre' or features.when(game['kickoff']) <= now:
            continue
        capture = caps[-1]
        priced = (prices or {}).get(gid)
        snapshot = (pregame(forecasts.get(gid, []), game['kickoff']) or [None])[-1]
        for athlete, markets in capture['lines'].items():
            side, player = pricing.player_line(snapshot, athlete) if snapshot else (None, None)
            for key, (main, opening) in markets.items():
                if key not in pricing.PROJECTED:
                    continue
                grade, lean = None, 'over'
                if player and pricing.PROJECTED[key] in player:
                    mean, low, high = player[pricing.PROJECTED[key]]
                    sd = (high - mean) / pricing.Z80
                    if sd > 0:
                        over, push, under = pricing.chances(mean, sd, main)
                        lean = 'over' if over >= under else 'under'
                        chance = max(over, under)
                        thin = not settled_role(athlete, game[side]['id'] if side else None, appearances, established)
                        limited = bool(player.get('limited'))
                        k = (calibration.get(game['league']) or (None, 0.0))[0]
                        shown = 0.5 + k * (chance - 0.5) if k is not None else chance
                        grade = {'chance': round(shown, 3), 'raw': round(chance, 3), 'calibrated': k is not None,
                                 'push': round(push, 3), 'needs': None, 'edge': round(100 * (shown - 0.5), 1),
                                 'projection': round(mean, 1), 'thin': thin, 'games': appearances[str(athlete)],
                                 'limited': limited,
                                 # A questionable player is a coin flip on snaps before it is a read on volume.
                                 'tier': 'lean' if chance >= 0.6 and not thin and not limited else 'pass',
                                 'model': snapshot['model'], 'snapshotAt': snapshot['publishedAt']}
                        if k is None and game['league'] in PROP_OWN_CALIBRATION:
                            grade['unproven'] = True        # graded against the line before it is played
                name = names.get(athlete, f'Athlete {athlete}')
                team = game[side]['abbreviation'] if side else None
                # A price turns a read into a line that can be graded against what it needs.
                quotes = price_quotes(priced, key, name, main)
                row = {'id': f'prop-{gid}-{athlete}-{key}', 'league': game['league'], 'gameId': gid,
                       'player': name, 'athleteId': str(athlete), 'position': player['pos'] if player else None,
                       'market': pricing.WORDS[key], 'direction': lean, 'line': main, 'odds': None,
                       'book': 'DraftKings', 'state': 'unpriced', 'kickoff': game['kickoff'],
                       'observedAt': capture['retrievedAt'], 'source': capture['source'],
                       'title': f'{name} {lean} {main:g} {pricing.WORDS[key]}', 'gameMarket': False,
                       'color': color(game['league'], team, identities), 'grade': grade,
                       'gradeNote': None if grade else 'no v2 projection for this player',
                       'opened': opening, 'stat': key}
                side_quotes = [(book, line, over if lean == 'over' else under)
                               for book, line, over, under in quotes if (over if lean == 'over' else under) is not None]
                # A price at a different book may carry a different main number. Never keep shopping the
                # original direction after that number crosses our projection: "over 4.5" cannot be the
                # public Kook'n lean when our own middle is 3.9, however tempting its plus-money price looks.
                if player and pricing.PROJECTED[key] in player:
                    middle = player[pricing.PROJECTED[key]][0]
                    side_quotes = [quote for quote in side_quotes
                                   if (lean == 'over' and quote[1] < middle)
                                   or (lean == 'under' and quote[1] > middle)]
                if side_quotes:
                    # Shop the adjusted expected return, as the desk does. Without a projection we can only
                    # order the reference quotes by line and price; they cannot become an official lean.
                    book, line, odds = sorted(side_quotes, key=lambda q: (q[1] if lean == 'over' else -q[1],
                                                                          -pricing.cents(q[2])))[0]
                    if snapshot and player and pricing.PROJECTED[key] in player:
                        def quote_value(q):
                            try:
                                value = pricing.price(snapshot, key, lean, float(q[1]), int(q[2]), athlete)
                                k = (calibration.get(game['league']) or (None, 0.0))[0]
                                return pricing.calibrated_prop(value, {'k': k})['evPerUnit'], q[0]
                            except (ValueError, KeyError):
                                return float('-inf'), q[0]
                        book, line, odds = max(side_quotes, key=quote_value)
                    row.update({'line': line, 'odds': odds, 'book': BOOK_NAMES.get(book, book), 'state': 'open',
                                'observedAt': priced['retrievedAt'], 'source': priced['source'],
                                'title': f'{name} {lean} {line:g} {pricing.WORDS[key]}',
                                'books': [{'book': BOOK_NAMES.get(b, b), 'line': l, 'odds': o}
                                          for b, l, o in sorted(side_quotes)]})
                    if snapshot and player and pricing.PROJECTED[key] in player:
                        try:
                            p = pricing.price(snapshot, key, lean, float(line), int(odds), athlete)
                            settled = settled_role(athlete, game[side]['id'] if side else None, appearances, established)
                            limited = bool(player.get('limited'))
                            k, need = calibration.get(game['league']) or (None, 0.0)
                            p = pricing.calibrated_prop(p, {'k': k})
                            chance, edge = p['chance'], p['edgePoints']
                            calibrated = p['calibrated'] or k is not None
                            qualifies = (p['rawChance'] >= 0.6 and settled and not limited and k is not None
                                         and edge > 0 and edge >= need)
                            row['grade'] = {'chance': chance, 'raw': p['rawChance'], 'calibrated': calibrated,
                                            'push': p['push'], 'needs': p['breakEven'], 'edge': edge,
                                            'projection': p['projection'], 'thin': not settled, 'limited': limited,
                                            'fairOdds': fair_american(chance) if calibrated else None,
                                            'ev': round(chance * (1 + pricing.payout(int(odds))) - 1, 3),
                                            # A failed candidate stays available for grading and learning, but a
                                            # visitor does not see its adjusted chance as a betting recommendation.
                                            'chanceDisplay': chance if calibrated and qualifies else None,
                                            'range80': p.get('range80'),
                                            'games': appearances[str(athlete)],
                                            'rawTier': 'lean' if p['rawChance'] >= 0.6 and settled and not limited else 'pass',
                                            # Raw candidates still reach the gates for an auditable refusal.
                                            # Both public labels require positive learned value.
                                            'tier': 'lean' if qualifies else 'pass',
                                            'view': 'lean' if qualifies else 'pass',
                                            'model': p['model'], 'snapshotAt': p['snapshotAt']}
                            if k is None and game['league'] in PROP_OWN_CALIBRATION:
                                row['grade']['unproven'] = True     # the site says it is being graded before it is played
                        except ValueError:
                            pass
                rows.append(row)
    return rows


BOOK_NAMES = {'draftkings': 'DraftKings', 'fanduel': 'FanDuel', 'betmgm': 'BetMGM', 'caesars': 'Caesars',
              'betrivers': 'BetRivers', 'espnbet': 'ESPN BET', 'fanatics': 'Fanatics'}
ODDS_FRESH = timedelta(hours=12)   # an older multi-book capture is history, not a board row
BOARD_QUOTES_FRESH = timedelta(hours=4)  # match the public board's actual quote cutoff

def favorite_hit_rates(game, row, player_logs):
    """Recent and season-to-date results against this exact player line, before this game's kickoff."""
    athlete, stat = str(row.get('athleteId') or ''), row.get('stat')
    if not athlete or stat not in LOG_KEYS or not isinstance(row.get('line'), (int, float)):
        return None
    before = features.when(game['kickoff'])
    played = sorted((r for r in (player_logs or {}).get(athlete, [])
                     if features.when(r['kickoff']) < before and r.get('seasonType') == 2
                     and isinstance((r.get('stats') or {}).get(stat), (int, float))),
                    key=lambda r: features.when(r['kickoff']))
    direction, line = str(row.get('direction') or '').lower(), float(row['line'])

    def block(rows):
        values = [(r.get('stats') or {})[stat] for r in rows]
        hits = sum(value < line if direction == 'under' else value > line for value in values)
        return {'hits': hits, 'games': len(values), 'rate': round(100 * hits / len(values)),
                'values': values} if values else None

    last = block(played[-10:])
    season = block([r for r in played if r.get('season') == game.get('season')])
    return {'last': last, 'season': season} if last or season else None


def alternate_research(game, snapshot, capture, names, player_logs, now, lines=None):
    """Stored full-game book alternates with exact-line history; never creates a pick or a price."""
    observed = instant((capture or {}).get('retrievedAt'))
    if not snapshot or game.get('state') != 'pre' or features.when(game['kickoff']) <= now \
            or observed is None or not timedelta(0) <= now - observed <= timedelta(hours=4):
        return []
    out = []
    for side in ('home', 'away'):
        for player in ((snapshot.get('players') or {}).get(side) or {}).get('players', []):
            if player.get('limited'):
                continue
            athlete = str(player['id'])
            name = names.get(athlete)
            if not name:
                continue
            for stat, field in pricing.PROJECTED.items():
                projection = player.get(field)
                held = any(str(r.get('athleteId')) == athlete and r.get('stat') == stat
                           and (r.get('roleSuspect') or r.get('priceSuspect') or r.get('injuryHold'))
                           for r in lines or [])
                if held or not isinstance(projection, (list, tuple)) or not projection or field in player.get('underReview', []):
                    continue
                for book, entry in (capture.get('books') or {}).items():
                    if book not in ('draftkings', 'fanduel'):
                        continue
                    quote = next((q for who, q in ((entry.get('markets') or {}).get(stat) or {}).items()
                                  if person(who) == person(name)), None)
                    if not quote:
                        continue
                    for rung in sharp_odds.consistent(quote):
                        line = rung['line']
                        # Half-point full-game thresholds have unambiguous over/under grading.
                        if line < 0 or line % 1 != .5:
                            continue
                        direction = 'over' if projection[0] > line else 'under'
                        odds = rung.get(direction)
                        if not isinstance(odds, (int, float)) or abs(odds) < 100:
                            continue
                        row = {'athleteId': athlete, 'stat': stat, 'line': line, 'direction': direction}
                        history = favorite_hit_rates(game, row, player_logs)
                        reasons = [f"I have {name} at {projection[0]:g} {pricing.WORDS[stat]}; this line is {line:g}."]
                        recent = (history or {}).get('last')
                        if recent:
                            reasons.append(f"He finished {'above' if direction == 'over' else 'below'} this exact line in {recent['hits']} of his last {recent['games']} games.")
                        out.append({**row, 'player': name, 'position': player.get('pos'),
                                    'team': str(game[side].get('id') or ''),
                                    'opponent': str(game['away' if side == 'home' else 'home'].get('id') or ''),
                                    'teamAbbr': game[side].get('abbreviation'),
                                    'opponentAbbr': game['away' if side == 'home' else 'home'].get('abbreviation'),
                                    'book': BOOK_NAMES.get(book, book), 'odds': int(odds),
                                    'projection': projection[0], 'history': history, 'reasons': reasons,
                                    'observedAt': capture['retrievedAt'], 'alternate': True,
                                    'title': f"{name} {direction} {line:g} {pricing.WORDS[stat]}"})
    return sorted(out, key=lambda r: (r['player'], r['stat'], r['book'], r['line']))


def player_matchup_context(game, snapshot, row):
    """Team/opponent context for one projected player, using only this game's stored snapshot."""
    athlete = str(row.get('athleteId') or '')
    position = row.get('position')
    for side in ('home', 'away'):
        players = ((((snapshot or {}).get('players') or {}).get(side) or {}).get('players') or [])
        player = next((candidate for candidate in players if str(candidate.get('id')) == athlete), None)
        if not player:
            continue
        other = 'away' if side == 'home' else 'home'
        return {'team': str(game[side].get('id') or ''),
                'teamAbbr': game[side].get('abbreviation'),
                'opponent': str(game[other].get('id') or ''),
                'opponentAbbr': game[other].get('abbreviation'),
                'position': position or player.get('pos')}
    return {'position': position}


def archived_model_reads(game, snapshot, captures, names, now, player_logs=None):
    """Reconstruct comparisons only from pregame captures, never live offers or postgame stats."""
    cutoff = features.when(game['kickoff'])
    eligible = [c for c in captures if instant(c.get('retrievedAt')) and instant(c['retrievedAt']) < cutoff]
    if not snapshot or not eligible or instant(snapshot.get('publishedAt')) is None \
            or instant(snapshot['publishedAt']) >= cutoff:
        return []
    capture = max(eligible, key=lambda c: c['retrievedAt'])
    rows = []
    for athlete, markets in capture.get('lines', {}).items():
        _, player = pricing.player_line(snapshot, athlete)
        if not player or player.get('limited'):
            continue
        for stat, values in markets.items():
            projected = player.get(pricing.PROJECTED.get(stat))
            if not projected or not values or not isinstance(values[0], (int, float)):
                continue
            mean, line = projected[0], values[0]
            direction = 'over' if mean > line else 'under'
            rows.append({'id': f"archive-{athlete}-{stat}", 'gameId': game['id'], 'state': 'unpriced',
                         'athleteId': str(athlete), 'stat': stat, 'market': pricing.WORDS[stat],
                         'line': line, 'direction': direction, 'observedAt': capture['retrievedAt'],
                         'title': f"{names.get(str(athlete), athlete)} {direction} {line:g} {pricing.WORDS[stat]}",
                         'grade': {'projection': mean}})
    return model_reads(game, snapshot, rows, now, player_logs, archived=True)


def model_reads(game, snapshot, lines, now, player_logs=None, archived=False):
    """Descriptive projection-side research, deliberately independent of official/value admission.

    Never turn a performance warning into false confidence or a mean gap into a win probability.
    Keep the exact quote's side, and omit limited roles and unavailable projections.
    """
    if not snapshot or (not archived and (game.get('state') != 'pre' or features.when(game['kickoff']) <= now)):
        return []
    out, seen_keys = [], set()
    for row in lines:
        grade = row.get('grade') or {}
        mean, line = grade.get('projection'), row.get('line')
        if row.get('gameId') != game['id'] or row.get('state') not in ('open', 'unpriced') \
                or grade.get('limited') or not isinstance(mean, (int, float)) \
                or not isinstance(line, (int, float)):
            continue
        spread = row.get('market') == 'point spread'
        if spread:
            projected_line = -mean if row.get('side', 'home') == 'home' else mean
            gap = line - projected_line
            comparison = f"Our spread {projected_line:+g} vs line {line:+g}: {gap:.1f} points toward this side."
        else:
            gap = (mean - line) * (-1 if row.get('direction') == 'under' else 1)
            comparison = f"We project {mean:g} vs {line:g}: {abs(mean - line):.1f} {row.get('market', '')} {'below' if mean < line else 'above'} the line."
        if gap <= 0:
            continue
        key = (row.get('athleteId'), row.get('market'), row.get('side'), row.get('direction'))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        warnings = ['Pregame comparison only—not a live line or a previously posted pick.'] if archived else []
        if grade.get('performanceCaution'):
            warnings.append(f"Performance caution: an official pick needs at least {grade.get('performanceNeed', 5):g} adjusted points above its price.")
        if grade.get('thin'):
            warnings.append('Small sample: the player role or team history is not established.')
        if grade.get('unproven') or not grade.get('calibrated'):
            warnings.append('No validated price advantage yet.')
        if game.get('league') == 'CFB' and spread and gap >= 7:
            warnings.append('Large college disagreement: opponent strength and changing roles add uncertainty.')
        observed = instant(row.get('observedAt'))
        fresh = observed is not None and timedelta(0) <= now - observed <= timedelta(hours=4)
        priced = isinstance(row.get('odds'), (int, float)) and fresh and not archived
        if not fresh:
            warnings.append('Older or unverified line snapshot; check the current line at your book.')
        elif not priced:
            warnings.append('Line captured without a verified price; value cannot be assessed.')
        context = player_matchup_context(game, snapshot, row) if row.get('athleteId') else {}
        out.append({'id': f"read-{row['id']}", 'sourceId': row['id'], 'title': row['title'],
                    'kind': 'game' if row.get('gameMarket') else 'player',
                    'athleteId': row.get('athleteId'), 'market': row.get('market'), 'stat': row.get('stat'),
                    'direction': row.get('direction'), 'position': context.get('position'),
                    'team': context.get('team'), 'teamAbbr': context.get('teamAbbr'),
                    'opponent': context.get('opponent'), 'opponentAbbr': context.get('opponentAbbr'),
                    'line': line, 'projection': mean, 'comparison': comparison,
                    'chance': grade.get('chance') if priced and grade.get('calibrated') else None,
                    'needs': grade.get('needs') if priced else None,
                    'edge': grade.get('edge') if priced and grade.get('calibrated') else None,
                    'clearsPrice': bool(priced and grade.get('calibrated') and not grade.get('thin')
                                        and not grade.get('limited') and not grade.get('unproven')
                                        and (grade.get('view') == 'lean' or grade.get('tier') in ('lean', 'strong'))
                                        and isinstance(grade.get('edge'), (int, float)) and grade['edge'] > 0),
                    'book': row.get('book'), 'odds': row.get('odds') if priced else None,
                    'observedAt': row.get('observedAt'), 'snapshotAt': snapshot['publishedAt'],
                    'warnings': warnings, 'performanceCaution': bool(grade.get('performanceCaution')), 'archived': archived,
                    'history': None if row.get('gameMarket') else favorite_hit_rates(game, row, player_logs)})
    return sorted(out, key=lambda r: (r['performanceCaution'], r['kind'] != 'game', r['market'] or '', r['title']))


def favorite_lines(game, snapshot, lines, now, player_logs=None):
    """Every current main line the calibrated Board actually likes for one game, best price edge first.

    These are not extra published plays. A player line qualifies only when the Board's learned/calibrated view says
    lean; a spread or total uses the same lean/strong tier shown on the Board. Alternates are a reader's optional
    choice and never replace the main line in this list.
    """
    if not snapshot or game.get('state') != 'pre' or features.when(game['kickoff']) <= now:
        return []
    out, fallback = [], []
    for row in lines:
        grade = row.get('grade') or {}
        seen = instant(row.get('observedAt'))
        liked = grade.get('tier') in ('lean', 'strong') if row.get('gameMarket') else grade.get('view') == 'lean'
        if row.get('gameId') != game['id'] or row.get('state') != 'open' \
                or grade.get('limited') or grade.get('thin') or grade.get('unproven') \
                or row.get('roleHold') or row.get('priceHold') or row.get('injuryHold') \
                or not isinstance(row.get('odds'), (int, float)) or seen is None or now - seen > ODDS_FRESH:
            continue
        history = None if row.get('gameMarket') else favorite_hit_rates(game, row, player_logs)
        context = player_matchup_context(game, snapshot, row) if row.get('athleteId') else {}
        item = {'id': f"favorite-{row['id']}", 'sourceId': row['id'], 'kind': 'game' if row.get('gameMarket') else 'player',
                    'title': row['title'], 'player': row.get('player'), 'athleteId': row.get('athleteId'),
                    'position': context.get('position'), 'stat': row.get('stat'),
                    'team': context.get('team'), 'teamAbbr': context.get('teamAbbr'),
                    'opponent': context.get('opponent'), 'opponentAbbr': context.get('opponentAbbr'),
                    'book': row['book'], 'odds': int(row['odds']), 'line': row.get('line'),
                    'market': row.get('market'), 'direction': row.get('direction'), 'side': row.get('side'),
                    'chance': grade.get('chance'), 'needs': grade.get('needs'), 'edge': grade.get('edge'),
                    'calibrated': grade.get('calibrated'),
                    'projection': grade.get('projection'), 'observedAt': row.get('observedAt'),
                    'source': row.get('source'), 'alternate': False, 'history': history,
                    'score': grade.get('edge') if isinstance(grade.get('edge'), (int, float)) else -999.0}
        if liked:
            out.append(item)
        elif isinstance(item.get('chance'), (int, float)) and isinstance(item.get('needs'), (int, float)):
            item['belowBar'] = True
            item['holdReason'] = ('The price needs more wins than my number gives it.' if item['chance'] <= item['needs']
                                  else 'Positive value, but below the official-play bar.')
            fallback.append(item)
    chosen = out or sorted(fallback, key=lambda row: (-row['score'], -float(row.get('chance') or 0), row['title']))[:1]
    return [{k: v for k, v in row.items() if k != 'score'} for row in
            sorted(chosen, key=lambda row: (-row['score'], -float(row.get('chance') or 0), row['title']))]


def book_rows(game, record):
    """Four board rows from a multi-book capture: each side at its best number and price, all books listed."""
    home, away = game['home']['abbreviation'], game['away']['abbreviation']
    rows = []
    for side, kind, name in (('home', 'spread', 'point spread'), ('away', 'spread', 'point spread'),
                             ('over', 'total', 'total points'), ('under', 'total', 'total points')):
        top = odds_api.best(record, side)
        if not top:
            continue
        key, line, price = top
        selected = record['books'][key][kind]
        opposite = selected.get('awayPrice' if side == 'home' else 'homePrice') if kind == 'spread' else selected.get('under' if side == 'over' else 'over')
        quotes = []
        for book, entry in record['books'].items():
            block = entry.get(kind)
            if not block:
                continue
            if kind == 'spread':
                quotes.append({'book': BOOK_NAMES.get(book, book), 'line': block['home'] if side == 'home' else -block['home'],
                               'odds': block['homePrice'] if side == 'home' else block['awayPrice'],
                               'oppositeOdds': block['awayPrice'] if side == 'home' else block['homePrice']})
            else:
                quotes.append({'book': BOOK_NAMES.get(book, book), 'line': block['line'],
                               'odds': block['over'] if side == 'over' else block['under'],
                               'oppositeOdds': block['under'] if side == 'over' else block['over']})
        title = (f"{home if side == 'home' else away} {line:+g}" if kind == 'spread'
                 else f"{away} @ {home} {side} {line:g}")
        rows.append({'id': f"game-{game['id']}-{side}", 'league': game['league'], 'gameId': game['id'],
                     'market': name, 'line': line, 'odds': price if price != -1000 else None,
                     'oppositeOdds': opposite if opposite != -1000 else None,
                     'direction': side if kind == 'total' else None, 'side': side if kind == 'spread' else None,
                     'book': BOOK_NAMES.get(key, key),
                     'books': sorted(quotes, key=lambda q: q['book']), 'state': 'open', 'kickoff': game['kickoff'],
                     'observedAt': record['retrievedAt'], 'title': title, 'gameMarket': True,
                     'marketWindow': 'Full game', 'move': None})
    return rows


def captured_main_spreads(game, record, now):
    """Use verified full-game main spreads already archived with the prop capture."""
    if not record or record.get('gameId') != game['id'] or instant(record.get('kickoff')) != instant(game['kickoff']):
        return []
    books, clocks = {}, {}
    for book, entry in (record.get('books') or {}).items():
        markets = entry.get('gameMarkets') or {}
        spread = markets.get('spread') or {}
        observed = instant(spread.get('observedAt'))
        prices = (spread.get('homePrice'), spread.get('awayPrice'))
        if (book not in odds_api.PICK_BOOKS or markets.get('schemaVersion') != 1 or spread.get('main') is not True
                or not observed or not timedelta(0) <= now - observed <= BOARD_QUOTES_FRESH
                or not game_alternates.number(spread.get('home'))
                or not all(type(price) is int and abs(price) >= 100 for price in prices)
                or not .99 <= sum(pricing.break_even(price) for price in prices) <= 1.15):
            continue
        books[book], clocks[book] = {'spread': spread}, observed
    return book_rows(game, {'books': books, 'retrievedAt': stamp(min(clocks.values()))}) if books else []


def game_market_lines(slate, now, captures=None, prop_captures=None):
    """Current spread and total for each upcoming game, as board rows.

    With a fresh multi-book capture, each side gets its best number and price and the
    book is named. Otherwise ESPN's DraftKings feed prices the home side of the spread
    and both sides of the total, so those are the rows; the away spread has no quoted
    price and is left out.
    """
    out = []
    for game in slate.get('games', []):
        if game.get('state') != 'pre' or features.when(game['kickoff']) <= now:
            continue
        m = market(game)
        record = (captures or {}).get(game['id'])
        captured_at = instant(record.get('retrievedAt')) if record else None
        quoted = book_rows(game, record) if captured_at and timedelta(0) <= now - captured_at <= BOARD_QUOTES_FRESH else []
        quoted_markets = {row['market'] for row in quoted}
        feed_at = instant(game.get('marketRetrievedAt'))
        fresh_feed_spread = (m and m['spread'] is not None and m['spreadOdds'] is not None
                             and feed_at and timedelta(0) <= now - feed_at <= BOARD_QUOTES_FRESH)
        if 'point spread' not in quoted_markets and not fresh_feed_spread:
            quoted.extend(captured_main_spreads(game, (prop_captures or {}).get(game['id']), now))
            quoted_markets = {row['market'] for row in quoted}
        out.extend(quoted)
        if not m:
            continue
        if 'point spread' in quoted_markets:
            m['spread'] = None
        if 'total points' in quoted_markets:
            m['total'] = None
        home, away = game['home']['abbreviation'], game['away']['abbreviation']
        rows = []
        if m['spread'] is not None:
            rows.append(('spread', 'point spread', m['spread'], m['spreadOdds'], f"{home} {m['spread']:+g}", None))
        if m['total'] is not None:
            rows += [('over', 'total points', m['total'], m['overOdds'], f"{away} @ {home} over {m['total']:g}", 'over'),
                     ('under', 'total points', m['total'], m['underOdds'], f"{away} @ {home} under {m['total']:g}",
                      'under')]
        if isinstance(m.get('homeML'), (int, float)) and isinstance(m.get('awayML'), (int, float)):
            rows += [('home-ml', 'moneyline', 0, m['homeML'], f'{home} moneyline', 'home'),
                     ('away-ml', 'moneyline', 0, m['awayML'], f'{away} moneyline', 'away')]
        for kind, name, value, odds, title, direction in rows:
            out.append({'id': f"game-{game['id']}-{kind}", 'league': game['league'], 'gameId': game['id'],
                        'market': name, 'line': value, 'odds': odds,
                        'direction': direction if name != 'moneyline' else None,
                        'side': direction if name == 'moneyline' else None,
                        'oppositeOdds': ((m['awayML'] if direction == 'home' else m['homeML']) if name == 'moneyline'
                                         else (m['underOdds'] if direction == 'over' else m['overOdds']) if name == 'total points' else None),
                        'book': m['book'], 'state': 'open', 'kickoff': game['kickoff'],
                        'observedAt': game.get('marketRetrievedAt'), 'title': title, 'gameMarket': True,
                        'marketWindow': 'Full game', 'move': m['spreadMove'] if kind == 'spread' else None})
    return out


def main():
    count = build()
    size = sum(p.stat().st_size for p in OUT.rglob('*.json'))
    files = sum(1 for _ in OUT.rglob('*.json'))
    print(f'Built {files} page files ({size // 1024} KB) covering {count} games in the window.')


if __name__ == '__main__':
    main()
