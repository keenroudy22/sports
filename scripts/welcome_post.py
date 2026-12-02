"""The welcome post the owner pins on X (owner, Dec 2): what Kook'n posts, the dated record, and the Discord link.

One post per listed day, after the morning recap. Add a date here to refresh it; the owner pins it by hand. X only.
"""
from datetime import date, datetime, timedelta, timezone

import gates
from sports_refresh import eastern_date

DAYS = (date(2026, 12, 2),)
DUE, GONE = (9, 0), (17, 0)       # Eastern
PREFIX = 'welcome:'
INVITE = 'discord.gg/ZnjubjsBPM'


def at(day, hm):
    return datetime(day.year, day.month, day.day, *hm, tzinfo=gates.EASTERN).astimezone(timezone.utc)


def text(running):
    """The record is yesterday's running line, printed the same whether it is up or down."""
    return '\n'.join([
        '🍳 Welcome to the kitchen. Free plays every day.', '',
        f"Straights since {running['since']}: {running['record']} ({running['units']:+.2f}u)", '',
        "👨‍🍳 Chef's Pick", '🎯 Up to 5 straights', '🎲 Daily Double', '🎰 Fun parlays', '🏈 Weekend lottos', '',
        'Recap every morning, wins and losses.', '',
        'Discord gets plays first 👇', INVITE, '', '21+ only'])


def post(first, latest, games, log_book, now):
    import todays_menu
    day = eastern_date(now)
    key = f'{PREFIX}{day.isoformat()}'
    if day not in DAYS or now >= at(day, GONE) or any(
            e.get('id') == key and not e.get('cancelledAt') and not e.get('deletedAt')
            for e in log_book.get('posts', [])):
        return None
    running = todays_menu.running(first, latest, games, log_book, now)
    if not running:
        return None
    return {'key': key, 'kind': 'menu', 'card': None, 'text': text(running),
            'due': max(at(day, DUE), now + timedelta(minutes=2)), 'stale': at(day, GONE),
            'title': 'Welcome', 'label': 'WELCOME'}
