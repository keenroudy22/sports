"""Every game tonight: one NBA prop per game with its last-10 hit rate (owner, Nov 30).

The accounts the owner studies earn their most saves from a plain list of exact
thresholds, one per game, written in the post itself. This is that list for the
NBA slate: for each game, the main-line player prop at DraftKings or FanDuel
whose side has hit most often in the player's last ten games and over the season
at tonight's exact line. It is research, not a posted play. Every number comes
from the stored line and the official box-score history; nothing is invented.
X only; it follows the morning recap through the ordinary results-first hold.
"""
from datetime import date, datetime, timedelta, timezone

import gates
from sports_refresh import eastern_date

FROM = date(2026, 11, 30)
OPEN = (10, 0)            # Eastern: lines are posted and the recap is out
DUE = (12, 0)
LATEST = (18, 0)
PREFIX = 'list:NBA:'
STATS = {'pts': 'pts', 'reb': 'reb', 'ast': 'ast', 'fg3m': '3s'}
BOOKS = ('DraftKings', 'FanDuel')
PRICE = (-250, 150)
LAST10_MIN = 8            # games in the last-ten window
HITS10 = 7                # at least 7 of the last 10
SEASON_RATE = .6
SEASON_GAMES = 8
MINUTES = 28             # starters' minutes
MIN_GAMES = 3
HARD_HOLDS = ('Availability: ', 'Availability sources disagree', 'Current roster verification needed',
              'Schedule update needed', 'Books disagree sharply')


def at(day, hm):
    return datetime(day.year, day.month, day.day, hm[0], hm[1], tzinfo=gates.EASTERN).astimezone(timezone.utc)


def hits(values, line, side):
    return sum((value > line) if side == 'over' else (value < line) for value in values)


def candidate(row, side, now):
    """(score, entry) for one side of one stored line, or None."""
    import nba_player_props
    if row.get('book') not in BOOKS or row.get('stat') not in STATS:
        return None
    price, line = row.get(side), row.get('line')
    if type(price) is not int or not PRICE[0] <= price <= PRICE[1] or not isinstance(line, (int, float)):
        return None
    if row.get('hold') and str(row['hold']).startswith(HARD_HOLDS):
        return None
    role = row.get('currentRole') or {}
    if role.get('games', 0) < 3 or not isinstance(role.get('medianMinutes'), (int, float)) \
            or role['medianMinutes'] < MINUTES:
        return None
    if not nba_player_props.fresh(row.get('sourceAt'), now, 6):
        return None
    last10 = list((row.get('last10') or {}).get('values') or [])
    season = list((row.get('seasonHistory') or {}).get('values') or [])
    if len(last10) < LAST10_MIN or len(season) < SEASON_GAMES:
        return None
    recent, total = hits(last10, line, side), hits(season, line, side)
    if recent < HITS10 or recent / len(last10) < HITS10 / 10 or total / len(season) < SEASON_RATE:
        return None
    score = (recent / len(last10), total / len(season), price)
    return score, {'event': str(row.get('eventId')).removeprefix('NBA-'), 'athleteId': str(row.get('athleteId')),
                   'name': row.get('name'), 'stat': row['stat'], 'line': float(line), 'side': side,
                   'odds': price, 'book': row['book'], 'recent': recent, 'games': len(last10),
                   'season': total, 'seasonGames': len(season), 'kickoff': row.get('kickoff')}


def picks(rows, now, day):
    """The best qualifying side for each of today's games, best first."""
    best = {}
    for row in rows:
        try:
            kickoff = gates.when(row.get('kickoff'))
        except (TypeError, ValueError):
            continue
        if eastern_date(kickoff) != day or kickoff <= now:
            continue
        for side in ('over', 'under'):
            found = candidate(row, side, now)
            if not found:
                continue
            score, entry = found
            event = entry['event']
            if event not in best or score > best[event][0]:
                best[event] = (score, entry)
    ranked = sorted(best.values(), key=lambda item: item[0], reverse=True)
    return [entry for _, entry in ranked]


def line_text(entry):
    mark = 'o' if entry['side'] == 'over' else 'u'
    return f"{entry['name']} {mark}{entry['line']:g} {STATS[entry['stat']]} · {entry['recent']}/{entry['games']}"


def text(entries, games_today):
    from x_post import LIMIT, tweet_length
    every = len(entries) == games_today
    head = ('🍳 One prop for every NBA game tonight' if every else '🍳 Tonight\'s best NBA hit rates')
    foot = ['', 'Last 10 games at tonight\'s line.', 'Which one are you riding? 👇', '', '21+ only']
    shown = list(entries)
    while shown:
        body = [head, '', *map(line_text, shown), *foot]
        candidate_text = '\n'.join(body)
        if tweet_length(candidate_text) <= LIMIT:
            if len(shown) < len(entries):
                body[0] = '🍳 Tonight\'s best NBA hit rates'
                candidate_text = '\n'.join(body)
            return candidate_text, shown
        shown = shown[:-1]
    return None, []


def post(log_book, now, rows=None, games=None):
    """Today's list as an X house post, or None."""
    day = eastern_date(now)
    if day < FROM or now < at(day, OPEN):
        return None
    key = f'{PREFIX}{day.isoformat()}'
    if any(e.get('id') == key and not e.get('cancelledAt') and not e.get('deletedAt')
           for e in log_book.get('posts', [])):
        return None
    if rows is None:
        import nba_capture
        import nba_player_props
        rows = nba_player_props.build(now, nba_capture.STORE, limit=None)['rows']
    if games is None:
        import build_site
        import prop_ticket_review
        games = prop_ticket_review.nba_fixtures(build_site.ROOT)
    starts = []
    for game in games.values():
        try:
            kickoff = gates.when(game.get('kickoff'))
        except (TypeError, ValueError):
            continue
        if game.get('league') == 'NBA' and eastern_date(kickoff) == day and kickoff > now:
            starts.append(kickoff)
    if not starts:
        return None
    stale = min(at(day, LATEST), min(starts) - timedelta(minutes=30))
    if stale <= now:
        return None
    entries = picks(rows, now, day)
    if len(entries) < MIN_GAMES:
        return None
    body, shown = text(entries, len(starts))
    if not body or len(shown) < MIN_GAMES:
        return None
    return {'key': key, 'kind': 'list', 'card': None, 'text': body,
            'due': max(at(day, DUE), now + timedelta(minutes=10)), 'stale': stale,
            'title': 'Every game tonight', 'label': 'LIST', 'entries': shown}
