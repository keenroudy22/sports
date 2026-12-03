"""Today's Menu: the daily morning hub post on X (owner, Nov 29).

Modeled on the hub posts the owner shared: yesterday's straight record from the
same rows the morning recap counts, today's slate, and a quote of yesterday's
best win so new followers see a receipt first. It never names a play that has
not posted, invents a record or promises a category. X only; it follows the
morning recap through the ordinary results-first hold.
"""
from datetime import date, datetime, timedelta, timezone

import gates
import post_windows
from sports_refresh import eastern_date

FROM = date(2026, 11, 30)
# The Nov 30 and Dec 1 menus got 35 and 39 views against 140 or more for a play, and they told readers when plays
# were coming. Plays and the evening card carry the day; running() below still feeds the evening card.
UNTIL = date(2026, 12, 4)
DUE = (9, 50)             # Eastern: after the morning recap; the day's own wait is added to this
SPREAD = 55               # minutes, so it never lands at the same time two days running
LATEST = (14, 0)          # never after 2 PM Eastern
PREFIX = 'menu:'
LEAGUE_WORDS = {'NFL': ('NFL game', 'NFL games'), 'CFB': ('college football game', 'college football games'),
                'NBA': ('NBA game', 'NBA games')}
STANDALONE = {0: 'MNF', 3: 'TNF'}


def at(day, hm):
    return datetime(day.year, day.month, day.day, hm[0], hm[1], tzinfo=gates.EASTERN).astimezone(timezone.utc)


def slate(games, day):
    """{league: [kickoffs]} for today's supported games that have not started."""
    out = {}
    for game in games.values():
        league = game.get('league')
        if league not in LEAGUE_WORDS or game.get('state') not in (None, 'pre', 'scheduled'):
            continue
        try:
            kickoff = gates.when(game['kickoff'])
        except (KeyError, TypeError, ValueError):
            continue
        if eastern_date(kickoff) == day:
            out.setdefault(league, []).append(kickoff)
    return out


def slate_line(today, day):
    parts = []
    for league in ('NFL', 'CFB', 'NBA'):
        starts = today.get(league)
        if not starts:
            continue
        if league == 'NFL' and len(starts) == 1 and day.weekday() in STANDALONE:
            parts.append(STANDALONE[day.weekday()])
            continue
        one, many = LEAGUE_WORDS[league]
        parts.append(f"{len(starts)} {one if len(starts) == 1 else many}")
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]


def yesterday(first, latest, games, log_book, now):
    """(summary, best_win_link) for yesterday's settled straights, from the recap's own rows."""
    import pick_card
    import receipts
    import record_scope
    import x_post
    day = eastern_date(now) - timedelta(days=1)
    released = receipts.released_first(first, log_book, games)
    ids = receipts.counted(released, latest)
    rows = receipts.plays_between(released, latest, games, ids, day, day)
    rows += receipts.nba_daily_rows(day, now, log_book) + receipts.cbb_daily_rows(day, now, log_book)
    rows = receipts.daily_scope(day, rows)
    straight = [r for r in rows if pick_card.play_kind(r) not in ('parlay', 'ladder') and record_scope.is_headline(r)]
    if not straight or not receipts.settled(straight):
        return None, None
    summary = x_post.summarize(straight)
    links = {e.get('id'): e.get('link') for e in log_book.get('posts', [])
             if e.get('link') and e.get('sentAt') and not e.get('cancelledAt') and not e.get('deletedAt')}
    wins = [r for r in straight if r.get('result') == 'win' and links.get(r['id'])]
    best = max(wins, key=lambda r: (x_post.units_for(r) or 0, r['id']), default=None)
    return summary, links.get(best['id']) if best else None


def running(first, latest, games, log_book, now):
    """The dated running record through yesterday, exactly as yesterday's recap printed it."""
    import receipts
    released = receipts.released_first(first, log_book, games)
    return receipts.running_record(eastern_date(now) - timedelta(days=1), released, latest, games,
                                   receipts.counted(released, latest), now, log_book)


def text(day, today, summary, link, running=None):
    import receipts
    lines = [f"🍳 Today's Menu · {day:%a %b} {day.day}", '']
    if summary:
        record = receipts.record_text(summary)
        mark = ' SWEEP 🔥' if summary['win'] >= 2 and not summary['loss'] and not summary['push'] else (
            ' ✅' if summary['units'] > 0 else '')
        lines.append(f"Yesterday: {record} on straights ({summary['units']:+.2f}u){mark}")
    if running:
        lines.append(receipts.running_line(running))
    lines.append(f"On the stove: {slate_line(today, day)}")
    lines += ['', 'Plays drop before every game. Turn on notifications 🔔']
    if link:
        lines += ['', f"Yesterday's best 👇 {link}"]
    lines += ['', '21+ only']
    return '\n'.join(lines)


def post(first, latest, games, log_book, now, nba_games=None):
    """The day's menu as a house post, or None."""
    day = eastern_date(now)
    if not FROM <= day < UNTIL:
        return None
    key = f'{PREFIX}{day.isoformat()}'
    if any(e.get('id') == key and not e.get('cancelledAt') and not e.get('deletedAt')
           for e in log_book.get('posts', [])):
        return None
    if nba_games is None:
        import build_site
        import prop_ticket_review
        nba_games = prop_ticket_review.nba_fixtures(build_site.ROOT)
    today = slate({**games, **nba_games}, day)
    if not today:
        return None
    first_start = min(start for starts in today.values() for start in starts)
    stale = min(at(day, LATEST), first_start - timedelta(minutes=15))
    if stale <= now:
        return None
    summary, link = yesterday(first, latest, games, log_book, now)
    return {'key': key, 'kind': 'menu', 'card': None,
            'text': text(day, today, summary, link, running(first, latest, games, log_book, now)),
            'due': at(day, DUE) + post_windows.uneven(key, SPREAD), 'stale': stale, 'title': "Today's Menu", 'label': 'MENU'}
