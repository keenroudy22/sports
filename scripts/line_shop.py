"""Line shopping across the books we capture: which offer pays best for the same play? (owner, Dec 1)

The owner: "You need to check other markets for better lines." DraftKings had Kelly Oubre Jr.
over 11.5 points at -102 while FanDuel had over 10.5 at -128, and DraftKings had Ayo Dosunmu
over 20.5 at -111 while FanDuel had over 19.5 at the same -111.

First, plain dominance: the same price at an easier number, or a better price at the same
number, always wins (Dosunmu over 19.5 -111 beats over 20.5 -111 even when the two books
disagree about him). Otherwise each line's chance is the no-vig price at that line, averaged
over the books quoting it, and an offer's value is that chance times its payout minus the
stake: the market's own prices decide whether an easier number is worth the extra juice.
No model and no projection, only captured sportsbook prices.
"""
from collections import defaultdict

# Within one cent per dollar staked, the book the desk chose stands; this only catches a
# clearly better number, never noise between two near-identical offers.
TOLERANCE = 0.01

# Owner, Dec 8: "these +money lines seem wrong a lot." Plus-money straights went 1-10 from Nov 29
# to Dec 7 (25-43, -14.5u all season) while -101 and shorter went 23-12. Paused until the weekly
# review shows a fix; parlay and Daily Double legs have their own price windows.
PLUS_MONEY_PAUSE = ('Plus-money straights are paused (owner, Dec 8: 1-10 since Nov 29). '
                    '{odds} is out; post this play only at -101 or shorter, or pick another play')


def plus_money_refusal(odds):
    """The refusal text when a straight's price is even money or longer, else None."""
    if isinstance(odds, (int, float)) and (odds >= 100 or odds == -100):
        return PLUS_MONEY_PAUSE.format(odds=f'{int(odds):+d}')
    return None


def implied(odds):
    return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)


def decimal(odds):
    return 1 + (odds / 100 if odds > 0 else 100 / -odds)


def _price(offer, side):
    value = offer.get(side)
    return value if type(value) in (int, float) and abs(value) >= 100 else None


def two_sided(offer):
    return _price(offer, 'over') is not None and _price(offer, 'under') is not None \
        and type(offer.get('line')) in (int, float)


def values(offers, side):
    """[(value per unit staked, offer)] for every two-sided offer, by the market's own prices."""
    usable = [o for o in offers if two_sided(o)]
    chance = defaultdict(list)
    for o in usable:
        over, under = implied(o['over']), implied(o['under'])
        chance[o['line']].append(over / (over + under))
    out = []
    for o in usable:
        over = sum(chance[o['line']]) / len(chance[o['line']])
        p = over if side == 'over' else 1 - over
        out.append((p * decimal(o[side]) - 1, o))
    return out


def dominates(a, b, side):
    """``a`` is at least as easy a number at at least as good a price as ``b``, and better in one."""
    if _price(a, side) is None or _price(b, side) is None:
        return False
    easier = a['line'] <= b['line'] if side == 'over' else a['line'] >= b['line']
    pays, costs = decimal(a[side]), decimal(b[side])
    return easier and pays >= costs and (a['line'] != b['line'] or pays > costs)


def _ranked(offers, side):
    """[(value or None, offer)] for the offers no other offer dominates, best first."""
    open_ = [o for o in offers if _price(o, side) is not None and type(o.get('line')) in (int, float)
             and not any(dominates(x, o, side) for x in offers if x is not o)]
    valued = {id(o): v for v, o in values(offers, side)}
    return sorted(((valued.get(id(o)), o) for o in open_),
                  key=lambda pair: float('inf') if pair[0] is None else -pair[0])


def better(chosen, offers, side, tolerance=TOLERANCE):
    """The offer that clearly beats ``chosen`` for this side, or None.

    ``chosen`` must be one of ``offers`` (by identity). A dominating offer always wins.
    Otherwise both must be two-sided to be valued, and the winner must clear the tolerance.
    """
    if not any(o is chosen for o in offers):
        return None
    beating = [o for o in offers if o is not chosen and dominates(o, chosen, side)]
    if beating:
        return _ranked(beating, side)[0][1]
    mine = next((v for v, o in values(offers, side) if o is chosen), None)
    ranked = [(v, o) for v, o in _ranked(offers, side) if v is not None]
    if mine is None or not ranked:
        return None
    value, top = ranked[0]
    return top if top is not chosen and value > mine + tolerance else None


def best(offers, side, prefer=('DraftKings',), tolerance=TOLERANCE):
    """The best offer: never a dominated one; within the tolerance of the best, the preferred book stands."""
    ranked = _ranked(offers, side)
    if not ranked:
        return None
    top = ranked[0][0]
    if top is None:
        return next((o for _, o in ranked if o.get('book') in prefer), ranked[0][1])
    return next((o for v, o in ranked if v is not None and v >= top - tolerance and o.get('book') in prefer),
                ranked[0][1])


def describe(offer, side):
    return f"{offer['book']} {side} {offer['line']:g} {int(offer[side]):+d}"
