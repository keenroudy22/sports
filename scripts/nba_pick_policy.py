"""Prospective owner-directed NBA picks; historical trial terms stay frozen."""
from datetime import datetime, timezone

EFFECTIVE = datetime(2026, 10, 28, 18, 42, 40, tzinfo=timezone.utc)


def active(now=None):
    return (now or datetime.now(timezone.utc)) >= EFFECTIVE


def label(now=None):
    return 'NBA Picks' if active(now) else 'NBA Trial'


# Owner, Nov 30 (later): the owner pulled these three from X and removed them from the record entirely. The
# ledger rows stay (append-only); every reader skips them, so they are never graded, counted or shown.
OWNER_WITHDRAWN = frozenset({'NBA-reviewed-401910066-5105623-pts-under-dk',
                             'NBA-reviewed-401910064-3202-reb-under-dk',
                             'NBA-reviewed-401910065-4873153-pts-under-dk',
                             # The morning lotto built from the day's straights; replaced by the +402 parlay.
                             'NBA-2026-11-30-fun-27551e4debec',
                             # Climb run 6 step 1, started by the desk before the owner was ready (Secret Santa first).
                             'NFL-2026-W12-ladder-1130-c6s1-dk'})

# Owner, Nov 30: posted plays that failed the new pick checks. They stay public and graded as posted, and
# each may be replaced the same day, in its own game, over the ordinary NBA cap.
REPLACED = {'2026-11-30': frozenset({'NBA-reviewed-401910066-5105623-pts-under-dk',
                                     'NBA-reviewed-401910064-3202-reb-under-dk',
                                     'NBA-reviewed-401910065-4873153-pts-under-dk'})}


def daily_cap(now):
    return 5 if active(now) else 1
