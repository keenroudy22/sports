"""One-tap sportsbook links for our plays (owner, Dec 2: "tag gambly on the plays so it has links?", then "That would be
cool if we could post those links in the tweets too").

GamblyBot only answers people, so the link is built here instead. SharpAPI's free rows name each price's own event and
selection at DraftKings; the book's public address with those ids opens the slip with the play, or every leg of the
ticket, already on it (the owner tapped both kinds on Dec 2). In Discord the link sits under the play. On X it is our own
reply under the play, because posts with an outside link in them tend to be shown to fewer people.

The link is made as the play goes out, and only for the same player, stat, side, line and book still on offer. Anything
else (a moved line, a name that does not match, one leg missing, a slow or missing feed) means no link, and the play posts
without one. The reader still checks the price and places it. Nothing here touches a play's terms.

FanDuel's ids differ by state, so one address does not work for every reader (the owner's test link on Dec 3 opened FanDuel
with "Selection not added"). When DraftKings has the same line, a FanDuel play carries that link instead and says so when
FanDuel pays more (owner, Dec 3: "put the DK link but just note that Fanduel or whatever has better odds"). The play keeps
its FanDuel terms.
"""
import os
import re
import time
from datetime import timedelta
from urllib.parse import quote

import boxscores
import market_periods
import play_case
import pricing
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
RETRY_AFTER = 12                # seconds before the one second try after a failed read
FILL_LIMIT, FILL_GAP = 3, 1500   # open plays tried per pass, and seconds before the same play is tried again
WORDS = '👉 [Open it in {book}](<{url}>) and check the price before you place it.'
TWIN, TWIN_FROM = 'DraftKings', {'FanDuel'}
TWIN_WORSE = .6                 # under this share of the posted payout it is not the same bet any more
BETTER = '{book} has the better price'
TWIN_WORDS = '👉 Same {what} at {book}{price}: [open it](<{url}>) and check the price before you place it.{better}'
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
        league, book = pricing.leg_league(leg, play), leg.get('book') or play.get('book')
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
    return out if len({leg['book'] for leg in out}) == 1 else None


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
        try:
            return find(legs, fetch or sharp_odds.fetch, sleep, clock, secret)
        except Exception:                   # one failed read; the feed is usually back within seconds
            sleep(RETRY_AFTER)
            return find(legs, fetch or sharp_odds.fetch, sleep, clock, secret)
    except Exception:                       # a link is a courtesy; the play goes out either way
        return None


def twin(play, fetch=None, sleep=time.sleep, clock=time.monotonic, secret=None):
    """(link, price, is FanDuel's price better) for a FanDuel play's same line at DraftKings, or three Nones. Never raises.

    The price is DraftKings' own for a single. A ticket's is not quoted to us, so it is never printed; its legs multiplied
    out only say which book pays more.
    """
    try:
        legs = play.get('legs') or []
        books = {leg.get('book') or play.get('book') for leg in legs or [play]}
        secret = secret or key()
        if not secret or len(books) != 1 or not books <= TWIN_FROM:
            return None, None, None
        moved = dict(play, book=TWIN, **({'legs': [dict(leg, book=TWIN) for leg in legs]} if legs else {}))
        asked, prices = wanted(moved), []
        url = find(asked, fetch or sharp_odds.fetch, sleep, clock, secret, prices) if asked else None
        if not url or None in prices:
            return None, None, None
        pays = 1.0
        for price in prices:
            pays *= 1 + pricing.payout(price)
        posted = pricing.payout(play['odds'])
        if pays - 1 < TWIN_WORSE * posted:
            return None, None, None
        return url, None if legs else prices[0], pays - 1 < posted - .005
    except Exception:                       # the same courtesy as link()
        return None, None, None


def saved(text):
    """What the site keeps from words we posted: the address, and whether they said the posted book pays more."""
    url = url_in(text)
    return {'slipUrl': url, **({'slipWorse': True} if BETTER.format(book='') in text else {})} if url else {}


def url_in(text):
    """The sportsbook address inside words we posted, or None. The site keeps it, whether or not X got its reply."""
    found = re.search(r'https://sportsbook\.draftkings\.com/(?:event/\d+)?\?outcomes=[\w%+.\-#]+', str(text or ''))
    return found.group(0) if found else None


def has_url(entry):
    return 'https://' in str(entry.get('slipUrl') or entry.get('slipReply') or '')


def fill(posts, plays, now, link=None, twin=None, log=print):
    """Keep looking for a DraftKings link for every play that is up and has none, so the site's button appears as soon as
    the line is there (owner, Dec 3: "lets add all the DK links"). It is saved beside the post for the site only: what
    went out on X and in Discord stays as it was. Returns how many were found.
    """
    link, twin, found, tried, seen = link or globals()['link'], twin or globals()['twin'], 0, 0, set()
    open_plays = {play['id']: play for play in plays if not play.get('result')
                  and (start := when(play)) and start > now + timedelta(minutes=5)}
    linked = {entry.get('id') for entry in posts if has_url(entry)}
    for entry in reversed(posts):                   # newest play first
        key, last = entry.get('id'), entry.get('slipCheckedAt')
        if key not in open_plays or key in linked or key in seen or entry.get('cancelledAt'):
            continue
        seen.add(key)
        if last and (now - boxscores.instant(last)).total_seconds() < FILL_GAP:
            continue
        if tried == FILL_LIMIT:
            break
        tried += 1
        url, worse = link(open_plays[key]), None
        if not url:
            url, _, worse = twin(open_plays[key])
        entry['slipCheckedAt'] = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        if url:
            entry.update(slipUrl=url, **({'slipWorse': True} if worse else {}))
            found += 1
            log(f'slip link: {key} now opens in {TWIN}')
    return found


def when(play):
    """The first start of a play or ticket, or None."""
    try:
        return min(boxscores.instant(leg.get('kickoff') or play.get('kickoff')) for leg in play.get('legs') or [play])
    except (TypeError, ValueError, AttributeError):
        return None


def find(legs, fetch, sleep, clock, secret, prices=None):
    end = clock() + (BUDGET if len(legs) == 1 else TICKET_BUDGET)
    found, events, reads, seen = [set() for _ in legs], [set() for _ in legs], 0, [None] * len(legs)
    for main, limit in (('true', MAIN_PAGES), ('false', ALT_PAGES)):
        missing = [i for i in range(len(legs)) if not found[i]]
        if main == 'false' and not all(events[i] for i in missing):
            return None
        for league in dict.fromkeys(legs[i]['league'] for i in missing):      # the feed is read one league at a time
            group, cursor = [i for i in missing if legs[i]['league'] == league], None
            for _ in range(limit):
                if clock() >= end:
                    return None
                if reads:
                    sleep(sharp_odds.GAP)
                reads += 1
                extra = {} if main == 'true' else {'event_id': ','.join(sorted(set().union(*(events[i] for i in group))))}
                payload = fetch('/odds', secret, league=LEAGUES[league], sportsbook=BOOKS[legs[0]['book']],
                                market=','.join(sorted({legs[i]['market'] for i in group})), is_live='false',
                                is_main_line=main, limit=200, cursor=cursor, **extra)
                for row in payload.get('data') or []:
                    for i in group:
                        if same_player(row, legs[i]):
                            events[i].add(str(row.get('event_id')))
                            if exact(row, legs[i]):
                                found[i].add(ids(row))
                                seen[i] = american(row)
                pages = payload.get('pagination') or {}
                following = pages.get('next_cursor')
                # A main-line read also says which feed game an alternate leg's player is in; that is all it needs here.
                done = all(found[i] or (main == 'true' and legs[i]['alternate'] and events[i]) for i in group)
                if done or not pages.get('has_more') or not following or following == cursor:
                    break
                cursor = following
    if any(len(hit) != 1 or None in hit for hit in found):
        return None
    if prices is not None:
        prices += seen
    return address([next(iter(hit)) for hit in found])


def american(row):
    """The feed row's own price, or None."""
    try:
        price = int(row.get('odds_american'))
        return price if abs(price) >= 100 else None
    except (TypeError, ValueError):
        return None


def line(play, url=None, **kwargs):
    """What goes under the play in Discord: the case for it, then the link. None when there is neither."""
    url = url or link(play, **kwargs)
    words = WORDS.format(book=book(play), url=url) if url else ''
    if not url:
        url, price, worse = twin(play, **kwargs)
        if url:
            words = TWIN_WORDS.format(what='legs' if play.get('legs') else 'line', book=TWIN, url=url,
                                      price=f' ({price:+d})' if price else '',
                                      better=f' {BETTER.format(book=book(play))}.' if worse else '')
    parts = [play_case.listed(play_case.facts(play)), words]
    return '\n\n'.join(part for part in parts if part) or None


def reply(play, url=None, **kwargs):
    """Our own reply under the X post: the case, then the link. None when there is neither."""
    url, name, lead = url or link(play, **kwargs), book(play), None
    if not url:
        url, price, worse = twin(play, **kwargs)
        if url:
            lead = (f"👉 Same {'legs' if play.get('legs') else 'line'} at {TWIN}{f' ({price:+d})' if price else ''}"
                    f"{f', but {BETTER.format(book=name)}' if worse else ''}:")
            name = TWIN
    if not url:
        return play_case.reply(play)
    return (play_case.reply(play, url, name, lead)
            or (f'{lead}\n{url}\n\nCheck the price before you place it. 21+ only' if lead else REPLY.format(book=name, url=url)))


def book(play):
    return play.get('book') or (play.get('legs') or [{}])[0].get('book')
