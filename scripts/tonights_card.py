"""Tonight's card: one evening X post listing the day's posted straights still to start (owner, Dec 2).

The morning recap goes out when few people are on X; sampled posts after lunch reach several times as many. This
post puts the running record in front of them next to the plays it is about. It only repeats straights already
delivered to X or Discord, at their original prices, and never adds, moves or promises a play. X only.
"""
from datetime import date, datetime, timedelta, timezone

import gates
import one_swipe
from sports_refresh import eastern_date

FROM = date(2026, 12, 2)
OPENS = (17, 0)           # Eastern: planned only once the afternoon's plays are out
DUE = (17, 45)
LEAD = timedelta(minutes=10)      # gone this long before the first listed start
PREFIX = 'tonight:'
MINIMUM = 3
SWIPE = 'Swipe for why I like them 👉'
SHORT = (('rebounds', 'reb'), ('assists', 'ast'), ('points', 'pts'), ('receiving yards', 'rec yds'),
         ('rushing yards', 'rush yds'), ('passing yards', 'pass yds'), ('receptions', 'catches'))


def at(day, hm):
    return datetime(day.year, day.month, day.day, hm[0], hm[1], tzinfo=gates.EASTERN).astimezone(timezone.utc)


def start(row, games):
    """The first start of a play's own game, or None when the stores do not know it."""
    starts = [gates.when(games[g]['kickoff']) for g in row.get('gameIds') or [] if g in games]
    if not starts and row.get('kickoff'):
        starts = [gates.when(row['kickoff'])]
    return min(starts, default=None)


def plays(first, latest, games, log_book, now):
    """[(start, row)] for today's delivered straights that have not started, in start order."""
    import receipts
    day = eastern_date(now)
    sent = {e.get('id') for e in log_book.get('posts', []) if not e.get('cancelledAt') and not e.get('deletedAt')
            and (e.get('sentAt') or (e.get('discord') or {}).get('state') == 'sent')}
    released = receipts.released_first(first, log_book, games)
    rows = receipts.plays_between(released, latest, games, receipts.counted(released, latest), day, day)
    rows += receipts.nba_daily_rows(day, now, log_book) + receipts.cbb_daily_rows(day, now, log_book)
    out = []
    for row in receipts.daily_scope(day, rows):
        begins = start(row, games)
        if (row['id'] not in sent or row.get('result') or row.get('entryNote')
                or (row.get('status') or 'active') != 'active' or not isinstance(row.get('odds'), (int, float))
                or not begins or begins - LEAD <= now):
            continue
        out.append((begins, row))
    return sorted(out, key=lambda pair: (pair[0], pair[1]['id']))


def line(row, games, words=0, book=True):
    """One play as posted. ``words`` 1 shortens the stat, 2 also writes o4.5 / u4.5."""
    import daily_potd
    import receipts
    from research_posts import book_short
    name = receipts.label(row, games).replace(' OVER ', ' over ').replace(' UNDER ', ' under ')
    if words:
        for long, brief in SHORT:
            name = name.replace(long, brief)
    if words > 1:
        name = name.replace(' over ', ' o').replace(' under ', ' u')
    price = f"{row['odds']:+g}" + (f" {book_short(row.get('book'))}" if book else '')
    return f"{'⭐ ' if daily_potd.designation(row) else ''}{name} ({price})"


def text(day, rows, games, running=None, name="Tonight's", swipe=False):
    """Every play with its price and book, or None: the post never trims a play to fit."""
    import receipts
    import x_post
    books = {x_post.public_book(row.get('book')) for row in rows}
    one = len(books) == 1
    head = f"{name} card 🍳 {day:%a %b} {day.day}" + (f' · {books.pop()}' if one else '')
    record = [receipts.running_line(running), ''] if running else []
    ask = [SWIPE, ''] if swipe else []
    # The record and the ask to swipe go before a play does.
    for words, tail in [(n, ask + record) for n in (0, 1, 2)] + ([(n, ask) for n in (0, 1, 2)] if swipe else []):
        body = '\n'.join([head, '', *(line(row, games, words, not one) for row in rows), '', *tail, '21+ only'])
        if x_post.tweet_length(body) <= x_post.LIMIT:
            tags = one_swipe.tags(rows) if day >= one_swipe.FROM else ''
            tagged = body.replace('\n21+ only', f'\n{tags}\n\n21+ only')
            return tagged if tags and x_post.tweet_length(tagged) <= x_post.LIMIT else body
    return None


def post(first, latest, games, log_book, now):
    """The evening post, or None before 5 PM, on a light card or once the games are about to start."""
    import todays_menu
    day = eastern_date(now)
    key = f'{PREFIX}{day.isoformat()}'
    import play_rail
    if day >= one_swipe.ALONE:                     # every straight has its own post, so a card would repeat them
        return None
    rail = play_rail.saved(day)
    if not rail and day >= one_swipe.FROM:         # the swipe replaced the plain evening list
        return None
    when = gates.when(rail['due']) if rail else at(day, DUE)
    if day < FROM or now < (when - play_rail.BEFORE if rail else at(day, OPENS)) or any(
            e.get('id') == key and not e.get('cancelledAt') and not e.get('deletedAt')
            for e in log_book.get('posts', [])):
        return None
    ready = plays(first, latest, games, log_book, now)
    due = max(when, now + timedelta(minutes=2))
    ready = [(begins, row) for begins, row in ready if begins - LEAD > due]
    if rail and day >= one_swipe.FROM:             # a play without a slip posts by itself, so it is not listed here too
        slips = {card['data']['id'] for card in rail['cards']}
        ready = [(begins, row) for begins, row in ready if row['id'] in slips]
    if len(ready) < (play_rail.FEWEST if rail else MINIMUM):
        return None
    listed = {row['id'] for _, row in ready}
    swipe = bool(rail) and all(card['data']['id'] in listed for card in rail['cards'])
    name = "Tonight's" if due.astimezone(gates.EASTERN).hour >= 16 else "Today's"
    body = text(day, [row for _, row in ready], games, todays_menu.running(first, latest, games, log_book, now), name, swipe)
    if not body:
        return None
    return {'key': key, 'kind': 'menu', 'card': None, 'text': body, 'due': due,
            'stale': ready[0][0] - LEAD, 'title': "Tonight's card", 'label': 'TONIGHT'}
