"""Prospective owner-approved stakes and shared game-day exposure. No network calls."""
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

VERSION = '2026-10-23-half-unit-shared-cap'
EFFECTIVE = datetime.fromisoformat('2026-10-23T17:40:00+00:00')
CURRENT_VERSION = '2026-10-29-one-two-unit-shared-cap'
CURRENT_EFFECTIVE = datetime.fromisoformat('2026-10-29T13:28:41+00:00')
EASTERN = ZoneInfo('America/New_York')
OWNER_UNIT = 25  # Private Climb dollar-to-exposure conversion; never rescale old results.
SEPARATE_CLIMB = datetime.fromisoformat('2026-11-19T16:11:00+00:00')
CAP_EFFECTIVE = datetime.fromisoformat('2026-11-08T15:30:00+00:00')
# Owner standard, Nov 30: five straights with a 2u Chef's Pick plus the 0.25u
# Daily Double and parlay is 6.5u, so an ordinary day's ceiling is 7u.
STANDARD_CAP_EFFECTIVE = datetime.fromisoformat('2026-11-30T05:00:00+00:00')
CBB_REVIEW_HOLD_FROM = datetime.fromisoformat('2026-11-25T21:52:00+00:00')
CBB_REVIEW_HOLD = 'New CBB plays paused for a selection review'


def cbb_review_hold(candidate, now):
    if now < CBB_REVIEW_HOLD_FROM:
        return None
    game_ids = [candidate.get('eventId'), candidate.get('gameId'),
                *(candidate.get('gameIds') or []),
                *(leg.get('gameId') for leg in (candidate.get('legs') or [])
                  if isinstance(leg, dict))]
    if candidate.get('league') == 'CBB' or any(str(key).startswith('CBB-') for key in game_ids):
        return CBB_REVIEW_HOLD
    return None


def active(now):
    return now >= EFFECTIVE


def instant(value):
    try:
        result = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return result if result.tzinfo else None
    except (TypeError, ValueError):
        return None


def policy_for(now, lane=None):
    # Full Sends and fun tickets were not included in the owner's stake change.
    if now >= CURRENT_EFFECTIVE and lane in (None, 'best_bet', 'chef_pick'):
        return CURRENT_VERSION
    return VERSION


def prop_research_copy(offer, now):
    """Separate unchanged per-unit model proof from the new public stake policy.

    The frozen adapter's half-unit baseline is not a stake authorization. Only an
    otherwise exact current ordinary stake may use that research identity; the
    public offer is independently checked and retained at its actual terms.
    """
    if (offer.get('stakingPolicy') == CURRENT_VERSION
            and policy_for(now, offer.get('lane')) == CURRENT_VERSION
            and offer.get('lane') in (None, 'best_bet')
            and type(offer.get('riskUnits')) in (int, float)
            and offer['riskUnits'] == 1):
        return dict(offer, riskUnits=.5)
    return dict(offer)


def expected(pick):
    if pick.get('stakingPolicy') == VERSION:
        return 1 if pick.get('lane') == 'chef_pick' else .5
    # Owner, Nov 29: the day's named Chef's Pick (a reviewed straight) is 2u.
    if pick.get('dailyChef') is True and not (pick.get('legs') or pick.get('parlayType')):
        return 2
    return 2 if pick.get('lane') == 'chef_pick' else 1


def apply(pick, now):
    if active(now) and not (pick.get('legs') or pick.get('parlayType')):
        pick.update(stakingPolicy=policy_for(now, pick.get('lane')))
        pick['riskUnits'] = expected(pick)
    return pick


def day(pick, games):
    times = [instant(pick.get('kickoff'))]
    times += [instant(games.get(key, {}).get('kickoff')) for key in pick.get('gameIds') or []]
    times = [value for value in times if value]
    return min(times).astimezone(EASTERN).date() if times else None


def units(pick):
    climb = pick.get('parlayType') == 'ladder'
    value = ((pick.get('ladder') or {}).get('stake') if climb else pick.get('riskUnits', 1))
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        return None
    return float(value) / OWNER_UNIT if climb else float(value)


def large_slate(on, games, now=None):
    # Eight eligible-sport games is the existing definition of a large slate.
    leagues = {'NFL', 'CFB', 'NBA'}
    if on >= SEPARATE_CLIMB.astimezone(EASTERN).date() and (now is None or now >= SEPARATE_CLIMB):
        leagues.add('CBB')
    count = sum(g.get('league') in leagues and day(g, {}) == on for g in games.values())
    return on.weekday() in (5, 6) or count >= 8


# Owner, Nov 30: three of the day's NBA straights failed the new pick checks. They stay public and are
# graded as posted; the owner asked for three replacements the same day, so that day has room for them.
REPLACEMENT_DAYS = {'2026-11-30': 10}


def limit(on, games, now=None):
    now = now or datetime.now(CAP_EFFECTIVE.tzinfo)
    if on.isoformat() in REPLACEMENT_DAYS:
        return REPLACEMENT_DAYS[on.isoformat()]
    large = large_slate(on, games, now)
    if now >= STANDARD_CAP_EFFECTIVE and on >= STANDARD_CAP_EFFECTIVE.astimezone(EASTERN).date():
        return 8 if large else 7
    if now >= CAP_EFFECTIVE and on >= CAP_EFFECTIVE.astimezone(EASTERN).date():
        return 8 if large else 5
    return 5 if large else 3


def check(candidate, ctx):
    held = cbb_review_hold(candidate, ctx.now)
    if held:
        return held
    if not active(ctx.now):
        return None
    games = {**ctx.games, **getattr(ctx, 'risk_games', {})}
    on = day(candidate, games)
    if on is None:
        return 'shared exposure: missing game day'
    separate_climb = ctx.now >= SEPARATE_CLIMB and on >= SEPARATE_CLIMB.astimezone(EASTERN).date()
    if separate_climb and candidate.get('parlayType') == 'ladder':
        # The Climb admission checks its own earned rollover and one open rung.
        return None if units(candidate) is not None else 'Climb exposure: candidate stake unknown'
    rows = {**getattr(ctx, 'risk_external', {}), **ctx.first}
    used = 0
    day_rows=[]
    for key, row in rows.items():
        if key == candidate.get('id') or day(row, games) != on:
            continue
        # Settlements/expired quotes NEVER replenish the day's budget.
        if row.get('_pendingRelease') and (row.get('held') or row.get('withdrawn')):
            continue
        if separate_climb and row.get('parlayType') == 'ladder':
            continue
        value = units(row)
        if value is None and row.get('personalTicket'):
            # The owner's own ticket logged without a stake is not a Kook'n play; it must not block the
            # desk's tickets (Dec 10: an unstaked personal ticket held the Daily Double and the TNF parlay).
            continue
        if value is None:
            return f'shared exposure: stake unknown for {key}'
        used += value
        day_rows.append(row)
    value = units(candidate)
    ceiling = limit(on, games, ctx.now)
    # Owner's Nov8 follow-up delegates this full rollover after the fourth
    # straight released. This allowance remains for this exact Step3 only. It
    # neither replenishes today's budget nor authorizes a later Step4.
    info = candidate.get('ladder') or {}
    if (on.isoformat() == '2026-11-08'
            and ctx.now.astimezone(EASTERN).date() == on
            and candidate.get('id') == 'NFL-2026-W9-ladder-1108-c4s3-fd'
            and candidate.get('parlayType') == 'ladder'
            and info.get('run') == 4 and info.get('step') == 3
            and type(info.get('stake')) is int and info['stake'] == 76
            and not info.get('stakeAdjustment')):
        ceiling = max(ceiling, 7.04)
    # The owner also delegates a later Step4 only if today's Step3 actually
    # wins. Allow its recorded 80% rollover, never a fresh stake or a fifth
    # step. All quote, source, timing and one-open-step gates still apply.
    prior_id = 'NFL-2026-W9-ladder-1108-c4s3-fd'
    prior = {**ctx.first.get(prior_id, {}), **getattr(ctx, 'latest', {}).get(prior_id, {})}
    prior_info = prior.get('ladder') or {}
    rollover = prior_info.get('nextStake')
    if (on.isoformat() == '2026-11-08' and ctx.now.astimezone(EASTERN).date() == on
            and candidate.get('id') in ('NFL-2026-W9-ladder-1108-c4s4-fd', 'NFL-2026-W9-ladder-1108-c4s4-dk')
            and candidate.get('parlayType') == 'ladder'
            and info.get('run') == 4 and info.get('step') == 4
            and prior.get('result') == 'win' and prior_info.get('stake') == 76
            and type(rollover) is int and 0 < rollover <= 95
            and type(info.get('stake')) is int and info['stake'] == rollover
            and not info.get('stakeAdjustment')):
        ceiling = max(ceiling, 7.04 + rollover/OWNER_UNIT)
    if value is None:
        return 'shared exposure: candidate stake unknown'
    if used + value > ceiling + 1e-9:
        return f'shared exposure: {used:g}u reserved + {value:g}u exceeds {ceiling:g}u on {on}'
    # Once NBA joins the ordinary card, its separate ledger must not create a
    # second straight allowance beside football's existing five/eight ceiling.
    import nba_pick_policy
    def league(row):
        return row.get('league') or games.get((row.get('gameIds') or [None])[0],{}).get('league')
    def straight(row):
        return (league(row) in ('NFL','CFB','NBA','CBB') and not row.get('legs')
                and not row.get('parlayType') and not row.get('personalTicket')
                and not row.get('historicalImport'))
    if (nba_pick_policy.active(ctx.now) and straight(candidate)
            and (league(candidate) in ('NBA','CBB') or any(league(r) in ('NBA','CBB') for r in day_rows))):
        maximum=8 if large_slate(on, games, ctx.now) else 5
        count=sum(straight(r) for r in day_rows)
        if count>=maximum:
            return f'shared exposure: {count} straights already reserved; daily straight-count cap is {maximum}'
    return None


def external(root, now):
    """Read other lanes once when constructing a live/rehearsal context."""
    root = Path(root)
    rows, games = {}, {}
    def read(path, fallback):
        return json.loads(path.read_text()) if path.exists() else fallback
    for path in [*(root / 'data/nba-trial').glob('*.jsonl'), *(root / 'data/cbb-picks').glob('*.jsonl')]:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            import nba_pick_policy
            if row.get('id') in nba_pick_policy.OWNER_WITHDRAWN:
                continue
            if row.get('type') == 'publish' and (instant(row.get('publishedAt')) or now) <= now:
                rows[row['id']] = row
    for row in read(root / 'data/community.json', {'tickets': []}).get('tickets', []):
        # Owner-supplied already-placed tickets consume exposure, even before social delivery.
        rows[row['id']] = dict(row, riskUnits=row.get('riskUnits'))
    import nba_fun_record
    posts = read(root / 'data/x-posted.json', {}).get('posts', [])
    rows.update(nba_fun_record.risk_rows(root, posts, now))
    sports = read(root / 'site/data/sports.json', {})
    for league, block in sports.get('leagues', {}).items():
        if league in ('NBA','CBB'):
            for game in block.get('games', []):
                key = str(game['id']) if str(game['id']).startswith(league + '-') else league + '-' + str(game['id'])
                games[key] = dict(game, league=league)
    return rows, games
