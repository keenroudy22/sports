"""Stored NBA alternate spreads, so a parlay can take "Thunder -5.5" instead of the -12.5 main line.

Owner, Dec 2, about a ticket with a team's main spread: "I feel like thunder alt spread would be better." Football
captures already carry both books' alternate spreads. NBA captures do not, so scripts/nba_alt_shop.py --spreads reads
them for the games a ticket needs: at most four free SharpAPI reads at the capture's pace. Both books, both sides and
every rung come from one observation, under the same two-sided and ladder checks as football (game_alternates.parse).
A ticket is priced only from this store. Never a wager.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boxscores
import game_alternates
import nba_capture
import nba_player_props as props
import sharp_odds

FOLDER = 'alt-spreads'
READS, PAGE = 4, 200
WINDOW = timedelta(days=2)


def key(row):
    return str(row['eventId']), row['book']


def words(name):
    return ' '.join(filter(None, (props.normal(word) for word in str(name or '').split())))


def sides(game, row):
    """Which slate team a row prices. DraftKings writes "OKC Thunder" and FanDuel "Oklahoma City Thunder"."""
    label = f" {words(row.get('selection'))} "
    return [side for side in ('home', 'away') if words(game[side].get('shortName')) and
            f" {words(game[side]['shortName'])} " in label]


def parse(rows, games, now):
    """One row per game and book: the main spread and every rung that sits on its ladder."""
    paired = []
    for row in rows:
        if row.get('league') != 'nba' or any(row.get(k) for k in ('is_stale_pregame_price', 'is_impossible_scoreline')):
            continue
        try:
            found = props.match_games(row, games, now)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if len(found) == 1:
            game = found[0]
            paired.append((dict(id=str(game['providerId']), **game['teams']), row))
    by_id = {str(game['providerId']): game for game in games}
    out = []
    for event, books in game_alternates.parse(paired, now, sides).items():
        for book, offer in books.items():
            out.append({'league': 'NBA', 'season': by_id[event]['season'], 'eventId': event, 'book': props.BOOKS[book],
                        'kickoff': by_id[event]['kickoff'], 'retrievedAt': boxscores.stamp(now), 'kind': 'alternate-spread',
                        'source': 'https://sharpapi.io', 'spread': offer['spread']})
    return sorted(out, key=lambda row: (row['kickoff'], row['eventId'], row['book']))


def read(fetch, secret, ask, sleep, deadline):
    """Up to READS pages for the asked games. A read that stops early drops its last game and book, which may be cut."""
    rows, cursor, requests, finished, error = [], None, 0, False, None
    while ask and requests < READS and time.monotonic() + sharp_odds.GAP < deadline:
        sleep(sharp_odds.GAP)
        requests += 1
        try:
            payload = fetch('/odds', secret, league='nba', market='point_spread', sportsbook=','.join(sorted(props.BOOKS)),
                            is_live='false', event_id=','.join(ask), limit=PAGE, cursor=cursor)
        except (OSError, ValueError, KeyError, TypeError):
            error = 'alternate-feed-unavailable'
            break
        rows.extend(payload.get('data') or [])
        page = payload.get('pagination') or {}
        following = page.get('next_cursor')
        if not page.get('has_more') or not following or following == cursor:
            finished = True
            break
        cursor = following
    if rows and not finished:
        cut = rows[-1].get('event_id'), rows[-1].get('sportsbook')
        rows = [row for row in rows if (row.get('event_id'), row.get('sportsbook')) != cut]
    return rows, requests, error


def shop(events, now=None, root=nba_capture.STORE, fetch=None, sleep=time.sleep, secret=None):
    """Read and store the alternate spreads for named games (ESPN event ids)."""
    now, root = now or datetime.now(timezone.utc), Path(root)
    secret = secret if secret is not None else os.environ.get('SHARP_API') or os.environ.get('SHARP_API_KEY')
    if not secret:
        return {'requests': 0, 'captured': 0, 'reason': 'NBA prop key unavailable'}
    wanted = list(dict.fromkeys(str(event).removeprefix('NBA-') for event in events))
    games = [game for game in json.loads((root / 'slate.json').read_text())['games']
             if game['status'] == 'scheduled' and now < boxscores.instant(game['kickoff']) <= now + WINDOW
             and str(game['providerId']) in wanted]
    try:
        saved = json.loads((root / props.ALT_COVERAGE).read_text())
    except (OSError, ValueError):
        saved = {}
    ids = {event: value.get('sharpEventId') for part in ('events', 'sharpEvents')
           for event, value in (saved.get(part) or {}).items() if isinstance(value, dict)}
    upcoming = {str(game['providerId']) for game in games}
    held = {event: 'not an upcoming NBA game on the stored slate' if event not in upcoming
            else 'no SharpAPI id saved yet; the next capture saves it'
            for event in wanted if event not in upcoming or not ids.get(event)}
    ask = [ids[event] for event in wanted if event not in held]
    fetch = fetch or sharp_odds.fetch
    rows, requests, error = read(fetch, secret, ask, sleep, time.monotonic() + 150)
    stamp = datetime.now(timezone.utc) if fetch is sharp_odds.fetch else now
    found = parse(rows, games, stamp) if rows else []
    captured = nba_capture.append_changed(found, root / FOLDER, key, keep_observations=True, daily=True) if found else 0
    result = {'requests': requests, 'captured': captured, 'held': held, 'retrievedAt': boxscores.stamp(stamp),
              'spreads': {f"{row['eventId']} {row['book']}": listed(row) for row in found},
              'unread': [event for event in wanted if event not in held and event not in {row['eventId'] for row in found}]}
    if error:
        result['error'] = error
    return result


def listed(row):
    """What the desk reads back: every half-point rung a ticket could use, per side."""
    out = {}
    for side in ('home', 'away'):
        out[side] = ', '.join(f'{line:+g} {odds:+d}' for line, odds, _ in rungs(row['spread'], side)
                              if line % 1 == .5 and -600 <= odds <= 150)
    return out


def rungs(spread, side):
    """(line, odds, other side's odds) for one team, main line included, easiest first."""
    other = 'away' if side == 'home' else 'home'
    return sorted(((rung['home'] if side == 'home' else -rung['home'], rung[side + 'Price'], rung[other + 'Price'])
                   for rung in [spread, *(spread.get('alternates') or [])]), reverse=True)


def latest(root=nba_capture.STORE, now=None):
    """{(event, book): (read at, row)} from today's and yesterday's files."""
    now, out = now or datetime.now(timezone.utc), {}
    for day in sorted({(now - timedelta(days=d)).date() for d in range(props.ALT_DAYS)}):
        for path in (Path(root) / FOLDER).glob(f'*-{day.isoformat()}.jsonl'):
            for row in boxscores.read_store(path):
                if row.get('kind') != 'alternate-spread':
                    continue
                prior = out.get(key(row))
                if prior is None or row['retrievedAt'] >= prior[1]['retrievedAt']:
                    out[key(row)] = boxscores.instant(row['retrievedAt']), row
    return out
