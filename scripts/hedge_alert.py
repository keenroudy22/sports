"""Ping the owner's phone when a posted ticket is down to its last leg (owner, Dec 16).

Owner: "if you believe there is a hedge opportunity or possible cashout with plays weve posted to ping me
immediately." The five-minute Discord job calls run(). For every public multi-leg NBA ticket still open
(data/nba-fun/tickets.jsonl: parlays, Daily Doubles, lottos, Climb steps) it reads ESPN's free game summary,
marks each leg won, lost or still open, and when nothing has lost and exactly one leg is still open it sends
one phone alert per ticket: the last leg, where it stands, what $20 returns, and the equal-return hedge math.
Football tickets use the live tracker's own leg states (live_watch.json).

Owner, Dec 16 (Bellarmine blew a 9-point lead on the last leg of Four on the Floor): "Make sure you track those and
ping me." So it also reads the community tickets the owner bets (data/community.json, e.g. Four on the Floor) and a
private file of the owner's own tickets read from their screenshots (~/.config/keenroudy/owner-tickets.json, never
tracked), and on a live last leg it pings twice more at most: LOCK when the leg is covering by a big margin in the
second half (time to cash out most of it), and SLIPPING when it stops covering late (take what the app offers).

It never places, recommends sizing for, or publishes anything; the owner decides. It never reads a sportsbook
(cash-out offers are in the owner's app only), and no price in the alert is invented: the hedge line uses the
example price it names.
"""
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
CONF = Path.home() / '.config' / 'keenroudy'
STATE = CONF / 'hedge-alerts.json'
SUMMARY = 'https://site.api.espn.com/apis/site/v2/sports/{}/summary?event={}'
LEAGUES = {'NBA': 'basketball/nba', 'NFL': 'football/nfl', 'CFB': 'football/college-football',
           'CBB': 'basketball/mens-college-basketball'}
WINDOW = timedelta(hours=8)
EXAMPLE_STAKE = 20
OWNER_TICKETS = CONF / 'owner-tickets.json'
LOCK_MARGIN = 8          # covering by this many in the second half: lock most of it (Bellarmine led by 9, Dec 16)
STATS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'stl': 'steals', 'blk': 'blocks'}


def when(text):
    return datetime.fromisoformat(str(text).replace('Z', '+00:00'))


def decimal(odds):
    odds = float(odds)
    return 1 + (odds / 100 if odds > 0 else 100 / -odds)


def fetch_json(url):
    with urlopen(url, timeout=20) as response:
        return json.loads(response.read().decode('utf-8'))


def open_tickets(rows, now):
    """Published NBA tickets with two or more legs, not yet settled, inside their game window."""
    settled = {r.get('id') for r in rows if r.get('type') == 'settle'}
    out = []
    for row in rows:
        legs = row.get('legs')
        if (row.get('type') != 'publish' or row.get('id') in settled or not isinstance(legs, list) or len(legs) < 2
                or not all(isinstance(leg, dict) for leg in legs)):
            continue                         # older tickets stored legs as text; they cannot be graded live
        try:
            starts = [when(leg['kickoff']) for leg in row['legs'] if leg.get('kickoff')]
            first = when(row['firstKickoff']) if row.get('firstKickoff') else min(starts)
            last = max(starts) if starts else first
        except (KeyError, ValueError, TypeError):
            continue
        # From just before the first game until well after the LAST game starts (Codex review, Dec 16).
        if first - timedelta(minutes=10) <= now <= max(first, last) + WINDOW:
            out.append(row)
    return out


def game_state(summary):
    """Scores by ESPN team id, player stat lines by athlete id, and the game status."""
    competition = next(iter((summary.get('header') or {}).get('competitions') or []), {})
    kind = ((competition.get('status') or {}).get('type') or {})
    teams = {}
    for side in competition.get('competitors') or []:
        try:
            score = int(side.get('score'))
        except (TypeError, ValueError):
            score = None
        team = side.get('team') or {}
        names = {str(team.get(k) or '').lower() for k in ('location', 'displayName', 'shortDisplayName',
                                                         'abbreviation', 'name', 'nickname')} - {''}
        teams[str(team.get('id'))] = {'score': score, 'home': side.get('homeAway') == 'home', 'names': names}
    players = {}
    for team in (summary.get('boxscore') or {}).get('players') or []:
        for block in team.get('statistics') or []:
            keys = block.get('keys') or []
            for athlete in block.get('athletes') or []:
                line = dict(zip(keys, athlete.get('stats') or []))
                players[str((athlete.get('athlete') or {}).get('id'))] = line
    status = competition.get('status') or {}
    return {'teams': teams, 'players': players, 'state': kind.get('state'), 'period': status.get('period') or 0,
            'clock': str(status.get('displayClock') or ''),
            'completed': bool(kind.get('completed')), 'status': kind.get('shortDetail') or kind.get('detail') or ''}


def team_key(leg, game):
    """The ESPN team id a team leg backs: its stored id, else the name before the line in its title
    ("Bellarmine +2.5 at Southern Indiana")."""
    if leg.get('team') and str(leg['team']) in game['teams']:
        return str(leg['team'])
    name = re.split(r'\s[+-]?\d|\sML\b|\smoneyline', str(leg.get('title') or ''), maxsplit=1, flags=re.I)[0]
    name = name.strip().lower()
    if not name:
        return None
    exact = [k for k, t in game['teams'].items() if name in t['names']]
    if len(exact) == 1:
        return exact[0]
    loose = [k for k, t in game['teams'].items() if any(n.startswith(name) or name.startswith(n) for n in t['names'])]
    return loose[0] if len(loose) == 1 else None


def cover_margin(leg, game):
    """How many points a team leg is covering by right now (negative: not covering), or None."""
    market = leg.get('marketType') or leg.get('market')
    key = team_key(leg, game) if market in ('spread', 'moneyline') else None
    if key is None:
        return None
    mine = game['teams'][key]
    other = next((t for k, t in game['teams'].items() if k != key), None)
    if not other or mine['score'] is None or other['score'] is None:
        return None
    return mine['score'] - other['score'] + (float(leg.get('line') or 0) if market == 'spread' else 0)


def seconds_left(clock):
    try:
        minutes, _, secs = str(clock).partition(':')
        return int(minutes) * 60 + float(secs or 0)
    except ValueError:
        return None


def late(league, game, minutes):
    """True in the second half (college basketball) or fourth quarter, with at most `minutes` left."""
    final_period = 2 if league == 'CBB' else 4
    left = seconds_left(game['clock'])
    return game['period'] >= final_period and left is not None and left <= minutes * 60


def second_half(league, game):
    return game['period'] >= (2 if league == 'CBB' else 3)


def leg_status(leg, game):
    """'won', 'lost', 'push', 'open' or 'unknown', with a short live note. A push is settled, not lost."""
    if game is None:
        return 'unknown', ''
    if game['state'] == 'pre':
        return 'open', 'not started'
    market = leg.get('marketType') or leg.get('market')
    if market in ('spread', 'moneyline'):
        margin = cover_margin(leg, game)
        if margin is None:
            return 'unknown', ''
        key = team_key(leg, game)
        mine = game['teams'][key]
        other = next(t for k, t in game['teams'].items() if k != key)
        note = f"{mine['score']}-{other['score']}, {game['status']}"
        if game['completed']:
            return ('won' if margin > 0 else 'push' if margin == 0 else 'lost'), note
        return 'open', note
    if not str(leg.get('gameId') or '').startswith('NBA-'):
        return 'unknown', ''                 # only NBA box scores are read for player legs
    stat = STATS.get(leg.get('market'))
    line = leg.get('line')
    player = game['players'].get(str(leg.get('athleteId')))
    if not stat or not isinstance(line, (int, float)):
        return 'unknown', ''
    if player is None:
        return ('unknown', '') if game['completed'] else ('open', f"no line yet, {game['status']}")
    try:
        value = float(player.get(stat))
    except (TypeError, ValueError):
        return 'unknown', ''
    note = f"{value:g} {stat} (needs {math.floor(line) + 1}), {game['status']}"
    if leg.get('direction') == 'over':
        if value > line:
            return 'won', note
        if game['completed']:
            return ('push' if value == line else 'lost'), note
        return 'open', note
    if value > line:
        return 'lost', note
    if game['completed']:
        return ('push' if value == line else 'won'), note
    return 'open', note


def message(ticket, last, note, done, total):
    stake, payout = money(ticket)
    title = ticket.get('title') or 'Ticket'
    lines = [f"{done} of {total} legs in. Last leg: {last.get('title')} ({note})."]
    if payout:
        hedge = payout / decimal(-110)
        lines.append(f"${stake:,.2f} returns ${payout:,.2f}.")
        lines.append(f"Check the cash-out offer in your app. Hedge math: if the other side of the last leg is -110, "
                     f"${hedge:,.2f} on it returns ${payout:,.2f} either way (scale it to your stake).")
    return f'Hedge spot: {title}', ' '.join(lines)


def football_candidates(watch):
    """Tickets the football live tracker follows, from its own leg states."""
    groups = {}
    for row in (watch.get('picks') or {}).values():
        groups.setdefault(row.get('pickId'), []).append(row)
    out = []
    for pick_id, legs in groups.items():
        if len(legs) < 2:
            continue
        states = [str(r.get('state') or '') for r in legs]
        if any(s == 'final-loss' for s in states):
            continue
        open_legs = [r for r, s in zip(legs, states) if s not in ('final-win', 'hit-early', 'final-push')]
        if len(open_legs) == 1:
            out.append((pick_id, open_legs[0], len(legs)))
    return out


def read_lines(path):
    try:
        return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def read_tickets(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    rows = data.get('tickets') if isinstance(data, dict) else data
    return [r for r in rows or [] if isinstance(r, dict)]


def tracked_tickets(root, owner_path, now):
    """Every open multi-leg ticket worth watching: posted NBA tickets, the community tickets the owner bets
    (Four on the Floor) and the owner's own tickets from their screenshots."""
    rows = open_tickets(read_lines(Path(root) / 'data' / 'nba-fun' / 'tickets.jsonl'), now)
    for source in (read_tickets(Path(root) / 'data' / 'community.json'), read_tickets(owner_path)):
        shaped = [dict(t, type='publish', firstKickoff=t.get('firstKickoff') or t.get('kickoff'))
                  for t in source if t.get('status', 'active') == 'active' and not t.get('result')]
        rows += open_tickets(shaped, now)
    # One entry per ticket id; the owner's own copy (read last, with their real stake) wins. An owner ticket that
    # is the same bet as a community ticket reuses the community id (Codex review, Dec 16).
    return list({row['id']: row for row in rows if row.get('id') is not None}.values())


def money(ticket):
    """(stake, payout) in dollars: the owner's own ticket's real numbers, else the $20 example."""
    stake, to_pay = ticket.get('stake'), ticket.get('toPay')
    if isinstance(stake, (int, float)) and isinstance(to_pay, (int, float)):
        return float(stake), float(to_pay)
    odds = ticket.get('odds')
    return (EXAMPLE_STAKE, EXAMPLE_STAKE * decimal(odds)) if isinstance(odds, (int, float)) else (None, None)


def live_calls(ticket, leg, game, note):
    """LOCK and SLIPPING pings for a live last team leg: [(kind, title, text)]."""
    if not game or game['state'] != 'in':
        return []
    margin = cover_margin(leg, game)
    if margin is None:
        return []
    league = str(leg.get('gameId') or '').partition('-')[0]
    stake, payout = money(ticket)
    pays = f' It pays ${payout:,.2f}.' if payout else ''
    title = ticket.get('title') or 'Ticket'
    out = []
    if margin >= LOCK_MARGIN and second_half(league, game):
        out.append(('lock', f'Lock spot: {title}',
                    f"Last leg {leg.get('title')} is covering by {margin:g} ({note}).{pays} Check the cash-out now: "
                    'taking most of it is the safe play. College and NBA leads like this can vanish '
                    '(Bellarmine blew a 9-point lead on Dec 16).'))
    if margin <= 0 and late(league, game, 8):
        out.append(('slip', f'Slipping: {title}',
                    f"Last leg {leg.get('title')} is not covering right now ({note}). If you want something back, "
                    'check the cash-out offer before it shrinks.'))
    return out


def run(now=None, root=ROOT, state_path=STATE, fetch=fetch_json, notify=None, log=print,
        watch_path=CONF / 'live-watch.json', owner_path=OWNER_TICKETS):
    now = now or datetime.now(timezone.utc)
    state_path = Path(state_path)
    try:
        state = json.loads(state_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        state = {}
    sent = state.setdefault('sent', {})
    games, alerts = {}, []
    for ticket in tracked_tickets(root, owner_path, now):
        if ticket.get('id') is None:
            continue
        results = []
        for leg in ticket['legs']:
            gid = str(leg.get('gameId') or '')
            if gid not in games:
                try:
                    league, _, event = gid.partition('-')
                    if league not in LEAGUES:
                        raise KeyError(league)
                    games[gid] = game_state(fetch(SUMMARY.format(LEAGUES[league], event)))
                except Exception as error:  # a feed hiccup is not a state change
                    log(f'hedge alert: {gid} unavailable ({type(error).__name__})')
                    games[gid] = None
            results.append(leg_status(leg, games[gid]))
        kinds = [r[0] for r in results]
        if 'lost' in kinds or 'unknown' in kinds or kinds.count('open') != 1 or 'push' in kinds:
            continue                         # a push reprices the ticket; no payout line we can trust
        index = kinds.index('open')
        leg, note = ticket['legs'][index], results[index][1]
        if ticket['id'] not in sent and ticket['id'] not in {key for key, _ in alerts}:
            alerts.append((ticket['id'], message(ticket, leg, note, len(kinds) - 1, len(kinds))))
        for kind, title, text in live_calls(ticket, leg, games.get(str(leg.get('gameId') or '')), note):
            if f"{ticket['id']}:{kind}" not in sent and f"{ticket['id']}:{kind}" not in {k for k, _ in alerts}:
                alerts.append((f"{ticket['id']}:{kind}", (title, text)))
    try:
        watch = json.loads(Path(watch_path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        watch = {}
    for pick_id, leg, total in football_candidates(watch):
        if pick_id in sent:
            continue
        note = f"{leg.get('value')} vs {leg.get('line')}, {leg.get('gameStatus') or 'not started'}"
        alerts.append((pick_id, (f'Hedge spot: {pick_id}',
                                 f"{total - 1} of {total} legs in. Last leg still open ({note}). "
                                 "Check the cash-out offer in your app.")))
    cutoff = now - timedelta(days=14)
    for key, (title, text) in alerts:
        # Record each ping before sending it, so a later failure can never repeat one (Codex review, Dec 16).
        sent[key] = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        state['sent'] = {k: v for k, v in sent.items() if when(v) >= cutoff}
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=1, sort_keys=True) + '\n', encoding='utf-8')
        if notify:
            notify(title, text)
        log(f'hedge alert: {key}')
    return [key for key, _ in alerts]
