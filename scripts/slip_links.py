"""One-tap sportsbook links for our plays (owner, Dec 2: "tag gambly on the plays so it has links?", then "That would be
cool if we could post those links in the tweets too").

GamblyBot only answers people, so the link is built here instead. SharpAPI's free rows name each price's own event and
selection at DraftKings; the book's public address with those ids opens the slip with the play, or every leg of the
ticket, already on it (the owner tapped both kinds on Dec 2). In Discord the link sits under the play. On X it is our own
reply under the play, because posts with an outside link in them tend to be shown to fewer people.

The link is made as the play goes out, and only for the same player, stat, side, line and book still on offer. Anything
else (a moved line, a name that does not match, one leg missing, a slow or missing feed) means no link, and the play posts
without one. The reader still checks the price and places it. Nothing here touches a play's terms.

FanDuel is left out: its ids differ by state, so one address does not work for every reader.
"""
import os
import re
import time
from urllib.parse import quote

import boxscores
import market_periods
import play_case
import sharp_odds
from nba_player_props import MARKETS, normal

BOOKS = {'DraftKings': 'draftkings'}
LEAGUES = {'NBA': 'nba', 'NFL': 'nfl', 'CFB': 'ncaaf'}
FOOTBALL = {'rec': 'player_receptions', 'recYds': 'player_receiving_yards', 'rushYds': 'player_rushing_yards',
            'passYds': 'player_passing_yards', 'car': 'player_rushing_attempts', 'att': 'player_passing_attempts',
            'cmp': 'player_passing_completions'}
TYPES = {'NBA': {stat: market for market, stat in MARKETS.items()}, 'NFL': FOOTBALL, 'CFB': FOOTBALL}
GAME_TYPES = {'moneyline': 'moneyline', 'spread': 'point_spread'}      # a team instead of a player (owner, Dec 2)
MAIN_PAGES, ALT_PAGES = 8, 6    # at most this many reads for a whole play
BUDGET = 60                     # seconds for a single; a slow feed never holds it longer than this
TICKET_BUDGET = 100             # and for a ticket, which may need two kinds of line
WORDS = '👉 [Open it in {book}](<{url}>) and check the price before you place it.'
REPLY = '👉 One tap puts it on your {book} slip:\n{url}\n\nCheck the price before you place it. 21+ only'
SAFE_ID = re.compile(r'[0-9A-Za-z#_.\-]{3,120}')


def key():
    return os.environ.get('SHARP_API') or os.environ.get('SHARP_API_KEY')


def wanted(play):
    """The exact prices a link must carry, one per leg, or None when the play is not one we can link."""
    legs = play.get('legs') or [play]
    games = [leg.get('gameId') for leg in legs]
    if len(legs) > 12 or (len(legs) > 1 and (None in games or len(set(games)) != len(games))):
        return None                         # same-game legs are priced as one bet at the book, not as separate picks
    out = []
    for leg in legs:
        league, book = leg.get('league') or play.get('league'), leg.get('book') or play.get('book')
        game_line = GAME_TYPES.get(leg.get('marketType')) if not leg.get('athleteId') else None
        if game_line:
            name = team(leg)
            if (book not in BOOKS or league not in LEAGUES or leg.get('direction') not in ('home', 'away') or not name
                    or leg.get('period') not in (None, 'full_game')):
                return None
            try:
                out.append({'league': league, 'book': book, 'market': game_line, 'side': leg['direction'],
                            'line': float(leg['line']), 'name': name, 'alternate': bool(leg.get('alternate')),
                            'start': boxscores.instant(leg.get('kickoff') or play.get('kickoff'))})
            except (KeyError, TypeError, ValueError, AttributeError):
                return None
            continue
        stat, side = leg.get('stat') or leg.get('market'), leg.get('direction')
        name = leg.get('player') or re.split(r'\s+(?:over|under)\s', str(leg.get('title') or ''), flags=re.I)[0]
        market = TYPES.get(league, {}).get(stat)
        if (book not in BOOKS or not market or side not in ('over', 'under') or not name
                or leg.get('period') not in (None, 'full_game')):
            return None
        try:
            out.append({'league': league, 'book': book, 'market': market, 'side': side, 'line': float(leg['line']),
                        'name': normal(name), 'alternate': bool(leg.get('alternate')),
                        'start': boxscores.instant(leg.get('kickoff') or play.get('kickoff'))})
        except (KeyError, TypeError, ValueError, AttributeError):
            return None
    return out if len({(leg['league'], leg['book']) for leg in out}) == 1 else None


def team(leg):
    """The team a side or moneyline names: "Lakers -7.5" and "Lakers moneyline" are both "lakers"."""
    return words(re.sub(r'\s+(?:moneyline|ML|[+-]?\d+(?:\.\d+)?|pick.?em)$', '', str(leg.get('title') or '').strip(), flags=re.I))


def words(name):
    """Whole words, so "Nets" never matches "Hornets"."""
    return ' '.join(filter(None, (normal(word) for word in str(name).split())))


def same_name(row, leg):
    if leg['market'] in GAME_TYPES.values():
        return f" {leg['name']} " in f" {words(row[leg['side'] + '_team'])} "     # "lakers" in "los angeles lakers"
    return normal(row['player_name']) == leg['name']


def same_player(row, leg):
    """Is this feed row this leg's player and stat (or team) in this leg's game, at the leg's book?"""
    try:
        return (row.get('sportsbook') == BOOKS[leg['book']] and row.get('league') == LEAGUES[leg['league']]
                and row.get('is_live') is False and row.get('is_active') is True
                and row.get('market_type') == leg['market'] and market_periods.full_game(row)
                and same_name(row, leg)
                and abs((boxscores.instant(row['event_start_time']) - leg['start']).total_seconds()) <= 600)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def exact(row, leg):
    """Is it also the same side and line?"""
    try:
        return (same_player(row, leg) and str(row.get('selection_type') or '').lower() == leg['side']
                and (leg['market'] == 'moneyline' or float(row['line']) == leg['line']))
    except (KeyError, TypeError, ValueError):
        return False


def ids(row):
    """(event, selection) at the book for one feed row, or None when either is missing or odd."""
    event, selection = str(row.get('external_event_id') or ''), str(row.get('selection_id') or '')
    return (event, selection) if SAFE_ID.fullmatch(selection) and re.fullmatch(r'\d{5,12}', event) else None


def address(found):
    """The book's own add-to-slip address: the game's page for one pick, its home page for several."""
    picks = '+'.join(quote(selection, safe='') for _, selection in found)
    path = f'event/{found[0][0]}' if len(found) == 1 else ''
    return f'https://sportsbook.draftkings.com/{path}?outcomes={picks}'


def link(play, fetch=None, sleep=time.sleep, clock=time.monotonic, secret=None):
    """The one-tap link for a posted single or ticket, or None. Never raises."""
    try:
        secret, legs = secret or key(), wanted(play)
        if not secret or not legs:
            return None
        return find(legs, fetch or sharp_odds.fetch, sleep, clock, secret)
    except Exception:                       # a link is a courtesy; the play goes out either way
        return None


def find(legs, fetch, sleep, clock, secret):
    end = clock() + (BUDGET if len(legs) == 1 else TICKET_BUDGET)
    found, events, reads = [set() for _ in legs], [set() for _ in legs], 0
    for main, limit in (('true', MAIN_PAGES), ('false', ALT_PAGES)):
        missing = [i for i in range(len(legs)) if not found[i]]
        if main == 'false' and not all(events[i] for i in missing):
            return None
        cursor = None
        for _ in range(limit if missing else 0):
            if clock() >= end:
                return None
            if reads:
                sleep(sharp_odds.GAP)
            reads += 1
            extra = {} if main == 'true' else {'event_id': ','.join(sorted(set().union(*(events[i] for i in missing))))}
            payload = fetch('/odds', secret, league=LEAGUES[legs[0]['league']], sportsbook=BOOKS[legs[0]['book']],
                            market=','.join(sorted({legs[i]['market'] for i in missing})), is_live='false',
                            is_main_line=main, limit=200, cursor=cursor, **extra)
            for row in payload.get('data') or []:
                for i in missing:
                    if same_player(row, legs[i]):
                        events[i].add(str(row.get('event_id')))
                        if exact(row, legs[i]):
                            found[i].add(ids(row))
            pages = payload.get('pagination') or {}
            following = pages.get('next_cursor')
            # A main-line read also says which feed game an alternate leg's player is in; that is all it needs here.
            done = all(found[i] or (main == 'true' and legs[i]['alternate'] and events[i]) for i in missing)
            if done or not pages.get('has_more') or not following or following == cursor:
                break
            cursor = following
    if any(len(hit) != 1 or None in hit for hit in found):
        return None
    return address([next(iter(hit)) for hit in found])


def line(play, url=None, **kwargs):
    """What goes under the play in Discord: the case for it, then the link. None when there is neither."""
    url = url or link(play, **kwargs)
    parts = [play_case.listed(play_case.facts(play)), WORDS.format(book=book(play), url=url) if url else '']
    return '\n\n'.join(part for part in parts if part) or None


def reply(play, url=None, **kwargs):
    """Our own reply under the X post: the case, then the link. None when there is neither."""
    url = url or link(play, **kwargs)
    return play_case.reply(play, url, book(play)) or (REPLY.format(book=book(play), url=url) if url else None)


def book(play):
    return play.get('book') or (play.get('legs') or [{}])[0].get('book')
