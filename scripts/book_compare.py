"""Is another stored book clearly better for the side we are about to bet? Private comparison only. Read-only.

Jan 2: the desk posted John Mateer over 39.5 rushing yards (-114 FanDuel) while Hard Rock's 29.5 (-135) sat in our own
store, and called FanDuel the only book. pick_check.py and both reviewed-prop commands now read every stored book here.
Books we do not pick from (Hard Rock and the rest) only warn and hold; they never become the play's book, and nothing
from this module belongs in a caption, a card, a pick or the site.
"""
import re
from datetime import timedelta

import boxscores
import gates
import line_shop

TITLES = {'draftkings': 'DraftKings', 'fanduel': 'FanDuel', 'hardrockbet': 'Hard Rock Bet', 'betmgm': 'BetMGM',
          'espnbet': 'theScore Bet', 'caesars': 'Caesars', 'betrivers': 'BetRivers', 'fanatics': 'Fanatics'}
FRESH = timedelta(hours=6)      # the same age a reviewed play's own price may be
NEAR = .1                      # a one-sided line is compared only at a shared number this close to ours
MATERIAL = .04                  # net chance, after paying the extra price
# How much likelier an over gets as its line drops by a share of itself. The cautious (lower quartile) end of the
# DraftKings and FanDuel alternate ladders stored in 2026 (100,000 rungs 8 to 35% from the main line). NBA is cautious too.
SLOPE = {'rushYds': .54, 'recYds': .46, 'rec': .68, 'car': .98, 'cmp': 1.06, 'passYds': 1.05, 'att': 1.32,
         'pts': .9, 'pra': .9, 'reb': .6, 'ast': .6, 'fg3m': .4}
REASON = 'bookGapReason'


def plain(name):
    return re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', str(name or '').lower()))


def same_player(listed, name):
    """The whole name has to match. A combined bet ('Dilin Jones + Aiden Flora') is never one player's line."""
    return '+' not in str(listed) and bool(plain(name)) and plain(listed) == plain(name)


def one_sided(quote):
    """'over only' or 'under only' when the book's stored price has no other side, else None."""
    have = [side for side in ('over', 'under') if priced(quote, side)]
    return f'{have[0]} only' if len(have) == 1 else None


def title(key, entry=None):
    return TITLES.get(key) or (entry or {}).get('title') or key


def quotes(rows, name, now=None):
    """Every book's newest quote for one player from one game's capture rows: [{book, stat, line, over, under, ...}].

    Two feeds write this store and each row holds only its own books, so each book is read from the newest row of each
    feed. SharpAPI rows copy the other feed's books forward under a new time; those copies are skipped."""
    newest = {}
    for row in rows or []:
        read = gates.when(row['retrievedAt'])
        if now is not None and read > now:
            continue
        sharp = 'sharpapi' in str(row.get('source') or '')
        for key, entry in (row.get('books') or {}).items():
            if sharp and key not in ('draftkings', 'fanduel'):
                continue
            if (key, sharp) not in newest or read >= newest[key, sharp][0]:
                newest[key, sharp] = (read, entry)
    found, ladders = {}, {}
    for (key, _), (read, entry) in sorted(newest.items(), key=lambda item: item[1][0]):
        for stat, players in (entry.get('markets') or {}).items():
            quote = next((q for who, q in players.items() if same_player(who, name)), None)
            if not quote or type(quote.get('line')) not in (int, float):
                continue
            if quote.get('alternates'):
                ladders[key, stat] = (read, quote['alternates'])
            found[key, stat] = {'key': key, 'book': title(key, entry), 'stat': stat, 'line': quote['line'],
                                'over': quote.get('over'), 'under': quote.get('under'), 'readAt': boxscores.stamp(read)}
    out = []
    for at, quote in found.items():
        # Only one feed carries alternates. A ladder keeps its own clock, and one left far behind its line is dropped.
        read, rungs = ladders.get(at) or (None, [])
        if read and gates.when(quote['readAt']) - read > FRESH:
            read, rungs = None, []
        out.append(dict(quote, alternates=rungs, ladderAt=boxscores.stamp(read) if read else None))
    return out


def priced(quote, side):
    value = quote.get(side)
    return type(value) in (int, float) and abs(value) >= 100 and type(quote.get('line')) in (int, float)


def gain(mine, other, side, stat):
    """Net chance the other offer adds at the same or an easier number, or None when its number is harder."""
    if not priced(mine, side) or not priced(other, side) or mine['line'] <= 0:
        return None
    easier = (mine['line'] - other['line']) * (1 if side == 'over' else -1)
    if easier < 0:
        return None
    worth = SLOPE.get(stat, .4) * easier / mine['line']
    return worth - (line_shop.implied(other[side]) - line_shop.implied(mine[side]))


def rung_offers(mine, other, side):
    """(our price, their price) at the shared number nearest ours, or None when no shared number is within NEAR of it.

    A one-sided number may be an alternate the feed called the main line (Jan 2: DraftKings' stored 119.5 -103 for Aiden
    Flora was its 120+ alternate; the real main was 102+). Its distance from another book's line proves nothing, so the
    two books are only compared where both price the same number."""
    ladders = [{rung['line']: rung for rung in (*(quote.get('alternates') or []), quote) if priced(rung, side)}
               for quote in (mine, other)]
    shared = [line for line in ladders[0].keys() & ladders[1].keys() if abs(line - mine['line']) <= NEAR * mine['line']]
    if not shared:
        return None
    at = min(shared, key=lambda line: (abs(line - mine['line']), line))
    return tuple({'book': quote.get('book'), 'line': at, side: ladder[at][side],
                  'readAt': quote.get('readAt') if at == quote['line'] else quote.get('ladderAt') or quote.get('readAt')}
                 for quote, ladder in zip((mine, other), ladders))


def better(mine, others, side, stat):
    """The stored offer that is clearly better than ours for this side, or None."""
    return (compared(mine, others, side, stat) or (None, None))[1]


def compared(mine, others, side, stat):
    """(our offer, the clearly better one) as they were compared: main lines, or one shared number when either is one-sided."""
    ranked = []
    for other in others:
        # Our own number may be given with only the side we bet; the stored quote says whether it has both.
        whole = not mine.get('oneSided') and not one_sided(other)
        pair = (mine, other) if whole else rung_offers(mine, other, side)
        net = gain(*pair, side, stat) if pair else None
        if net is not None and net >= MATERIAL:
            ranked.append((net, len(ranked), pair))
    return max(ranked)[2] if ranked else None


def fresh(quote, now):
    return timedelta(minutes=-1) <= now - gates.when(quote['readAt']) <= FRESH


def clock(value):
    return f"{gates.when(value).astimezone(gates.EASTERN):%a %-I:%M %p} ET"


def describe(quote, side):
    alone = one_sided(quote)
    label = f'{alone}, unconfirmed main line, ' if alone and 'under' in quote and 'over' in quote else ''
    return f"{line_shop.describe(quote, side)} ({label}read {clock(quote['readAt'])})"


def warnings(offers, stat):
    """Plain words when one book's main number is clearly the wrong one to take, for each side."""
    out = []
    for side in ('over', 'under'):
        usable = [o for o in offers if priced(o, side)]
        for mine in usable:
            found = compared(dict(mine, oneSided=bool(one_sided(mine))), [o for o in usable if o is not mine], side, stat)
            if not found:
                continue
            ours, beat = found
            if beat in usable:
                harder = [o['line'] > mine['line'] if side == 'over' else o['line'] < mine['line']
                          for o in usable if not one_sided(o)]
                word = 'THE WORST NUMBER' if not any(harder) else 'NOT THE BEST NUMBER'
                out.append(f'{word} for the {side}: {describe(mine, side)}. {describe(beat, side)} is clearly better.')
            else:
                out.append(f'WORSE PRICE at the same number for the {side}: {describe(ours, side)}. '
                           f'{describe(beat, side)} is clearly better.')
    return out


def lines(offers, side):
    """Every fresh stored book for our side, best number first, for the private preview."""
    usable = [o for o in offers if priced(o, side)]
    return [describe(o, side) for o in sorted(usable, key=lambda o: (o['line'] if side == 'over' else -o['line'],
                                                                     line_shop.implied(o[side])))]


def refusal(mine, offers, side, stat, reason=None):
    """Hold an unposted play whose side is clearly better at another stored book, unless the spec explains it."""
    stored = next((o for o in offers if o.get('book') == mine.get('book') and o.get('line') == mine.get('line')), {})
    mine = dict(mine, alternates=stored.get('alternates') or [], ladderAt=stored.get('ladderAt'), oneSided=bool(stored and one_sided(stored)))
    beat = better(mine, [o for o in offers if o.get('book') != mine.get('book')], side, stat)
    if not beat or (isinstance(reason, str) and len(reason.strip()) >= 20):
        return None
    return (f"Another stored book is clearly better for this side: {describe(beat, side)} against our "
            f'{line_shop.describe(mine, side)}. Find out what that book knows, then re-rank or pass. To post ours anyway, '
            f'add "{REASON}" to the spec (20 characters or more) saying why our number is still right; it stays private')
