#!/usr/bin/env python3
"""Catch lineup news on every coming football game, not only on plays we posted.

Owner, Dec 30: "You need to get on top of your shit for missing this." ESPN reported Kentucky's quarterback out at
7:06 PM the night before a bowl; our 7 AM check said "needs a recheck" and nothing sent anyone back.

scratch_watch.py calls run() on its own two-minute schedule; this reads each team's free ESPN news list at most every
ten minutes for NFL and college games in the next four days. A headline that says someone is out, hurt, leaving,
benched or starting is kept in a private file, and scripts/daily_checklist.py lists it on every desk run until the
game starts or, for a bowl, until a lineup check newer than the story is on file. Quarterback news on a game within
36 hours also goes to the owner's phone, once. Nothing here is public and nothing changes a play or a projection.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

STATE = Path.home() / '.config/keenroudy/lineup-news.json'
FEED = 'https://site.api.espn.com/apis/site/v2/sports/football/{}/news?'
PATHS = {'NFL': 'nfl', 'CFB': 'college-football'}
EVERY, AHEAD, PING = timedelta(minutes=10), timedelta(days=4), timedelta(hours=36)
NEWS = re.compile(r"\b(to miss|misses|miss (?!out)|out (?:for|vs|against|indefinitely|with)|is out|are out|(?<!n't )(?<!not )ruled out|won't play|"
                  r"will not play|won't start|season-ending|surgery|fractured?|torn|tears?|broken|concussion|opts? out|opting out|"
                  r"portal, |enter(?:s|ing)? (?:the )?(?:transfer )?portal|to start|will start|gets? (?:the )?start|starting (?:qb|quarterback)|"
                  r"benched|benches|suspended|doubtful|inactive|sidelined|resting|to rest|sit out|fired|steps down)\b", re.I)
SKIP = re.compile(r"\b(tracking|picks?|bets?|odds|predict\w*|best|history|schedule|early|fantasy|draft|rankings?|landing spots|mock)\b", re.I)
PASSER = re.compile(r'\b(qb1?|quarterbacks?)\b', re.I)


def when(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def coming(games, now):
    return [g for g in games if g.get('league') in PATHS and not g.get('completed') and now < when(g['kickoff']) <= now + AHEAD]


def stories(data, now):
    """(published, headline, about a quarterback) for each recent item whose headline is lineup news.

    Headlines often name him without his position, so the summary line counts too."""
    out = []
    for row in data.get('articles') or []:
        text, at = (row.get('headline') or '').replace('’', "'").strip(), row.get('published')
        if at and text and now - when(at) <= timedelta(days=3) and NEWS.search(text) and not SKIP.search(text):
            out.append((stamp(when(at)), text, bool(PASSER.search(f"{text} {row.get('description') or ''}"))))
    return out


def gather(games, now, fetch, log=print):
    """{headline|game: row} for every coming game, or None when no team could be read."""
    teams = {(g['league'], str(g[side]['id'])) for g in games for side in ('away', 'home')}

    def one(key):
        try:
            return key, stories(json.loads(fetch(FEED.format(PATHS[key[0]]) + urlencode({'team': key[1], 'limit': 15}))), now)
        except Exception as error:
            log(f'lineup watch: {key[0]} team {key[1]} not read ({type(error).__name__})')
            return key, None

    with ThreadPoolExecutor(6) as pool:
        found = dict(pool.map(one, sorted(teams)))
    if teams and all(row is None for row in found.values()):
        return None
    rows = {}
    for game in games:
        for side in ('away', 'home'):
            for at, text, passer in found[(game['league'], str(game[side]['id']))] or []:
                rows[f"{game['id']}|{text}"] = {'gameId': game['id'], 'kickoff': game['kickoff'], 'at': at, 'headline': text, 'qb': passer,
                                                'game': f"{game['away']['abbreviation']} at {game['home']['abbreviation']}"}
    return rows


def run(now, games, state, fetch, send, log=print):
    """The next state. A ping that did not send is tried again on the next pass."""
    if state.get('readAt') and now - when(state['readAt']) < EVERY:
        return state
    games = coming(games, now)
    rows = {key: row for key, row in (state.get('rows') or {}).items() if when(row['kickoff']) > now}
    pinged = {text for row in rows.values() if row.get('pinged') for text in (row['headline'],)}
    fresh = gather(games, now, fetch, log)
    if fresh is None:
        return state      # keep the old read time, so the checklist says when the feed has been dark for an hour
    for key, row in fresh.items():
        row = rows[key] = {**(rows.get(key) or {}), **row}
        if row.get('qb') and when(row['kickoff']) - now <= PING and row['headline'] not in pinged:
            if send(f"QB news: {row['game']}", f"{row['headline']} (ESPN). I'm rechecking the game."):
                row['pinged'] = stamp(now)
                pinged.add(row['headline'])
                log(f"lineup watch: {row['game']}: {row['headline']}")
    return {'readAt': stamp(now), 'rows': rows}


def waiting(state, checks, now):
    """What the desk still has to look at: stories newer than that bowl's lineup check, soonest game first."""
    out = []
    for row in sorted((state.get('rows') or {}).values(), key=lambda row: (row['kickoff'], row['at'])):
        check = (checks or {}).get(row['gameId'])
        if when(row['kickoff']) > now and not (check and when(check['checkedAt']) >= when(row['at'])
                                               and 'recheck' not in check['note'].lower()):
            out.append(row)
    return out


def open_checks(games, checks, now):
    """Bowls inside eight hours whose lineup check is over three hours old, or says it needs another look."""
    out = []
    for game in games:
        check, tip = checks.get(game['id']), when(game['kickoff'])
        if check and now < tip <= now + timedelta(hours=8) and (now - when(check['checkedAt']) > timedelta(hours=3)
                                                                 or 'recheck' in check['note'].lower()):
            out.append(f"{game['away']['abbreviation']} at {game['home']['abbreviation']} ({game['id']}): last checked "
                       f"{check['checkedAt'][11:16]}Z")
    return out


def load(path=STATE):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save(state, path=STATE):
    spare = Path(path).with_suffix('.tmp')
    spare.write_text(json.dumps(state, indent=1), encoding='utf-8')
    spare.replace(path)
