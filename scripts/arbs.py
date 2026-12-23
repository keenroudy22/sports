"""Discord-only pregame arbitrage radar over the desk's already captured prices.

This never places a wager, creates an official play or posts to X. It accepts only exact two-way complements at the
same line, from different books, with recently updated prices. The scheduled desk sends qualifying results only to
Discord; this module only reads stores and performs arithmetic.

Usage:
  python scripts/arbs.py
  python scripts/arbs.py boost +298 50 -195

The boost command explains both an equal-profit hedge and a no-loss free roll. Promo boosts are account-specific and
are not expected to appear in an odds feed, so their offered price and maximum stake must come from the owner.
"""
import argparse
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boxscores

ROOT = Path(__file__).resolve().parents[1]
RECORD_FRESH = timedelta(minutes=15)
QUOTE_FRESH = timedelta(minutes=10)
MIN_ROI = 1.0
REFERENCE_STAKE = 100.0
MARKETS = {'passYds': 'passing yards', 'rushYds': 'rushing yards', 'recYds': 'receiving yards',
           'rec': 'receptions', 'car': 'carries', 'att': 'pass attempts', 'cmp': 'completions'}


def when(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc)
    return datetime.fromisoformat(str(value).replace('Z', '+00:00')).astimezone(timezone.utc)


def decimal(price):
    """American odds to total-return decimal odds."""
    price = int(price)
    if price == 0:
        raise ValueError('American odds cannot be zero')
    return 1 + (price / 100 if price > 0 else 100 / abs(price))


def allocation(first, second, total=REFERENCE_STAKE):
    """Rounded stakes whose returns are as equal as cents allow."""
    d1, d2 = decimal(first), decimal(second)
    implied = 1 / d1 + 1 / d2
    stake1 = round(total * (1 / d1) / implied, 2)
    stake2 = round(total - stake1, 2)
    returned = min(stake1 * d1, stake2 * d2)
    profit = returned - total
    return {'firstStake': stake1, 'secondStake': stake2, 'return': round(returned, 2),
            'profit': round(profit, 2), 'roi': round(100 * profit / total, 2), 'implied': implied}


def boost(primary_price, primary_stake, hedge_price):
    """Two useful hedges for an account-specific boost: equal profit, and break-even downside."""
    primary_stake = float(primary_stake)
    primary_return = primary_stake * decimal(primary_price)
    # Round the hedge upward: ordinary rounding can leave that outcome a fraction of a cent below the stated lock.
    equal_hedge = math.ceil(primary_return / decimal(hedge_price) * 100) / 100
    locked = primary_return - primary_stake - equal_hedge
    hedge_profit_per_dollar = decimal(hedge_price) - 1
    free_roll_hedge = primary_stake / hedge_profit_per_dollar
    free_roll_upside = primary_return - primary_stake - free_roll_hedge
    return {'primaryReturn': round(primary_return, 2), 'equalHedge': round(equal_hedge, 2),
            'lockedProfit': round(locked, 2), 'lockedRoi': round(100 * locked / (primary_stake + equal_hedge), 2),
            'freeRollHedge': round(free_roll_hedge, 2), 'freeRollDownside': 0.0,
            'freeRollUpside': round(free_roll_upside, 2)}


def fresh(value, now, limit):
    try:
        age = now - when(value)
        return -timedelta(minutes=1) <= age <= limit
    except (TypeError, ValueError):
        return False


def quote(book, entry, side, price, now):
    if not isinstance(price, (int, float)) or not fresh(entry.get('updatedAt'), now, QUOTE_FRESH):
        return None
    return {'bookKey': book, 'book': entry.get('title') or book, 'side': side, 'price': int(price),
            'updatedAt': entry['updatedAt']}


def opportunity(kind, game_id, label, line, first, second, retrieved, minimum=MIN_ROI):
    if not first or not second or first['bookKey'] == second['bookKey']:
        return None
    split = allocation(first['price'], second['price'])
    if split['roi'] < minimum:
        return None
    return {'kind': kind, 'gameId': game_id, 'label': label, 'line': line, 'first': first, 'second': second,
            'retrievedAt': retrieved, **split}


def best_pair(kind, game_id, label, line, firsts, seconds, retrieved, minimum):
    found = [hit for a in firsts for b in seconds
             if (hit := opportunity(kind, game_id, label, line, a, b, retrieved, minimum))]
    return max(found, key=lambda h: h['roi'], default=None)


def game_arbs(record, now, name=None, minimum=MIN_ROI):
    """Exact-line totals and spreads. Middles are intentionally excluded: both sides must be complementary."""
    if not fresh(record.get('retrievedAt'), now, RECORD_FRESH) or when(record['kickoff']) <= now:
        return []
    books, hits = record.get('books') or {}, []
    total_lines = sorted({b['total']['line'] for b in books.values() if b.get('total')})
    for line in total_lines:
        overs, unders = [], []
        for key, book in books.items():
            total = book.get('total') or {}
            if total.get('line') != line:
                continue
            if q := quote(key, book, f'over {line:g}', total.get('over'), now): overs.append(q)
            if q := quote(key, book, f'under {line:g}', total.get('under'), now): unders.append(q)
        if hit := best_pair('game total', record['gameId'], f'{name or record["gameId"]} total', line,
                            overs, unders, record['retrievedAt'], minimum):
            hits.append(hit)
    spread_lines = sorted({b['spread']['home'] for b in books.values() if b.get('spread')})
    for line in spread_lines:
        homes, aways = [], []
        for key, book in books.items():
            spread = book.get('spread') or {}
            if spread.get('home') != line:
                continue
            if q := quote(key, book, f'home {line:+g}', spread.get('homePrice'), now): homes.append(q)
            if q := quote(key, book, f'away {-line:+g}', spread.get('awayPrice'), now): aways.append(q)
        if hit := best_pair('game spread', record['gameId'], f'{name or record["gameId"]} spread', line,
                            homes, aways, record['retrievedAt'], minimum):
            hits.append(hit)
    return hits


def prop_arbs(record, now, name=None, minimum=MIN_ROI):
    """Player over/under pairs at the identical half-point line and market."""
    if not fresh(record.get('retrievedAt'), now, RECORD_FRESH) or when(record['kickoff']) <= now:
        return []
    groups = {}
    for key, book in (record.get('books') or {}).items():
        for market, players in ((book.get('markets') or {}).items()):
            for player, row in players.items():
                line = row.get('line')
                if not isinstance(line, (int, float)) or float(line) % 1 != .5:
                    continue
                group = groups.setdefault((market, player, line), {'over': [], 'under': []})
                for side in ('over', 'under'):
                    if q := quote(key, book, f'{side} {line:g}', row.get(side), now):
                        group[side].append(q)
    hits = []
    for (market, player, line), sides in groups.items():
        label = f'{player} {MARKETS.get(market, market)}'
        if name:
            label += f' ({name})'
        if hit := best_pair('player prop', record['gameId'], label, line, sides['over'], sides['under'],
                            record['retrievedAt'], minimum):
            hits.append(hit)
    return hits


# Owner, Dec 22, after Adjatay Dabbs sat at 58.5 at FanDuel and 69.5 at DraftKings: "Whenever you see arbs let me
# know." That gap was a middle, not an arb: over the low number, under the high one, and both win in between.
COUNT_MARKETS = {'rec', 'car', 'att', 'cmp'}
MIDDLE_WORST_PRICE = -130    # both sides no worse than this, so a miss costs little
MIDDLE_YARDS_SHARE = 0.06    # a yards window at least 6% of the line (about 4 yards on a 65.5)
MIDDLE_YARDS_MIN = 4


def middle_window_ok(market, low, high):
    window = high - low
    if market in COUNT_MARKETS:
        return window >= 1
    return window >= max(MIDDLE_YARDS_MIN, MIDDLE_YARDS_SHARE * low)


def prop_middles(record, now, name=None, books=('draftkings', 'fanduel'), worst=MIDDLE_WORST_PRICE, any_window=False):
    """FanDuel/DraftKings player lines far enough apart that over the low one and under the high one both win in
    between. Never a guaranteed profit: outside the window one side loses. Equal $100 stakes on each side."""
    if not fresh(record.get('retrievedAt'), now, RECORD_FRESH) or when(record['kickoff']) <= now:
        return []
    rows = {}
    for key, book in (record.get('books') or {}).items():
        if key not in books:
            continue
        for market, players in (book.get('markets') or {}).items():
            for player, row in players.items():
                line = row.get('line')
                if isinstance(line, (int, float)) and float(line) % 1 == .5:
                    rows.setdefault((market, player), []).append((key, book, float(line), row))
    hits = []
    for (market, player), quotes in rows.items():
        for low_key, low_book, low, low_row in quotes:
            for high_key, high_book, high, high_row in quotes:
                if low_key == high_key or high <= low or not (any_window or middle_window_ok(market, low, high)):
                    continue
                over = middle_quote(low_key, low_book, 'over', low, low_row, record, now)
                under = middle_quote(high_key, high_book, 'under', high, high_row, record, now)
                if not over or not under:
                    continue
                prices = [q['price'] for q in (over, under) if q['price'] is not None]
                # The DraftKings feed often carries only the over; never both prices missing, never an invented one.
                if not prices or len(prices) < 2 and over['price'] is None or worst is not None and min(prices) < worst:
                    continue
                wins = [100 * (decimal(p) - 1) for p in prices]
                label = f'{player} {MARKETS.get(market, market)}' + (f' ({name})' if name else '')
                hits.append({'kind': 'middle', 'gameId': record['gameId'], 'label': label, 'market': market,
                             'low': low, 'high': high, 'first': over, 'second': under,
                             'retrievedAt': record['retrievedAt'],
                             'bothWin': round(sum(wins), 2) if len(wins) == 2 else None,
                             'worstMiss': round(min(wins) - 100, 2) if len(wins) == 2 else None})
    return hits


def middle_quote(key, book, side, line, row, record, now):
    """A side of a middle. A book entry without its own update time takes the capture's (already fresh) time.
    A missing price stays None, and the alert says to check it in the app."""
    own = row.get('updatedAt') or book.get('updatedAt')    # the quote's own time first, then the book's
    updated = own or record.get('retrievedAt')
    if not fresh(updated, now, QUOTE_FRESH if own else RECORD_FRESH):
        return None
    price = row.get(side)
    return {'bookKey': key, 'book': book.get('title') or BOOK_NAMES.get(key, key), 'side': f'{side} {line:g}',
            'price': int(price) if isinstance(price, (int, float)) else None, 'updatedAt': updated}


BOOK_NAMES = {'draftkings': 'DraftKings', 'fanduel': 'FanDuel'}


def scan_middles(root=ROOT, now=None, **limits):
    now = now or datetime.now(timezone.utc)
    names, hits = game_names(root), []
    for row in latest_records(Path(root) / 'data' / 'prop-odds').values():
        hits += prop_middles(row, now, names.get(row['gameId']), **limits)
    # Fully priced middles first, then the widest window.
    return sorted(hits, key=lambda h: (h['bothWin'] is None, -(h['high'] - h['low'])))


def no_loss_middles(root, now):
    """Pairs across two different lines that lock a profit wherever the player lands, best first. The stakes are
    split so either side returns the same, so neither the middle's price cap nor its window size applies."""
    hits = []
    for hit in scan_middles(root, now, worst=None, any_window=True):
        if hit['first']['price'] is None or hit['second']['price'] is None:
            continue
        split = allocation(hit['first']['price'], hit['second']['price'])
        # The promise in the alert is never rounded up: judge the real return, then drop any part of a cent.
        locked = min(split['firstStake'] * decimal(hit['first']['price']),
                     split['secondStake'] * decimal(hit['second']['price'])) - split['firstStake'] - split['secondStake']
        if 100 * locked / REFERENCE_STAKE >= MIN_ROI:
            hits.append({**hit, **split, 'profit': math.floor(locked * 100 + 1e-6) / 100})
    return sorted(hits, key=lambda hit: -hit['roi'])


def no_loss_message(hit):
    low, high = hit['low'], hit['high']
    return (f"⚡ KOOK'N ARB: MOVE FAST\n{hit['label']}\n"
            f"Over {low:g} {hit['first']['price']:+d} at {hit['first']['book']} · ${hit['firstStake']:.2f}\n"
            f"Under {high:g} {hit['second']['price']:+d} at {hit['second']['book']} · ${hit['secondStake']:.2f}\n"
            f"Up at least ${hit['profit']:.2f} either way, more if he lands between {low:g} and {high:g}.\n"
            "Place both or neither. Valid only at these numbers or better. Check both apps and each book's void rules "
            "first. Not an official Kook'n play.")


def middle_message(hit):
    low, high = hit['low'], hit['high']
    first, last = int(low + .5), int(high - .5)
    between = f'{first}' if first == last else f'{first} to {last}'
    def price(q):
        return f"{q['price']:+d}" if q['price'] is not None else '(price not in our feed: check the app)'
    if hit['bothWin'] is not None:
        payoff = (f"Lands {between}: both win, about +${hit['bothWin']:.0f}. Outside that, usually one wins and "
                  f"one loses, about {'-' if hit['worstMiss'] < 0 else '+'}${abs(hit['worstMiss']):.0f} net.")
    else:
        payoff = (f"Lands {between}: both win. Outside that, usually one wins and one loses. "
                  f"Skip it if the missing price is worse than {MIDDLE_WORST_PRICE}.")
    locked = hit['worstMiss'] is not None and hit['worstMiss'] >= 0
    head = ("⚡ KOOK'N ARB + MIDDLE — no loss at these prices, MOVE FAST" if locked else "🎯 KOOK'N MIDDLE — not an arb")
    return (f"{head}\n{hit['label']}\n"
            f"Over {low:g} {price(hit['first'])} at {hit['first']['book']} · $100\n"
            f"Under {high:g} {price(hit['second'])} at {hit['second']['book']} · $100\n"
            f"{payoff}\n"
            "Valid only at these numbers or better. Check both apps and each book's void rules first. "
            "Not an official Kook'n play.")


def latest_records(folder):
    latest = {}
    for path in sorted(Path(folder).glob('*.jsonl')):
        for row in boxscores.read_store(path):
            latest[row['gameId']] = row
    return latest


def game_names(root=ROOT):
    try:
        slate = json.loads((Path(root) / 'site' / 'data' / 'slate.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {g['id']: f"{g['away']['name']} at {g['home']['name']}" for g in slate.get('games', [])}


def scan(root=ROOT, now=None, minimum=None, allowed=None):
    now = now or datetime.now(timezone.utc)
    try:
        minimum = float(os.environ.get('KEENROUDY_ARB_MIN_ROI', MIN_ROI)) if minimum is None else float(minimum)
    except (TypeError, ValueError):
        minimum = MIN_ROI
    if allowed is None:
        setting = os.environ.get('KEENROUDY_ARB_BOOKS', '').strip()
        allowed = {b.strip().lower() for b in setting.split(',') if b.strip()} or None
    names, hits = game_names(root), []
    for row in latest_records(Path(root) / 'data' / 'odds').values():
        hits += game_arbs(row, now, names.get(row['gameId']), minimum)
    for row in latest_records(Path(root) / 'data' / 'prop-odds').values():
        hits += prop_arbs(row, now, names.get(row['gameId']), minimum)
    if allowed:
        hits = [h for h in hits if h['first']['bookKey'].lower() in allowed and h['second']['bookKey'].lower() in allowed]
    return sorted(hits, key=lambda h: -h['roi'])


def alert_id(hit):
    """A stable identity keeps the same market/books from spamming Discord as prices are recaptured."""
    sides = sorted(((hit['first']['bookKey'], hit['first']['side']),
                    (hit['second']['bookKey'], hit['second']['side'])))
    return '|'.join(map(str, (hit['gameId'], hit['kind'], hit['label'], hit['line'], sides)))


def fd_dk(hit):
    """True when the two sides sit at DraftKings and FanDuel, the owner's two books (owner, Dec 16)."""
    books = {str((hit.get(side) or {}).get('bookKey') or (hit.get(side) or {}).get('book') or '').lower().replace(' ', '')
             for side in ('first', 'second')}
    return books == {'draftkings', 'fanduel'}


def message(hit):
    return (f"⚡ KOOK'N ARB RADAR — MOVE FAST\n{hit['label']}\n"
            f"{hit['first']['side']} {hit['first']['price']:+d} at {hit['first']['book']} · ${hit['firstStake']:.2f}\n"
            f"{hit['second']['side']} {hit['second']['price']:+d} at {hit['second']['book']} · ${hit['secondStake']:.2f}\n"
            f"$100.00 in → at least ${hit['return']:.2f} · ${hit['profit']:.2f} ({hit['roi']:.2f}%)\n"
            "VALID ONLY if both listed odds are still available or better. Prices can disappear in seconds. "
            "Verify the same event, market, line, limits and settlement rules in both apps, and make sure both "
            "bets are accepted before either price moves. Not an official Kook'n play.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command')
    boost_parser = sub.add_parser('boost')
    boost_parser.add_argument('primary_price', type=int)
    boost_parser.add_argument('primary_stake', type=float)
    boost_parser.add_argument('hedge_price', type=int)
    args = parser.parse_args(argv)
    if args.command == 'boost':
        print(json.dumps(boost(args.primary_price, args.primary_stake, args.hedge_price), indent=2))
        return 0
    hits = scan()
    if not hits:
        print('No fresh exact-line arbitrage in the captured prices.')
    for hit in hits:
        print(message(hit), end='\n\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
