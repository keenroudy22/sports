"""Today's card against the owner's daily standard (owner, Nov 30). Read-only.

The owner's standard, every day with games:
  - five straights, one of them the 2u Chef's Pick (the favorite of the five)
  - one daily parlay of favorites (each leg -115 or shorter), +300 to +560
  - a Climb step only when a great one shows up (owner, Nov 30: not a priority)
  - Saturday and Sunday: one full-slate lotto, five or more legs at +1000 or longer; other days only when one shows up
The daily operator runs this at the start of every run and works the "still needed" list. It reads
the public record, the NBA and CBB ledgers and the private release queue; it never writes or posts.

Usage: scripts/daily_checklist.py [--json]
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parent.parent
STRAIGHTS = 5
# Owner, Nov 30: "5 straights a day." Five is the whole day across every sport, not a floor: a sixth is
# refused at admission. A primetime game's play takes one of the five, chosen with the morning card.
STRAIGHT_CAP_FROM = date(2026, 12, 1)
FOOTBALL = ('NFL', 'CFB')
SUPPORTED = ('NFL', 'CFB', 'NBA')
SITE = 'https://keenkooks.com/data/app/today-hero.json'      # rewritten by every publish
SITE_LAG = timedelta(minutes=90)      # a hosted build takes 7 to 25 minutes and a newer push can replace a waiting one


def kind_of(row):
    """straight, ladder, daily-double, double-dip, lotto or parlay; None for rows outside the standard."""
    if row.get('personalTicket') or row.get('historicalImport') or row.get('community'):
        return None
    if row.get('parlayType') == 'ladder':
        return 'ladder'
    if row.get('legs') or row.get('parlayType'):
        style = row.get('parlayStyle')
        if style == 'daily-double':
            return 'daily-double'
        if style == 'double-dip':
            return 'double-dip'
        if style in ('stored-lotto', 'lotto'):
            return 'lotto'
        if style == 'first-quarter':
            return None
        return 'parlay'
    return 'straight'


def label(row):
    return str(row.get('title') or row.get('selection') or row.get('id'))


def slate(games, day, now):
    """{league: [kickoffs not yet started]} for the Eastern day."""
    out = {}
    for game in games.values():
        league = game.get('league')
        if league not in SUPPORTED:
            continue
        try:
            kickoff = gates.when(game.get('kickoff'))
        except (TypeError, ValueError):
            continue
        if eastern_date(kickoff) == day and kickoff > now and game.get('state') in (None, 'pre', 'scheduled'):
            out.setdefault(league, []).append(kickoff)
    return out


def chef_named(day, rows):
    path = ROOT / 'data/daily-chef-designations.json'
    try:
        designated = day.isoformat() in json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        designated = False
    return designated or any(row.get('dailyChef') is True for row in rows)


def climb_status(ctx, today, eligible_today, now):
    import ladder
    first, latest = ladder.with_nba(ctx)
    where = ladder.state(first, latest, now)
    steps = []
    for row in first.values():
        if row.get('parlayType') != 'ladder':
            continue
        try:
            steps.append(eastern_date(gates.when(row.get('publishedAt') or row.get('admittedAt'))))
        except (TypeError, ValueError):
            continue
    last = max(steps) if steps else None
    gap = (today - last).days if last else None
    if where.get('open'):
        state, needed = f"step {where.get('step')} is open; the next waits for its result", False
    elif last == today:
        state, needed = 'today\'s step is in', False
    elif not eligible_today:
        state, needed = 'no NFL, CFB or NBA games today', False
    else:
        # Owner, Nov 30: the Climb runs when a great step shows up, not on a schedule.
        when = f'last step {gap} days ago' if gap is not None else 'no step yet in this run'
        state, needed = f'optional ({when}); post a step only when one really stands out', False
    return {'run': where.get('run'), 'step': where.get('step'), 'stake': where.get('stake'),
            'lastStepDay': last.isoformat() if last else None, 'state': state, 'needed': needed}


def context(now):
    """The record, the NBA/CBB ledgers and the private release queue as of now."""
    import prop_ticket_review
    import release_queue
    import run
    ctx = gates.Stores().as_of(now)
    results_games = dict(ctx.games)
    release_queue.merge_context(ctx, run.CONF)
    ctx.games.update(prop_ticket_review.nba_fixtures(ROOT))
    games = {**ctx.games, **getattr(ctx, 'risk_games', {})}
    rows = {**getattr(ctx, 'risk_external', {}), **ctx.first}
    return ctx, games, rows, results_games


def day_rows(rows, games, day):
    """(key, row, kind) for every standard-card row on the Eastern day, posted or queued."""
    import staking
    for key, row in rows.items():
        if staking.day(row, games) != day or row.get('withdrawn') or row.get('status') == 'withdrawn':
            continue
        kind = kind_of(row)
        if kind is not None:
            yield key, row, kind


def cap_refusal(candidate, now, loaded=None):
    """None while the candidate's day has room; otherwise why a sixth straight is refused."""
    import staking
    _, games, rows, _ = loaded or context(now)
    day = staking.day(candidate, games)
    if day is None or day < STRAIGHT_CAP_FROM:
        return None
    taken = [key for key, _, kind in day_rows(rows, games, day)
             if kind == 'straight' and key != candidate.get('id')]
    if len(taken) < STRAIGHTS:
        return None
    return f'{day} already has {len(taken)} straights; five a day across every sport is the limit (owner, Nov 30)'


def straights_needed(card, chef):
    """Dec 28: "2 more straights" pushed weak plays onto the card. One keeps the day from being blank; five is a limit."""
    needed = []
    if not card['straight']:
        needed.append('one straight we like, so the day is not blank (two or three good ones is a full card)')
    if not chef:
        needed.append("the Chef's Pick if one qualifies: settled full-time role, 8+ games in it, 2u, "
                      '"chef": true in its spec; otherwise none')
    return needed


def x_state(key, state, x_log, now):
    """Where a posted play stands on X (Dec 22: Mbadinga was on the site and Discord but never reached X, and nobody
    saw it). 'on X', 'X queued', 'X waits for the day's swipe', or 'NOT ON X' so it is seen the same morning."""
    if state != 'posted':
        return None
    entries = [e for e in x_log.get('posts', []) if e.get('id') == key and not e.get('cancelledAt')]
    if any(e.get('tweetId') or e.get('sentAt') for e in entries):
        return 'on X'
    if any(e.get('bufferPostId') for e in entries):
        return 'X queued'
    try:
        import one_swipe
        row, kickoff = one_swipe.known(key)
        swipe = row and one_swipe.state(row, kickoff, x_log, now)
        if swipe == 'carried':
            return "on X in the day's swipe"
        if swipe:
            return "X waits for the day's swipe"
    except Exception:  # read-only report
        pass
    return 'NOT ON X'


def checklist(now=None):
    import receipts
    import x_post
    now = now or datetime.now(timezone.utc)
    today = eastern_date(now)
    ctx, games, rows, results_games = context(now)
    card = {'straight': [], 'daily-double': [], 'double-dip': [], 'parlay': [], 'lotto': [], 'ladder': []}
    todays = []
    try:
        x_log = x_post.load_log()
    except Exception:  # read-only report
        x_log = {'posts': []}
    for key, row, kind in day_rows(rows, games, today):
        todays.append(row)
        state = 'queued' if row.get('_pendingRelease') else 'posted'
        card[kind].append({'id': key, 'title': label(row), 'odds': row.get('odds'), 'riskUnits': row.get('riskUnits'),
                           'state': state, 'x': x_state(key, state, x_log, now),
                           'chef': row.get('dailyChef') is True})
    on = slate(games, today, now)
    football = any(on.get(league) for league in FOOTBALL)
    weekend = today.weekday() in (5, 6)
    first_start = min((k for starts in on.values() for k in starts), default=None)
    chef = chef_named(today, todays)
    climb = climb_status(ctx, today, football or bool(on.get('NBA')), now)
    try:
        recap = receipts.prior_day_results_hold(ctx.first, ctx.latest, results_games, x_post.load_log(), now,
                                                cutoff=False)
    except Exception as error:  # read-only report; never stop the run over it
        recap = f'recap check failed ({type(error).__name__})'
    needed, optional = [], []
    if on:
        needed += straights_needed(card, chef)
        # The Daily Double is paused (owner, Dec 22) and the Double Dip is optional, so neither is required.
        # Owner, Dec 28 and 30: "I dont want to force anything". A parlay is an extra, only with legs we would bet alone.
        if not card['parlay'] and not (weekend and football):
            optional.append('a daily parlay, only with legs we would each bet alone (+300 to +560, stored_ticket.py)')
        if weekend and football and len(card['parlay']) < 3:
            optional.append(f"weekend slate parlays: {len(card['parlay'])} of 3 (early, midday, late; +300 to +560)")
        if climb['needed']:
            needed.append(f"a Climb step: {climb['state']} (stored_ticket.py --climb)")
        if weekend and football and not card['lotto']:
            needed.append('the full-slate lotto: 5+ legs from different games, +1000 or longer (stored_ticket.py --style lotto)')
    return {'day': today.isoformat(), 'at': gates.stamp(now),
            'slate': {league: len(starts) for league, starts in sorted(on.items())},
            'firstStart': gates.stamp(first_start) if first_start else None,
            'card': card, 'chef': chef, 'climb': climb, 'weekend': weekend,
            'recapHold': recap, 'needed': needed, 'optional': optional}


def text(report):
    day = datetime.fromisoformat(report['day'])
    lines = [f"Today's card · {day:%a %b} {day.day}"]
    if not report['slate']:
        lines.append('No supported games left today.')
    else:
        start = gates.when(report['firstStart']).astimezone(gates.EASTERN)
        lines.append('Slate: ' + ', '.join(f'{n} {league}' for league, n in report['slate'].items())
                     + f" · first start {start:%-I:%M %p} ET (post each window 60 minutes before its first start)")
    card = report['card']
    for kind, word in (('straight', 'Straights'), ('daily-double', 'Daily Double'), ('double-dip', 'Double Dip'), ('parlay', 'Parlay'),
                       ('lotto', 'Lotto'), ('ladder', 'Climb ticket today')):
        items = card.get(kind, [])
        shown = '; '.join((f"{item['title']} {item['odds']:+d}" if isinstance(item.get('odds'), int) else item['title'])
                          + (f" [{item['x']}]" if item.get('x') else '') for item in items) or 'none'
        count = f" {len(items)}/{STRAIGHTS}" if kind == 'straight' else ''
        lines.append(f"{word}{count}: {shown}")
    lines.append(f"Chef's Pick: {'named' if report['chef'] else 'not named yet'}")
    climb = report['climb']
    lines.append(f"Climb run {climb['run']} step {climb['step']} (${climb['stake']}): {climb['state']}")
    lines.append(f"Yesterday's recap: {report['recapHold'] or 'done'}")
    if report.get('site'):
        lines.append(report['site'])
    if report.get('lineups'):
        lines.append('LINEUP NEWS TO CHECK NOW (read it, then bowl_check.py add for a bowl, and recheck any play in the game):')
        lines += [f'  - {item}' for item in report['lineups']]
    if report['needed']:
        lines.append('Still needed:')
        lines += [f'  - {item}' for item in report['needed']]
    if report.get('optional'):
        lines.append('Optional, never forced:')
        lines += [f'  - {item}' for item in report['optional']]
    if not report['needed'] and report['slate']:
        lines.append('The card is full. Five straights is the whole day: do not add a sixth.')
    return '\n'.join(lines)


def published_at(url=SITE):
    """When keenkooks.com last changed, or None when it cannot be read."""
    import urllib.request
    from email.utils import parsedate_to_datetime
    try:
        ask = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'KooknDesk'})
        with urllib.request.urlopen(ask, timeout=10) as answer:
            return parsedate_to_datetime(answer.headers['Last-Modified']).astimezone(timezone.utc)
    except (OSError, TypeError, ValueError, KeyError):
        return None


def waiting_since(now, root=None):
    """The newest pushed change that has had long enough to reach the site."""
    import subprocess
    try:
        out = subprocess.run(['git', 'log', '-1', f'--before={int((now - SITE_LAG).timestamp())}', '--format=%ct', 'origin/main'],
                             cwd=root or ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
        return datetime.fromtimestamp(int(out), timezone.utc)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def site_line(now, published, pushed):
    """On Dec 3 a failed hosted build froze the site for hours and nothing said so."""
    if published is None:
        return 'Website: could not read it just now; check keenkooks.com before the next play'
    clock = published.astimezone(gates.EASTERN)
    if pushed and published < pushed:
        return (f'WEBSITE IS STUCK: it last changed {clock:%a %-I:%M %p} ET and newer work has been waiting over '
                f'{int(SITE_LAG.total_seconds() // 60)} minutes. Look at gh run list -R keenroudy22/sports and tell the lead')
    return f'Website: up to date ({clock:%-I:%M %p} ET)'


def lineup_news(now):
    """Owner, Dec 30: Kentucky's quarterback was reported out the night before and no run went back to look."""
    try:
        import bowl_checks
        import lineup_watch
        games = json.loads((ROOT / 'site/data/slate.json').read_text(encoding='utf-8')).get('games', [])
        checks = bowl_checks.load()
        state = lineup_watch.load()
        out = [f"{row['game']}: {row['headline']} ({row['at']})" for row in lineup_watch.waiting(state, checks, now)[:12]]
        out += [f'{line}, check it again' for line in lineup_watch.open_checks(games, checks, now)]
        if not state.get('readAt') or now - lineup_watch.when(state['readAt']) > timedelta(hours=1):
            out.append('the lineup watch has not read ESPN in over an hour: search each game by hand and tell the builder')
        return out
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [f'the lineup watch could not be read ({type(error).__name__}): search each game by hand']


def main():
    report = checklist()
    now = datetime.now(timezone.utc)
    report['lineups'] = lineup_news(now)
    report['site'] = site_line(now, published_at(), waiting_since(now))
    print(json.dumps(report, indent=1, default=str) if '--json' in sys.argv else text(report))


if __name__ == '__main__':
    main()
