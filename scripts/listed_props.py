"""Every player a book has priced in a football game, for the game page only.

The board keeps a player when our own forecast has him and one book prices both sides. A reader looking for a name
wants what the book lists (owner, Dec 4: "I still dont see players only select few"). These rows carry the book's
number and price beside his recent games. They are never graded, ranked or offered to a pick.
"""
import re

BOOKS = {'draftkings': 'DraftKings', 'fanduel': 'FanDuel'}      # in the order a number is taken
WORDS = {'passYds': 'passing yards', 'cmp': 'completions', 'att': 'pass attempts', 'rushYds': 'rushing yards',
         'car': 'carries', 'rec': 'receptions', 'recYds': 'receiving yards'}
SKILL = ('QB', 'RB', 'FB', 'WR', 'TE', 'ATH')
SUFFIXES = ('jr', 'sr', 'ii', 'iii', 'iv', 'v')


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def words(name):
    text = re.sub(r"[^a-z ]", ' ', str(name or '').lower().replace("'", ' '))
    return [w for w in text.split() if w not in SUFFIXES]


def needs(odds):
    """The share of the time a price has to win to break even."""
    return 100 / (odds + 100) if odds > 0 else -odds / (100 - odds)


USUAL = needs(-115)                             # what an over costs at a book's main number


def finder(players):
    """name -> athlete id, among the two teams' players. A full name must match one player; failing that, one skill
    player with the same last name and first initial (DraftKings' Tommy Castellanos is ESPN's Thomas)."""
    exact, loose = {}, {}
    for entry in players:
        parts = words(entry[1])
        if not parts:
            continue
        exact.setdefault(' '.join(parts), set()).add(str(entry[0]))
        if len(parts) > 1 and entry[2] in SKILL:
            loose.setdefault((parts[0][0], parts[-1]), set()).add(str(entry[0]))

    def find(name):
        parts = words(name)
        if not parts or '+' in str(name):           # "A + B" is one combined market for two players
            return None
        ids = exact.get(' '.join(parts)) or (loose.get((parts[0][0], parts[-1])) if len(parts) > 1 else None) or set()
        return next(iter(ids)) if len(ids) == 1 else None
    return find


def best_quote(quotes):
    """(book, line, over, under): a number one book prices both ways, else the over priced most like a main number."""
    for book, quote in quotes:
        over, under = quote.get('over'), quote.get('under')
        if number(quote.get('line')) and number(over) and number(under):
            if .99 <= needs(over) + needs(under) <= 1.15:
                return book, quote['line'], over, under
    rungs = [(abs(needs(rung['over']) - USUAL), order, book, rung) for order, (book, quote) in enumerate(quotes)
             for rung in [quote, *(quote.get('alternates') or [])] if number(rung.get('line')) and number(rung.get('over'))]
    if not rungs:
        return None
    _, _, book, rung = min(rungs, key=lambda item: item[:2])
    return book, rung['line'], rung['over'], None


def rows(game, record, players, have=()):
    """Lines a book lists that the page would otherwise leave out. players: index entries [id, name, pos, team, ...];
    have: {(athlete, stat)} already on the page."""
    if not record or game.get('state') != 'pre':
        return []
    teams = {str(game[side]['id']) for side in ('home', 'away')}
    mine = {str(entry[0]): entry for entry in players if str(entry[3]) in teams}
    find, found = finder(mine.values()), {}
    for key in BOOKS:
        for stat, quoted in (((record.get('books') or {}).get(key) or {}).get('markets') or {}).items():
            for name, quote in (quoted or {}).items() if stat in WORDS else ():
                athlete = find(name)
                if athlete and quote and (athlete, stat) not in have:
                    found.setdefault((athlete, stat), []).append((BOOKS[key], quote))
    out = []
    for (athlete, stat), quotes in sorted(found.items()):
        best = best_quote(quotes)
        if not best:
            continue
        book, line, over, under = best
        name = mine[athlete][1]
        row = {'id': f"listed-{game['id']}-{athlete}-{stat}", 'league': game['league'], 'gameId': game['id'],
               'athleteId': athlete, 'player': name, 'position': mine[athlete][2], 'stat': stat, 'market': WORDS[stat],
               'direction': 'over', 'line': line, 'odds': over, 'book': book, 'state': 'open',
               'kickoff': game['kickoff'], 'observedAt': record.get('retrievedAt'), 'listedOnly': True}
        if under is not None:
            row['pair'] = {'over': over, 'under': under}
        out.append(row)
    return out
