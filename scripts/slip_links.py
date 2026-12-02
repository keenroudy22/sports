"""One-tap sportsbook links for plays posted in Discord (owner, Dec 2: "tag gambly on the plays so it has links?").

GamblyBot only answers people, so the link is built here instead. SharpAPI's free rows name each price's own event and
selection at DraftKings; the book's public address with those two ids opens the slip with the play on it. The link is
made as the play goes out, and only for the same player, stat, side, line and book still on offer. Anything else (a moved
line, a name that does not match, a slow or missing feed) means no link, and the play posts without one. The reader still
checks the price and places it. X posts never carry these links, and nothing here touches a play's terms.

FanDuel is left out: its ids differ by state, so one address does not work for every reader.
"""
import os
import re
import time
from urllib.parse import quote

import boxscores
import market_periods
import sharp_odds
from nba_player_props import MARKETS, normal

BOOKS = {'DraftKings': 'draftkings'}
TYPES = {stat: market for market, stat in MARKETS.items()}
PAGES = 3                       # at most this many reads for one market at one book
BUDGET = 60                     # seconds for a whole play; a slow feed never holds it longer than this
WORDS = '👉 [Open it in {book}](<{url}>) and check the price before you place it.'
SAFE_ID = re.compile(r'[0-9A-Za-z#_.\-]{3,120}')


def key():
    return os.environ.get('SHARP_API') or os.environ.get('SHARP_API_KEY')


def url_for(row):
    """The book's own add-to-slip address for one feed row, or None when its ids are missing or odd."""
    event, selection = str(row.get('external_event_id') or ''), str(row.get('selection_id') or '')
    if row.get('sportsbook') != 'draftkings' or not SAFE_ID.fullmatch(selection) or not re.fullmatch(r'\d{5,12}', event):
        return None
    return f'https://sportsbook.draftkings.com/event/{event}?outcomes={quote(selection, safe="")}'


def matches(row, play):
    """Is this feed row exactly the posted price: player, stat, side, line, book, full game and tip time?"""
    try:
        return (row.get('sportsbook') == BOOKS[play['book']] and row.get('league') == 'nba'
                and row.get('is_live') is False and row.get('is_active') is True
                and row.get('market_type') == TYPES[play['stat']] and market_periods.full_game(row)
                and str(row.get('selection_type') or '').lower() == play['direction']
                and float(row['line']) == float(play['line'])
                and normal(row['player_name']) == normal(play['player'])
                and abs((boxscores.instant(row['event_start_time'])
                         - boxscores.instant(play['kickoff'])).total_seconds()) <= 600)
    except (KeyError, TypeError, ValueError):
        return False


def link(play, fetch=None, sleep=time.sleep, clock=time.monotonic, secret=None):
    """The one-tap link for a posted NBA single, or None. Never raises."""
    secret = secret or key()
    if (not secret or play.get('legs') or play.get('league') != 'NBA' or play.get('book') not in BOOKS
            or play.get('stat') not in TYPES or play.get('direction') not in ('over', 'under')
            or play.get('period') not in (None, 'full_game')):
        return None
    fetch = fetch or sharp_odds.fetch
    cursor, found, end = None, set(), clock() + BUDGET
    try:
        for page in range(PAGES):
            if clock() >= end:
                return None
            if page:
                sleep(sharp_odds.GAP)
            payload = fetch('/odds', secret, league='nba', market=TYPES[play['stat']], sportsbook=BOOKS[play['book']],
                            is_live='false', is_main_line='true', limit=200, cursor=cursor)
            found |= {url_for(r) for r in payload.get('data') or [] if matches(r, play)}
            pages = payload.get('pagination') or {}
            following = pages.get('next_cursor')
            if found or not pages.get('has_more') or not following or following == cursor:
                break
            cursor = following
    except Exception:                       # a link is a courtesy; the play goes out either way
        return None
    found.discard(None)
    return found.pop() if len(found) == 1 else None


def line(play, **kwargs):
    """The Discord line under the play, or None."""
    url = link(play, **kwargs)
    return WORDS.format(book=play['book'], url=url) if url else None
