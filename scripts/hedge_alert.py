"""Ping the owner's phone when a posted ticket is down to its last leg (owner, Dec 16).

Owner: "if you believe there is a hedge opportunity or possible cashout with plays weve posted to ping me
immediately." The five-minute Discord job calls run(). For every public multi-leg NBA ticket still open
(data/nba-fun/tickets.jsonl: parlays, Daily Doubles, lottos, Climb steps) it reads ESPN's free game summary,
marks each leg won, lost or still open, and when nothing has lost and exactly one leg is still open it sends
one phone alert per ticket: the last leg, where it stands, what $20 returns, and the equal-return hedge math.
Football tickets use the live tracker's own leg states (live_watch.json).

It never places, recommends sizing for, or publishes anything; the owner decides. It never reads a sportsbook
(cash-out offers are in the owner's app only), and no price in the alert is invented: the hedge line uses the
example price it names.
"""
import json
import math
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
        if row.get('type') != 'publish' or row.get('id') in settled or len(row.get('legs') or []) < 2:
            continue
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
        teams[str((side.get('team') or {}).get('id'))] = {'score': score, 'home': side.get('homeAway') == 'home'}
    players = {}
    for team in (summary.get('boxscore') or {}).get('players') or []:
        for block in team.get('statistics') or []:
            keys = block.get('keys') or []
            for athlete in block.get('athletes') or []:
                line = dict(zip(keys, athlete.get('stats') or []))
                players[str((athlete.get('athlete') or {}).get('id'))] = line
    return {'teams': teams, 'players': players, 'state': kind.get('state'),
            'completed': bool(kind.get('completed')), 'status': kind.get('shortDetail') or kind.get('detail') or ''}


def leg_status(leg, game):
    """'won', 'lost', 'push', 'open' or 'unknown', with a short live note. A push is settled, not lost."""
    if game is None:
        return 'unknown', ''
    if game['state'] == 'pre':
        return 'open', 'not started'
    market = leg.get('marketType') or leg.get('market')
    if market in ('spread', 'moneyline'):
        mine = game['teams'].get(str(leg.get('team')))
        other = next((t for k, t in game['teams'].items() if k != str(leg.get('team'))), None)
        if not mine or not other or mine['score'] is None or other['score'] is None:
            return 'unknown', ''
        margin = mine['score'] - other['score'] + (float(leg.get('line') or 0) if market == 'spread' else 0)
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
    odds = ticket.get('odds')
    payout = EXAMPLE_STAKE * decimal(odds) if isinstance(odds, (int, float)) else None
    title = ticket.get('title') or 'Ticket'
    lines = [f"{done} of {total} legs in. Last leg: {last.get('title')} ({note})."]
    if payout:
        hedge = payout / decimal(-110)
        lines.append(f"At {odds:+d}, $20 returns ${payout:,.2f}.")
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


def run(now=None, root=ROOT, state_path=STATE, fetch=fetch_json, notify=None, log=print,
        watch_path=CONF / 'live-watch.json'):
    now = now or datetime.now(timezone.utc)
    state_path = Path(state_path)
    try:
        state = json.loads(state_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        state = {}
    sent = state.setdefault('sent', {})
    path = Path(root) / 'data' / 'nba-fun' / 'tickets.jsonl'
    try:
        rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    except (OSError, ValueError):
        rows = []
    games, alerts = {}, []
    for ticket in open_tickets(rows, now):
        if ticket['id'] in sent:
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
        alerts.append((ticket['id'], message(ticket, ticket['legs'][index], results[index][1],
                                             len(kinds) - 1, len(kinds))))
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
