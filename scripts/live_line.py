"""Displayed projections meet the book's current line halfway (owner, Dec 30: "We need projections to be on top of
this stuff. All new reports should update that. Thats for everything").

The score models learn from results only, so a ruled-out star changes nothing in them until the games are played.
The book's line moves within minutes of a report, so the public number is the average of our own and the line.
Average miss, ours -> halfway (the line alone), replayed before each game:
  margin  NFL 2026 9.36 -> 9.12 (8.94)   NBA 2025-26 11.48 -> 11.13 (11.01)   NBA 2026-27 11.52 -> 11.07 (10.90)
          CFB 2026 12.42 -> 12.04 (11.85)   CBB 2025-26 9.34 -> 9.05 (8.94)   CBB 2026-27 10.00 -> 9.56 (9.35)
  NBA players (Nov 30 on, untouched half)  points 5.47 -> 5.27 (5.21)   rebounds 2.10 -> 2.04 (2.04)   assists 1.73 -> 1.66 (1.65)
Halfway never picks a different side of the line than our own number, so the graded leans keep their meaning.
Stored forecasts, their grades and every desk selection still use the model's own number. Display only.
"""
import copy
from statistics import NormalDist

SD = {'NBA': 13.5, 'CBB': 11.0}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def halfway(margin, total, home_line, book_total):
    """(margin, total) after meeting the line; home_line is the book's home spread (-14.5: home gives 14.5)."""
    return ((margin - home_line) / 2 if _number(home_line) else margin,
            (total + book_total) / 2 if _number(book_total) else total)


def snapshot(row, home_line, book_total):
    """A copy of a stored football forecast moved halfway to the line; the stored row is never changed."""
    if not row or not _number(row.get('margin')) or not _number(row.get('total')) \
            or not (_number(home_line) or _number(book_total)):
        return row
    margin, total = halfway(row['margin'], row['total'], home_line, book_total)
    out = copy.deepcopy(row)
    out['home'], out['away'] = {**(out.get('home') or {}), 'points': round((total + margin) / 2, 1)}, \
        {**(out.get('away') or {}), 'points': round((total - margin) / 2, 1)}
    sd = (row.get('sd') or {}).get('margin')
    if _number(sd) and sd > 0 and _number(row.get('homeWinProb')):
        out['homeWinProb'] = round(NormalDist(0, sd).cdf(margin), 3)
    for key, value in (('margin', margin), ('total', total)):
        bounds = (out.get('range80') or {}).get(key)
        if isinstance(bounds, list) and len(bounds) == 2:
            out['range80'][key] = [round(edge + value - row[key], 1) for edge in bounds]
        out[key] = round(value, 2)
    return out


def hoops(game):
    """Move one basketball card's projection halfway to its own current spread and total, in place."""
    shown = game.get('projection') or {}
    line = (game.get('spreadQuote') or {}).get('homeLine')
    book = (game.get('totalQuote') or {}).get('line')
    if not _number(shown.get('margin')) or not _number(shown.get('total')) or not (_number(line) or _number(book)):
        return
    margin, total = halfway(shown['margin'], shown['total'], line, book)
    out = {**shown, 'margin': round(margin, 1), 'total': round(total, 1),
           'home': round((total + margin) / 2, 1), 'away': round((total - margin) / 2, 1)}
    chance = shown.get('winProb')
    if _number(chance) and _number(line):
        sd = SD[str(game['id'])[:3]]
        if .02 < chance < .98 and abs(shown['margin']) >= 2:
            implied = shown['margin'] / NormalDist().inv_cdf(chance)
            sd = implied if 5 < implied < 30 else sd
        out['winProb'] = round(NormalDist(0, sd).cdf(margin), 6)
    game['projection'] = out


def football_lines(games, saved, now, instant, market):
    """{game id: {'homeLine', 'bookTotal', 'kickoff'}}: the current line before kickoff, the last one saved after it."""
    out = {}
    for game in games:
        tip, old = instant(game['kickoff']), saved.get(game['id']) or {}
        old = old if old.get('kickoff') == game['kickoff'] else {}
        if game.get('state') == 'pre' and tip > now:
            quote = market(game) or {}
            row = {'homeLine': quote.get('spread'), 'bookTotal': quote.get('total'), 'kickoff': game['kickoff']}
            old = row if _number(row['homeLine']) or _number(row['bookTotal']) else old
        if old:
            out[game['id']] = old
    return out
