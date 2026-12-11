"""Prospective social presentation only; private Climb accounting stays in dollars."""
import math
from datetime import datetime, timezone
import staking

EFFECTIVE = datetime(2026, 10, 25, tzinfo=timezone.utc)


def active(pick):
    for key in ('settledAt', 'publishedAt'):
        try:
            when = datetime.fromisoformat(str(pick.get(key)).replace('Z', '+00:00'))
            if when.tzinfo and when >= EFFECTIVE:
                return True
        except (ValueError, TypeError):
            pass
    return False


def hide_climb_amounts(pick):
    """Keep personal wagering amounts off prospective social Climb artwork and copy."""
    # Owner, Dec 7, asked before the launch: the public Christmas Tasting Menu shows its dollars ($50 to $500),
    # this challenge only. Its steps carry a course name; every other Climb and every straight stays in units.
    # Owner, Dec 11: Low & Slow (run 7, $50 to $1,000 by Christmas Day) is public in dollars exactly like the
    # Tasting Menu; its steps carry "Hour N" or "Done" in the same course field.
    if (pick.get('ladder') or {}).get('course'):
        return False
    from result_display import DAILY_RECAP_ONLY_FROM, EASTERN
    value = (pick.get('correctedAt') or pick.get('publishedAt') or pick.get('firstKickoff')
             or pick.get('kickoff') or pick.get('quotedAt'))
    if not value:
        return False
    try:
        instant = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return False
    return instant.tzinfo is not None and instant.astimezone(EASTERN).date() >= DAILY_RECAP_ONLY_FROM


def low_slow(info):
    """A Low & Slow cook (ladder.LOW_SLOW_RUN, run 7 on, with its Hour/Done name), from a rung's ladder terms."""
    info = info or {}
    try:
        return int(info.get('run') or 0) >= 7 and bool(info.get('course'))
    except (TypeError, ValueError):
        return False


def label(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError('Social units require a known nonnegative amount')
    return f'{value:.2f}'.rstrip('0').rstrip('.') + 'u'


def climb(value):
    # This conversion is the existing exposure rule, never a new starting stake.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('Climb amount unavailable')
    return label(value / staking.OWNER_UNIT)
