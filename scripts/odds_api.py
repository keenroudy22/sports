"""Spreads and totals across books from The Odds API, captured before kickoff on a credit budget.

One call per league returns every upcoming game with each book's spread and total
(DraftKings, FanDuel, BetMGM, Caesars, BetRivers, ESPN BET, Fanatics, plus Hard Rock for Discord arb comparison). Each capture is
appended to data/odds/<league>-<season>.jsonl only when a game's numbers changed, with
the retrieval time; the board shows the best price per side and names the book, and
the scoreboard can grade closing-line value against the book a pick was taken at.

The free tier is 500 credits a month. A call costs 2 (two markets, one bookmaker group),
so the script paces itself: a league is captured only when it has a game inside two
days, at least 3.5 hours after its last capture, at most three times a day (four on its
big day), and never below a 24-credit reserve. data/odds/status.json carries the pacing
state and the last usage headers between runs, hosted or local.

The key comes from the ODDS_API_KEY environment variable and is never written to a log,
a URL in the store, or the repository. Without it the script prints that it skipped and
exits 0, so the hosted workflow runs whether or not the secret is set.

Usage: python scripts/odds_api.py
Stdlib only.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores
import features
import quota
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'data' / 'odds'
API = 'https://api.the-odds-api.com/v4/sports/{sport}/odds'
SPORTS = {'NFL': 'americanfootball_nfl', 'CFB': 'americanfootball_ncaaf'}
PICK_BOOKS = ('draftkings', 'fanduel', 'betmgm', 'caesars', 'betrivers', 'espnbet', 'fanatics')
# Hard Rock is captured for the Discord-only arb radar. It is deliberately not in PICK_BOOKS, so adding the comparison
# price cannot change an official play or fun ticket. Eight requested books still fit one <=10-book request group.
BOOKS = PICK_BOOKS + ('hardrockbet',)
MARKETS = ('spreads', 'totals')
COST = len(MARKETS)                       # credits per call: markets x bookmaker groups
WINDOW = timedelta(days=2)                # capture a league only with a game this close
MIN_GAP = timedelta(hours=3, minutes=30)  # between captures of one league
DAILY_CAP = {'NFL': {6: 4}, 'CFB': {5: 4}}  # weekday -> cap on the league's big day; else 3
DEFAULT_CAP = 3
RESERVE = 24                              # credits kept back for the month's last days
DAILY_CREDITS = 8                         # weekday ceiling across football
WEEKEND_CREDITS = 6                       # SharpAPI supplies broad weekend prop coverage
NEXT_DAY_COLLEGE_MIN_GAMES = 8            # protect Friday's last call for a real Saturday board
MONTHLY_LEAGUE_CREDITS = 70
FEATURED_DAY_CREDITS = 2 * COST          # one morning capture and one later capture
FEATURED_WEEKDAY = {'CFB': 5, 'NFL': 6}


def capped_month_projection(status, now):
    """A ceiling from the *remaining* free-plan daily caps, not elapsed-month pace."""
    usage = quota.current_month_usage(status.get('usage'), now)
    if not usage or usage.get('used') is None:
        return None
    used = int(usage['used'])
    today = eastern_date(now)
    spent_today = sum(int(row.get('count') or 0) * COST for row in (status.get('leagues') or {}).values()
                      if row.get('day') == today.isoformat())
    month = today.month
    day = today
    remaining = 0
    while day.month == month:
        cap = WEEKEND_CREDITS if day.weekday() in (5, 6) else DAILY_CREDITS
        remaining += max(0, cap - spent_today) if day == today else cap
        day += timedelta(days=1)
    return min(500 - RESERVE, used + remaining)


def normal(name):
    """Team names from two providers, made comparable."""
    text = str(name or '').lower().replace('&', ' and ')
    text = re.sub(r'\(.*?\)', ' ', text)
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def same_team(a, b):
    """Two spellings of one team: equal once normalised, or the same mascot and related first words.

    "UMass Minutemen" and "Massachusetts Minutemen", "UL Monroe Warhawks" and "Louisiana-Monroe
    Warhawks": the mascot matches and the first words share four letters in a row. The caller
    also requires the kickoff to match, which rules out two Tigers on the same afternoon.
    """
    x, y = normal(a), normal(b)
    if not x or not y:
        return False
    if x == y or x in y or y in x:
        return True
    xw, yw = x.split(), y.split()
    if xw[-1] != yw[-1]:
        return False
    if len(xw) > 1 and len(yw) > 1 and xw[-2:] == yw[-2:]:
        return True
    if xw[0] == yw[0]:
        return True
    first, other = (xw[0], yw[0]) if len(xw[0]) <= len(yw[0]) else (yw[0], xw[0])
    return any(first[i:i + 4] in other for i in range(len(first) - 3))


def match(events, games):
    """Odds API event -> slate game: both teams the same and a kickoff within six hours.

    ESPN's orientation wins when the providers disagree about who is home; the event is
    flagged `swapped` so the book lines are read against the right team.
    """
    pairs, unmatched = [], []
    for event in events:
        start = features.when(event['commence_time'])
        home, away = event.get('home_team'), event.get('away_team')
        found = swapped = None
        for game in games:
            if abs(features.when(game['kickoff']) - start) > timedelta(hours=6):
                continue
            if same_team(game['home']['name'], home) and same_team(game['away']['name'], away):
                found, swapped = game, False
                break
            if same_team(game['home']['name'], away) and same_team(game['away']['name'], home):
                found, swapped = game, True
                break
        if found:
            pairs.append((dict(event, swapped=swapped), found))
        else:
            unmatched.append(f"{away} at {home} {event.get('commence_time')}")
    return pairs, unmatched


def books_of(event, home, away):
    """book key -> spread (home side) and total, American prices, from one event.

    home and away are the slate's names; each book's outcomes are matched to them by team.
    """
    out = {}
    for book in event.get('bookmakers', []):
        entry = {'title': book.get('title'), 'updatedAt': book.get('last_update')}
        for market in book.get('markets', []):
            outcomes = {normal(o.get('name')): o for o in market.get('outcomes', [])}
            if market.get('key') == 'spreads':
                h = next((o for name, o in outcomes.items() if same_team(name, home)), None)
                a = next((o for name, o in outcomes.items() if same_team(name, away)), None)
                if h and a and isinstance(h.get('point'), (int, float)):
                    spread = {'home': h['point'], 'homePrice': h.get('price'), 'awayPrice': a.get('price')}
                    for label, outcome in (('home', h), ('away', a)):
                        if outcome.get('link'):
                            spread[f'{label}Link'] = outcome['link']
                        if outcome.get('sid'):
                            spread[f'{label}Sid'] = outcome['sid']
                    entry['spread'] = spread
            elif market.get('key') == 'totals':
                over, under = outcomes.get('over'), outcomes.get('under')
                if over and under and isinstance(over.get('point'), (int, float)):
                    total = {'line': over['point'], 'over': over.get('price'), 'under': under.get('price')}
                    for label, outcome in (('over', over), ('under', under)):
                        if outcome.get('link'):
                            total[f'{label}Link'] = outcome['link']
                        if outcome.get('sid'):
                            total[f'{label}Sid'] = outcome['sid']
                    entry['total'] = total
        if 'spread' in entry or 'total' in entry:
            out[book['key']] = entry
    return out


def best(record, side):
    """The best line and price for one side across a record's books: number first, then price.

    side: 'home', 'away', 'over' or 'under'. Returns (book key, line for that side, price) or None.
    """
    rows = []
    for key, book in record['books'].items():
        if key not in PICK_BOOKS:
            continue
        if side in ('home', 'away') and book.get('spread'):
            s = book['spread']
            line = s['home'] if side == 'home' else -s['home']
            price = s['homePrice'] if side == 'home' else s['awayPrice']
            rows.append((line, price if price is not None else -1000, key))
        elif side in ('over', 'under') and book.get('total'):
            t = book['total']
            line = -t['line'] if side == 'over' else t['line']   # a lower total is better for the over
            price = t['over'] if side == 'over' else t['under']
            rows.append((line, price if price is not None else -1000, key))
    if not rows:
        return None
    line, price, key = max(rows)
    if side == 'over':
        line = -line
    return key, line, price


EARLY = {'CFB': timedelta(days=7)}          # college lines open about a week out, and the edge is at the open
EARLY_CAP = 1                               # one early capture a day, before the near-kickoff captures begin


def due(league, games, status, now):
    """Why a league is or is not captured now; None means capture.

    Near kickoff (inside two days) a league is captured up to three times a day, four on its big day. College
    football is also captured once a day while its next games are up to a week out: its totals edge is at the
    opening number (docs/EDGE.md), so the desk has to see the lines soon after they open."""
    upcoming = [g for g in games if g['league'] == league and g.get('state') == 'pre' and now < features.when(g['kickoff'])]
    soon = [g for g in upcoming if features.when(g['kickoff']) <= now + WINDOW]
    early = [g for g in upcoming if features.when(g['kickoff']) <= now + EARLY.get(league, WINDOW)]
    if not early:
        return 'no game inside two days' if league not in EARLY else 'no game inside a week'
    local = now.astimezone(ZoneInfo('America/New_York'))
    # Overnight preparation already has the previous evening's captures. Do not
    # spend a new day's entire shared allowance before the morning selection.
    # An unusually early kickoff retains a real pregame refresh.
    if local.date().isoformat() >= '2026-10-23' and local.hour * 60 + local.minute < 390 \
            and not any(features.when(g['kickoff']) <= now + timedelta(hours=4) for g in early):
        return 'preserving game-day credits for the morning price check'
    usage = quota.current_month_usage(status.get('usage'), now)
    if usage.get('remaining') is not None and usage['remaining'] - COST < RESERVE:
        return f"only {usage['remaining']} credits left; keeping the reserve"
    mine = status.get('leagues', {}).get(league, {})
    month = now.astimezone(timezone.utc).strftime('%Y-%m')
    today = local.date()
    monthly_used = int(mine.get('monthCredits') or 0) if mine.get('month') == month else 0
    monthly_left = MONTHLY_LEAGUE_CREDITS - monthly_used - COST
    if month >= '2026-11' and monthly_left < 0:
        return f'{MONTHLY_LEAGUE_CREDITS} monthly game-line credits already used for this league'
    if today.isoformat() >= '2026-11-21':
        # Weekday and early-market pulls may spend only the unreserved part of
        # the same monthly allowance. Earlier weekends also protect later ones.
        featured = today + timedelta(days=(FEATURED_WEEKDAY[league] - today.weekday()) % 7 or 7)
        reserved = 0
        while featured.strftime('%Y-%m') == month:
            reserved += FEATURED_DAY_CREDITS
            featured += timedelta(days=7)
        if monthly_left < reserved:
            return f'keeping {reserved} monthly game-line credits for later {league} weekend slates'
    if mine.get('lastAt') and now - features.when(mine['lastAt']) < MIN_GAP:
        return f"captured {mine['lastAt']}, inside the gap"
    spent_today = sum(int(row.get('count') or 0) * COST for row in (status.get('leagues') or {}).values()
                      if row.get('day') == today.isoformat())
    credit_cap = WEEKEND_CREDITS if today.weekday() in (5, 6) else DAILY_CREDITS
    if spent_today + COST > credit_cap:
        return f'{credit_cap} game-line credits already scheduled today'
    # The NFL loop runs first. It must not spend the final shared weekend call
    # that an evening college slate still needs; the per-league caps alone do
    # not protect that last call.
    college_evening = league == 'NFL' and now.astimezone(ZoneInfo('America/New_York')).hour < 16 and any(
        g.get('league') == 'CFB' and g.get('state') == 'pre'
        and eastern_date(features.when(g['kickoff'])) == today
        and features.when(g['kickoff']).astimezone(ZoneInfo('America/New_York')).hour >= 18
        for g in games)
    next_day = today + timedelta(days=1)
    next_day_college = league == 'NFL' and today.weekday() == 4 and sum(
        1 for g in games
        if g.get('league') == 'CFB' and g.get('state') == 'pre'
        and eastern_date(features.when(g['kickoff'])) == next_day
    ) >= NEXT_DAY_COLLEGE_MIN_GAMES
    if (college_evening or next_day_college) and spent_today + 2 * COST > credit_cap:
        slate = 'next-day CFB slate' if next_day_college else 'evening CFB slate'
        return f'keeping the last shared daily capture for the {slate}'
    cap = DAILY_CAP[league].get(today.weekday(), DEFAULT_CAP) if soon else EARLY_CAP
    cap = min(cap, credit_cap // COST)
    late = any(eastern_date(features.when(g['kickoff'])) == today and
               features.when(g['kickoff']).astimezone(ZoneInfo('America/New_York')).hour >= 18 for g in soon)
    if late and now.astimezone(ZoneInfo('America/New_York')).hour < 16 \
            and mine.get('day') == today.isoformat() and mine.get('count',0) >= cap-1:
        return 'keeping the last daily capture for the evening slate'
    if mine.get('day') == today.isoformat() and mine.get('count', 0) >= cap:
        return f'{cap} captures already today'
    return None


def fetch(sport, key):
    query = urllib.parse.urlencode({'apiKey': key, 'markets': ','.join(MARKETS), 'bookmakers': ','.join(BOOKS),
                                    'oddsFormat': 'american', 'dateFormat': 'iso',
                                    'includeLinks': 'true', 'includeSids': 'true'})
    request = urllib.request.Request(API.format(sport=sport) + '?' + query, headers={'User-Agent': 'keenroudy-sports'})
    return quota.guarded_json(request, COST, reserve=RESERVE)


def capture(slate, now, key, status, fetch=fetch, root=STORE, log=print):
    """Capture every due league; returns the updated status."""
    games = [g for g in slate.get('games', []) if g.get('league') in SPORTS]
    latest = {}
    for path in sorted(root.glob('*.jsonl')):
        for line in boxscores.read_store(path):
            latest[line['gameId']] = line
    status.setdefault('leagues', {})
    for league, sport in SPORTS.items():
        reason = due(league, games, status, now)
        if reason:
            log(f'{league}: skipped ({reason})')
            continue
        try:
            events, headers = fetch(sport, key)
        except Exception as error:   # the key never reaches the log
            log(f'{league}: request failed ({type(error).__name__})')
            continue
        usage = {k.replace('x-requests-', ''): int(v) for k, v in headers.items() if v and str(v).lstrip('-').isdigit()}
        status['usage'] = {**usage, 'at': boxscores.stamp(now)}
        today = eastern_date(now).isoformat()
        mine = status['leagues'].setdefault(league, {})
        month = now.strftime('%Y-%m')
        month_credits = int(mine.get('monthCredits') or 0) if mine.get('month') == month else 0
        mine.update(lastAt=boxscores.stamp(now), day=today, count=(mine.get('count', 0) if mine.get('day') == today else 0) + 1)
        mine.update(month=month, monthCredits=month_credits + COST)
        pairs, unmatched = match(events, [g for g in games if g['league'] == league])
        written = []
        for event, game in pairs:
            books = books_of(event, game['home']['name'], game['away']['name'])
            if not books:
                continue
            record = {'league': league, 'gameId': game['id'], 'eventId': game['id'].split('-', 1)[1],
                      'season': game.get('season'), 'kickoff': game['kickoff'], 'oddsApiId': event.get('id'),
                      'retrievedAt': boxscores.stamp(now), 'source': API.format(sport=sport) + ' (key withheld)',
                      'books': books}
            previous = latest.get(game['id'])
            if previous and previous['books'] == books:
                continue
            record['hash'] = boxscores.content_hash(record)
            written.append(record)
        for season in sorted({r['season'] for r in written}):
            batch = [r for r in written if r['season'] == season]
            boxscores.append(boxscores.room(root, f'{league.lower()}-{season}', boxscores.size(batch)), batch)
        log(f"{league}: {len(pairs)} games matched, {len(written)} changed, {len(unmatched)} not on the slate; "
            f"credits used {usage.get('used')} remaining {usage.get('remaining')}")
        if unmatched:
            log('  not on the slate: ' + '; '.join(unmatched[:6]))
    return status


def main():
    key = os.environ.get('ODDS_API_KEY', '').strip()
    if not key:
        print('No ODDS_API_KEY in the environment; odds capture skipped.')
        return
    problems = boxscores.verify(STORE)
    if problems:
        sys.exit('Refusing to append to an odds store whose recorded lines changed:\n  ' + '\n  '.join(problems))
    STORE.mkdir(parents=True, exist_ok=True)
    status_path = STORE / 'status.json'
    status = json.loads(status_path.read_text(encoding='utf-8')) if status_path.exists() else {}
    slate = json.loads((ROOT / 'site' / 'data' / 'slate.json').read_text(encoding='utf-8'))
    status = capture(slate, datetime.now(timezone.utc), key, status)
    boxscores.write_json(status_path, status)
    boxscores.write_json(STORE / 'ledger.json', boxscores.ledger(STORE))


if __name__ == '__main__':
    main()
