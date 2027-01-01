"""One swipe a day for the straights on X (owner, Dec 21: "We just do the one post of swipes for all straights for that
day. Chefs pick could be its own.").

The site and Discord still get every play the moment it is ready. On X the Chef's Pick posts by itself, and the others
wait for the day's card (play_rail.py). A play posts by itself after all when the card cannot carry it: no slips saved by
12:30 PM Eastern, its game is close, its saved quote is about to run out, it came in after the card went out, or the card
failed. Nothing is ever left off X. (Dec 22: Mbadinga waited for a card that never came; by 12:30 his two-hour quote had
run out and FanDuel had moved the line, so X refused him. A play with no slip now goes alone before its quote runs out.)"""
from datetime import date, datetime, timedelta

import gates
from sports_refresh import eastern_date

FROM = date(2026, 12, 22)
# Owner, Jan 1: "you need to post more straights and parlays on x". In December a straight alone drew about 300 views, a
# recap about 80, and plays held for the card missed X when their quote ran out. From here every straight posts alone.
ALONE = date(2027, 1, 1)
CUT = (12, 30)                       # Eastern: no slips saved by now, so every play goes out alone
ROOM = timedelta(minutes=75)         # before kickoff, for a play with no slip
SLACK = timedelta(minutes=30)        # after the card was due, for a play with one
QUOTE_ROOM = timedelta(minutes=25)   # before a play's saved quote runs out, for a play with no slip
KINDS = ('play', 'nba-trial', 'cbb-pick')


def alone(play):
    """Plays that never wait: the Chef's Pick and every ticket."""
    import daily_potd
    return bool(play.get('legs') or play.get('parlayType') or play.get('dailyChef') is True or play.get('chef') is True
                or play.get('lane') in ('chef_pick', 'hot_plate') or daily_potd.designation(play))


def state(play, kickoff, log_book, now, root=None):
    """'carried' (X has the day's card with it), 'waits' (the card can still carry it) or None (post it by itself)."""
    import play_rail
    day = eastern_date(kickoff)
    if day < FROM or day >= ALONE or eastern_date(now) != day or alone(play):
        return None
    rail = play_rail.saved(day, root or play_rail.ROOT)
    on = bool(rail) and any(card['data'].get('id') == play.get('id') for card in rail['cards'])
    card = next((e for e in reversed(log_book.get('posts', [])) if e.get('id') == f'tonight:{day}'
                 and not e.get('cancelledAt') and not e.get('deletedAt')), None)
    if card:
        if not on or card.get('error'):
            return None
        if card.get('sentAt'):           # sent without its slips: its plays still need a post
            return 'carried' if card.get('swipeImages') else None
        late = min(gates.when(card.get('dueAt') or rail['due']) + SLACK, kickoff - timedelta(minutes=30))
        return 'waits' if now < late else None
    if on:
        return 'waits' if now < min(gates.when(rail['due']) + SLACK, kickoff - timedelta(minutes=30)) else None
    cut = datetime(day.year, day.month, day.day, *CUT, tzinfo=gates.EASTERN)
    limit = min(cut, kickoff - ROOM)
    if play.get('expiresAt'):
        limit = min(limit, gates.when(play['expiresAt']) - QUOTE_ROOM)
    return 'waits' if now < limit else None


def quiet(entry, log_book, now):
    """Is this logged play off X on purpose? For the health check and the backup poster."""
    if entry.get('kind') not in tuple(f'buffer:{k}' for k in KINDS) or entry.get('bufferPostId') or entry.get('sentAt'):
        return False
    if not entry.get('dueAt') or eastern_date(gates.when(entry['dueAt'])) < FROM:
        return False
    row, kickoff = known(entry['id'])
    return bool(row and state(row, kickoff, log_book, now))


def known(key):
    """(play, kickoff) from the public stores, or (None, None)."""
    import cbb_picks
    import nba_trial_runtime
    for row in [*nba_trial_runtime.public_rows(), *cbb_picks.public_rows()]:
        if row.get('id') == key:
            return row, gates.when(row.get('kickoff') or row['game']['kickoff'])
    ctx = gates.Stores().as_of(datetime.now(gates.EASTERN))
    row = ctx.first.get(key)
    starts = [gates.when(ctx.games[g]['kickoff']) for g in (row or {}).get('gameIds') or [] if g in ctx.games]
    return (dict(row, **ctx.latest.get(key, {})), min(starts)) if starts else (None, None)


def tags(rows):
    """#NBA #NFL, for the leagues on the card."""
    leagues = {row.get('league') or ('NBA' if str(row.get('id')).startswith('NBA-') else '') for row in rows}
    return ' '.join(f'#{name}' for name in ('NFL', 'NBA', 'CFB') if name in leagues)
