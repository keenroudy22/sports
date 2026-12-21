"""Monday's receipt for the market: did the price move our way after we posted? (owner, Dec 1)

The owner approved a weekly post built on the closing-price tracker (closing_line.py): last week's posted
straights, how many the market moved toward after we posted, how many it moved against and how many held,
with the week's record and the single biggest move our way named so people searching that player find it.
Beating the closing price is the earliest honest sign of a real edge, and nobody the owner follows shows it.
Every number comes from stored captures and the public record; a quiet week still posts, misses and all.
"""
from datetime import date, timedelta

import gates
from sports_refresh import eastern_date

FROM = date(2026, 12, 7)            # the first Monday after the owner's yes
DUE, LATEST = (10, 45), (18, 0)     # Eastern: after the recap and Today's Menu, before the Prep List
UNTIL = date(2026, 12, 22)          # stopped: 34 and 49 views (owner's plan, Dec 21); closing_line.py still tracks it
PREFIX = 'close:'
MIN_PLAYS = 5
STAT_WORDS = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'rec': 'catches', 'recYds': 'receiving yards',
              'rushYds': 'rushing yards', 'passYds': 'passing yards', 'car': 'carries', 'att': 'pass attempts',
              'cmp': 'completions'}


def at(day, hm):
    from every_game import at as every_at
    return every_at(day, hm)


def week_of(day):
    """The Monday-to-Sunday week before ``day`` (a Monday)."""
    start = day - timedelta(days=day.weekday() + 7)
    return start, start + timedelta(days=6)


def odds(value):
    return f'{int(value):+d}'


def best_move(rows):
    """The posted play the market moved furthest our way: a line first, then a price."""
    lines = [r for r in rows if r['close']['kind'] == 'line' and r['close']['beat'] is True]
    if lines:
        return max(lines, key=lambda r: (r['close']['lineMove'], r['player'] or ''))
    prices = [r for r in rows if r['close']['kind'] == 'price' and r['close']['beat'] is True]
    return max(prices, key=lambda r: (r['close']['movePoints'], r['player'] or '')) if prices else None


def best_text(row):
    side, stat = row['side'], STAT_WORDS.get(row['market'], row['market'])
    played = f"{row['player']} {side} {row['line']:g} {stat}"
    if row['close']['kind'] == 'line':
        return f"{played} closed at {row['close']['closeLine']:g}"
    return f"{played} {odds(row['odds'])} closed {odds(row['close']['closeOdds'])}"


def text(rows, start, end):
    """The post, or None when the week has too few posted plays with a closing price."""
    from x_post import LIMIT, tweet_length
    priced = [r for r in rows if r.get('close')]
    if len(priced) < MIN_PLAYS:
        return None
    toward = sum(1 for r in priced if r['close']['beat'] is True)
    against = sum(1 for r in priced if r['close']['beat'] is False)
    held = len(priced) - toward - against
    wins = sum(1 for r in priced if r.get('result') == 'win')
    losses = sum(1 for r in priced if r.get('result') == 'loss')
    span = f"{start:%b} {start.day}-{end.day}" if start.month == end.month else f"{start:%b} {start.day}-{end:%b} {end.day}"
    lines = [f'🧾 Did the market agree with us? {span}', '',
             f'{len(priced)} posted plays vs. the last price before each game:',
             f'✅ Moved our way: {toward}', f'❌ Moved against us: {against}', f'➖ Held: {held}',
             f'Record: {wins}-{losses}']
    best = best_move(priced)
    tail = ['', 'Beating the closing price is the first sign of a real edge. We show it every week, win or lose.', '', '21+ only']
    short = ['', 'We show this every week, win or lose.', '', '21+ only']
    named = [f'Best: {best_text(best)}'] if best else []   # a name people search beats the explainer line
    for extra, ending in (named, tail), (named, short), ([], tail), ([], short):
        body = '\n'.join(lines + extra + ending)
        if tweet_length(body) <= LIMIT:
            return body
    return None


def rows_for(now, start, end):
    import closing_line
    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    return [r for r in closing_line.nba_rows(stamp) + closing_line.football_rows(stamp)
            if start.isoformat() <= r['day'] <= end.isoformat()]


def post(log_book, now, rows=None):
    """Monday's market receipt as an X house post, or None."""
    day = eastern_date(now)
    if not FROM <= day < UNTIL or day.weekday() != 0 or now >= at(day, LATEST):
        return None
    start, end = week_of(day)
    key = f'{PREFIX}{start.isoformat()}'
    if any(e.get('id') == key and not e.get('cancelledAt') and not e.get('deletedAt') for e in log_book.get('posts', [])):
        return None
    body = text(rows if rows is not None else rows_for(now, start, end), start, end)
    if not body:
        return None
    return {'key': key, 'kind': 'list', 'card': None, 'text': body,
            'due': max(at(day, DUE), now + timedelta(minutes=10)), 'stale': at(day, LATEST),
            'title': 'Market receipt', 'label': 'LIST'}
