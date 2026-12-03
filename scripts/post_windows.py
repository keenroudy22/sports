"""Shared, owner-approved X windows. Pure time math, no posting or feeds."""
import hashlib
import os
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo('America/New_York')
LEAD = timedelta(minutes=45)
SPACING = timedelta(minutes=20)
SOON = timedelta(minutes=2)
DISCORD_PLAY_LEAD = timedelta(minutes=15)
SAME_CYCLE_FROM = datetime(2026, 11, 12, 18, 6, tzinfo=timezone.utc)
DISCORD_AT_ONCE_FROM = datetime(2026, 12, 2, 20, tzinfo=timezone.utc)
DISCORD_DELIVERY_CADENCE = timedelta(minutes=5)
LATE_CARD_X_DELAY = timedelta(minutes=10)
LATE_CARD_LEAD = timedelta(minutes=15)
EARLY_FROM = date(2026, 10, 21)


def instant(value):
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace('Z', '+00:00'))


def discord_play_lead(now):
    return timedelta(0) if instant(now) >= SAME_CYCLE_FROM else DISCORD_PLAY_LEAD


def nba_discord_ready(now, due):
    """When a new NBA play may reach Discord.

    Members get the whole card as soon as it is chosen, then X spreads it out. Dec 2: three straights reached Discord
    at 12:17 and the last two waited for their X slots, so one missed Discord when its price moved in between.
    """
    current = instant(now)
    return current if current >= DISCORD_AT_ONCE_FROM else max(current, instant(due) - discord_play_lead(now))


def international(league, kickoff):
    local = instant(kickoff).astimezone(EASTERN)
    return local.hour * 60 + local.minute < 10 * 60 + 30


def opens(league, kickoff):
    local = instant(kickoff).astimezone(EASTERN)
    hour, minute = (8, 30) if international(league, kickoff) else (9, 30)
    if league in ('NFL', 'CFB') and local.date() >= EARLY_FROM:
        hour, minute = 6, 45
    return local.replace(hour=hour, minute=minute, second=0, microsecond=0).astimezone(timezone.utc)


def target(league, kickoff):
    start = instant(kickoff)
    return opens(league, start)


def private_play_target(league, kickoff, pick):
    """NBA tickets open at 6:45 like football; NBA straights keep the 9:30 target.

    A stored-price ticket's quote lasts two hours. Admitted at 7:00 against a 9:30 target it expired
    unposted every morning (Dec 1 and 2) and the desk had to build it again at whatever price was left.
    """
    local = instant(kickoff).astimezone(EASTERN)
    if (local.date() >= date(2026, 11, 27) and league == 'NBA'
            and pick.get('selectionMethod') in ('sourced-prop-ticket-v1', 'stored-price-ticket-v1')
            and pick.get('family') == 'NBA-alts'):
        return local.replace(hour=6, minute=45, second=0, microsecond=0).astimezone(timezone.utc)
    return target(league, kickoff)


def public_release_open(now, target_time):
    """Discord/site can release when the morning opens; X spacing is separate."""
    return instant(now) >= instant(target_time) - discord_play_lead(now)


def play_due(now, target_time, discord_sent_at=None):
    """Reuse the real Discord lead on retries."""
    start = instant(now)
    discord_at = instant(discord_sent_at) if discord_sent_at else start
    return max(instant(target_time), start + SOON, discord_at + discord_play_lead(now))


def jitter(post_id):
    """Stable zero-to-six-minute shift, so posts do not read like a clocked bot."""
    return timedelta(minutes=int(hashlib.sha1(str(post_id).encode('utf-8')).hexdigest(), 16) % 7)


def play_gap(post_id):
    """The wait after the post before this one: 10 to 18 minutes, different for every play.

    Owner, Dec 2: "I dont want people to catch on to when we post plays." That day's five
    straights went out exactly twenty minutes apart, to the second. The play's own id sets the
    gap, so a retry keeps the same slot while tomorrow's plays get different ones.
    """
    value = int(hashlib.sha1(f'gap:{post_id}'.encode('utf-8')).hexdigest(), 16)
    return timedelta(minutes=10 + value % 8, seconds=(value // 8) % 60)


def uneven(key, minutes):
    """A stable wait of up to `minutes`, to the second, for posts that go out every day.

    The recap went out at 6:45:00 and the menu at 10:20:00 every single morning. The date in
    the key moves them around; a retry on the same day keeps the same time.
    """
    value = int(hashlib.sha1(f'uneven:{key}'.encode('utf-8')).hexdigest(), 16)
    return timedelta(minutes=value % minutes, seconds=(value // minutes) % 60)


def delivery_ready(now):
    """First twenty-minute X slot with time for the delivery worker."""
    earliest = instant(now).astimezone(timezone.utc) + discord_play_lead(now) + DISCORD_DELIVERY_CADENCE + SOON
    tick = int(SPACING.total_seconds())
    return datetime.fromtimestamp(((int(earliest.timestamp()) + tick - 1) // tick) * tick, tz=timezone.utc)


def late_card_due(now):
    """Recovery slot for an already chosen play whose required card became live late.

    Discord is released immediately by the normal mirror and X follows roughly ten
    minutes later. This is not an admission window for a new play.
    """
    value = instant(now).astimezone(timezone.utc) + LATE_CARD_X_DELAY
    return value.replace(second=0, microsecond=0) + (timedelta(minutes=1) if value.second or value.microsecond else timedelta())


def late_card_reachable(kickoff, now):
    return late_card_due(now) <= instant(kickoff) - LATE_CARD_LEAD


def deadline(league, kickoff, now, replacement=False, late_admission=True):
    """Late same-day football admissions keep a real Discord lead and 15 minutes before kickoff.

    A play admitted after its morning target uses the next free slot.  The old
    primetime-only exception left otherwise valid noon plays with ``no X
    window`` at the 11:45 recheck.  Replacements retain the ordinary deadline;
    they need the longer last-look path rather than fresh admission.
    """
    start, current = instant(kickoff), instant(now)
    local_start, local_now = start.astimezone(EASTERN), current.astimezone(EASTERN)
    enabled = os.environ.get('KEENROUDY_LATE_PRIMETIME_WINDOW', '1').strip().lower() not in ('0', 'false', 'off', 'no')
    late = (enabled and late_admission and not replacement and league == 'NFL'
            and local_start.date() == local_now.date() and current >= target(league, start))
    return start - (LATE_CARD_LEAD if late else LEAD)


def reachable(league, kickoff, now, occupied=0, replacement=False, late_admission=True):
    return max(target(league, kickoff) + SPACING * occupied, delivery_ready(now)) <= \
        deadline(league, kickoff, now, replacement, late_admission)
