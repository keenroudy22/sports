"""Private, cached-only desk health. No provider calls, public payload or secrets.

This module emits a small allowlisted summary rather than copying logs, webhook
responses or post bodies. A refresh age is observation age, never feed latency.
"""
import argparse
import fcntl
import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import gates
import odds_api
import payload_budget
import quota

ROOT = Path(__file__).resolve().parents[1]
CONF = Path.home() / '.config/keenroudy'
LOGS = Path.home() / 'Library/Logs/KeenRoudy'
LEAGUES = ('NBA', 'WNBA', 'CBB', 'MLB', 'NHL', 'EPL', 'MLS')
RELIABILITY_DAYS = 56
OPERATIONAL_PROOF_DAYS = 7
OPERATIONAL_MIN_WINDOWS = 46
OPERATIONAL_MIN_FRESH_PERCENT = 90
JSON_LIMIT = 8 * 1024 * 1024
# The full-season football slate includes stored forecasts for nearly 1,000
# games. Give this known input its own bound without widening private readers.
SLATE_LIMIT = 32 * 1024 * 1024
SOURCE_LIMITS = {'Football schedule': 360, 'Injury context': 360, 'Multi-sport snapshots': 360,
                 **{f'{league} score snapshot': 360 for league in LEAGUES},
                 'NFL multi-book prices': 240, 'CFB multi-book prices': 240, 'Sharp prop capture': 240}
SOURCE_STATES = ('fresh', 'stale', 'failed', 'unknown', 'invalid')
DELIVERY_FIELDS = ('queued', 'xOverdue', 'xFailed', 'discordOverdue', 'discordFailed',
                   'withheld', 'xConfirmed', 'discordConfirmed', 'heldCaptions')
COHORT_OUTCOMES = ('confirmed', 'recordedFailure', 'overdueUnconfirmed', 'pending', 'unknown')
COHORT_EXCLUSIONS = ('withheld', 'cancelled', 'unknownEligibility')
PAYLOAD_PATHS = {
    'lazy-more-gzip': 'site/app-more.js',
    'lazy-player-gzip': 'site/app-player.js',
    'lazy-games-gzip': 'site/app-games.js',
    'lazy-football-game-gzip': 'site/app-football-game.js',
    'today': 'site/data/app/today.json',
    'lines-NFL': 'site/data/app/lines-NFL.json',
    'lines-CFB': 'site/data/app/lines-CFB.json',
    'cfb-teams': 'site/data/app/teams/CFB.json',
    'cfb-defense': 'site/data/app/teams/CFB-defense.json',
    'trends-index': 'site/data/app/trends/index.json',
    'trends-monolith': 'site/data/app/trends.json',
}


def read(path, max_bytes=JSON_LIMIT):
    try:
        if Path(path).stat().st_size > max_bytes:
            return {}
        with Path(path).open('rb') as stream:
            content = stream.read(max_bytes + 1)
        if len(content) > max_bytes:
            return {}
        value = json.loads(content.decode('utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def moment(value):
    try:
        result = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return result.astimezone(timezone.utc) if result.tzinfo else None
    except (ValueError, TypeError):
        return None


def stamp(value):
    parsed = moment(value)
    return gates.stamp(parsed) if parsed else None


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 10**9 else None


def payload_path(detail):
    parts = str(detail).split(':')
    if parts[0] == 'trend-shard' and len(parts) > 1:
        return f'site/data/app/trends/{parts[1]}'
    if parts[0] == 'shell' and len(parts) > 1:
        return f'site/{parts[1]}'
    if parts[0] == 'shell-gzip':
        return 'hosted shell (site/index.html + site/app.css + site/app.js)'
    return PAYLOAD_PATHS.get(parts[0], parts[0])


def source(name, observed, now, hours, required=False, failed=False):
    seen = moment(observed)
    age = (now - seen).total_seconds() if seen else None
    state = 'unknown' if age is None else 'invalid' if age < -60 else 'stale' if age > hours * 3600 else 'fresh'
    if failed:
        state = 'failed'
    return {'name': name, 'state': state, 'observedAt': stamp(observed),
            'ageMinutes': round(max(0, age) / 60) if age is not None else None,
            'maxAgeMinutes': hours * 60, 'requiredNow': required}


def half_hour(now):
    utc = now.astimezone(timezone.utc)
    return utc.replace(minute=utc.minute // 30 * 30, second=0, microsecond=0)


def reliability_sample(data, now):
    """Allowlisted prospective observation; never accept a replay as today's evidence."""
    checked = moment(data.get('checkedAt'))
    if data.get('mode') != 'private-cached-only' or not checked or not 0 <= (now - checked).total_seconds() <= 300:
        return None
    checks = data.get('sources') or []
    if (not isinstance(checks, list) or any(not isinstance(row, dict) for row in checks) or
            len(checks) != len(SOURCE_LIMITS) or {row.get('name') for row in checks} != set(SOURCE_LIMITS)):
        return None
    states = {}
    for row in checks:
        if not isinstance(row.get('requiredNow'), bool) or row.get('maxAgeMinutes') != SOURCE_LIMITS[row['name']]:
            return None
        state = row.get('state')
        states[row['name']] = state if state in SOURCE_STATES else 'unknown'
        if not row['requiredNow']:
            states[row['name']] = 'not-required'
    codes = {row.get('code') for row in data.get('issues') or []}
    desk = data.get('desk') or {}
    desk_state = ('failed' if 'desk-failed' in codes else 'unknown' if
                  'desk-missing' in codes or desk.get('outcome') != 'ok' else
                  'late' if 'desk-late' in codes else 'ok')
    decision = desk.get('selection')
    if desk_state not in ('ok', 'late') or decision not in ('published', 'no-new-play'):
        decision = 'unknown'
    deliveries = (data.get('deliveriesLast48h') or {}) if data.get('deliveryLogState') == 'available' else {}
    return {'window': gates.stamp(half_hour(checked)), 'observedAt': gates.stamp(checked),
            'sources': states, 'desk': desk_state, 'selection': decision,
            'deliverySnapshot48h': {key: number(deliveries.get(key)) for key in DELIVERY_FIELDS}}


def reliability_view(journal, now=None):
    """Daily sampled evidence, not an uptime, delivery-success or readiness claim.

    Required unknowns remain in the freshness denominator. Optional sources are
    excluded. Missing monitor windows have unknown eligibility, so show them as
    coverage gaps rather than inventing source checks or successful observations.
    """
    now = now or datetime.now(timezone.utc)
    samples = journal.get('samples') or []
    if not samples:
        return {'state': 'not-started', 'days': [], 'observedWindows': 0, 'eligibleSourceChecks': 0,
                'fresh': 0, 'freshPercent': None, 'readiness': 'not-assessed',
                'operationalProof7d': operational_proof([], now)}
    days = {}
    for sample in samples:
        day = moment(sample['window']).astimezone(gates.EASTERN).date().isoformat()
        if day not in days:
            days[day] = {'date': day, 'observedWindows': 0, 'eligibleSourceChecks': 0,
                         **{state: 0 for state in SOURCE_STATES}, 'notRequired': 0,
                         'desk': {state: 0 for state in ('ok', 'late', 'failed', 'unknown')}}
        row = days[day]
        row['observedWindows'] += 1
        for state in sample['sources'].values():
            if state == 'not-required':
                row['notRequired'] += 1
            else:
                row['eligibleSourceChecks'] += 1
                row[state] += 1
        row['desk'][sample['desk']] += 1
        # These are last-seen snapshots, not additive event or play counts.
        row['latestSelection'] = sample['selection']
        row['latestDeliverySnapshot48h'] = sample['deliverySnapshot48h']
    for row in days.values():
        row['freshPercent'] = round(100 * row['fresh'] / row['eligibleSourceChecks'], 2) if row['eligibleSourceChecks'] else None
    current = half_hour(now)
    first = moment(samples[0]['window'])
    expected = max(0, int((current - first).total_seconds() // 1800))
    if any(moment(sample['window']) == current for sample in samples):
        expected += 1  # Include the current partial window only once actually observed.
    eligible = sum(row['eligibleSourceChecks'] for row in days.values())
    fresh = sum(row['fresh'] for row in days.values())
    day_rows = list(days.values())
    return {'state': 'collecting', 'startedAt': journal['startedAt'],
            'retainedFrom': samples[0]['observedAt'], 'lastObservedAt': samples[-1]['observedAt'],
            'retentionDays': RELIABILITY_DAYS, 'daysObserved': len(days),
            'observedWindows': len(samples), 'expectedWindowsSinceRetainedStart': expected,
            'unobservedWindows': max(0, expected - len(samples)),
            'eligibleSourceChecks': eligible, 'fresh': fresh,
            'freshPercent': round(100 * fresh / eligible, 2) if eligible else None,
            'readiness': 'not-assessed', 'operationalProof7d': operational_proof(day_rows, now),
            'days': day_rows}


def operational_proof(days, now):
    """Seven completed Eastern days of operations, never model validation.

    This is deliberately strict and descriptive. Missing monitor coverage,
    stale required sources, an unknown desk decision, or unclear delivery
    evidence stays a recorded gap rather than becoming a successful day.
    """
    today = now.astimezone(gates.EASTERN).date()
    expected = [(today - timedelta(days=offset)).isoformat()
                for offset in range(OPERATIONAL_PROOF_DAYS, 0, -1)]
    by_date = {row.get('date'): row for row in days if isinstance(row, dict)}
    proof_days = []
    for day in expected:
        row = by_date.get(day)
        reasons = []
        if row is None:
            reasons.append('no observed monitor evidence')
            proof_days.append({'date': day, 'passed': False, 'reasons': reasons})
            continue
        if row.get('observedWindows', 0) < OPERATIONAL_MIN_WINDOWS:
            reasons.append(f"only {row.get('observedWindows', 0)}/{OPERATIONAL_MIN_WINDOWS} required monitor windows")
        if row.get('freshPercent') is None or row['freshPercent'] < OPERATIONAL_MIN_FRESH_PERCENT:
            reasons.append(f"required-source freshness {row.get('freshPercent')}% below {OPERATIONAL_MIN_FRESH_PERCENT}%")
        desk = row.get('desk') or {}
        for state in ('late', 'failed', 'unknown'):
            if desk.get(state, 0):
                reasons.append(f"{desk[state]} desk {state} observation(s)")
        if row.get('latestSelection') not in ('published', 'no-new-play'):
            reasons.append('latest selection outcome unknown')
        delivery = row.get('latestDeliverySnapshot48h') or {}
        for key, label in (('xOverdue', 'X overdue'), ('xFailed', 'X failed'),
                           ('discordOverdue', 'Discord overdue'), ('discordFailed', 'Discord failed')):
            value = delivery.get(key)
            if value is None:
                reasons.append(f'{label} evidence unknown')
            elif value:
                reasons.append(f'{label}: {value}')
        proof_days.append({'date': day, 'passed': not reasons, 'reasons': reasons,
                           'observedWindows': row.get('observedWindows'),
                           'freshPercent': row.get('freshPercent')})
    passed = sum(1 for row in proof_days if row['passed'])
    complete = all(row['date'] in by_date for row in proof_days)
    state = ('demonstrated' if passed == OPERATIONAL_PROOF_DAYS else
             'failures-recorded' if complete else 'collecting')
    return {'state': state, 'passedDays': passed, 'requiredDays': OPERATIONAL_PROOF_DAYS,
            'minimumObservedWindowsPerDay': OPERATIONAL_MIN_WINDOWS,
            'minimumRequiredSourceFreshPercent': OPERATIONAL_MIN_FRESH_PERCENT,
            'days': proof_days,
            'meaning': 'operational coverage and delivery evidence only; not betting-model validation'}


def reliability_history(path):
    """Reject unreadable/incompatible history; do not silently reset prior evidence."""
    path = Path(path)
    if not path.exists():
        return {}
    journal = read(path)
    samples = journal.get('samples')
    if (journal.get('version') != 1 or journal.get('sourceLimitsMinutes') != SOURCE_LIMITS or
            not moment(journal.get('startedAt')) or not isinstance(samples, list) or
            not samples or len(samples) > RELIABILITY_DAYS * 48 + 1):
        raise ValueError('reliability history unavailable or incompatible')
    previous = None
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError('invalid reliability sample')
        window, seen = moment(sample.get('window')), moment(sample.get('observedAt'))
        states = sample.get('sources') or {}
        deliveries = sample.get('deliverySnapshot48h')
        if (not window or not seen or half_hour(seen) != window or (previous and window <= previous) or
                set(sample) != {'window', 'observedAt', 'sources', 'desk', 'selection', 'deliverySnapshot48h'} or
                not isinstance(states, dict) or set(states) != set(SOURCE_LIMITS) or
                any(state not in (*SOURCE_STATES, 'not-required') for state in states.values()) or
                sample.get('desk') not in ('ok', 'late', 'failed', 'unknown') or
                sample.get('selection') not in ('published', 'no-new-play', 'unknown') or
                not isinstance(deliveries, dict) or set(deliveries) != set(DELIVERY_FIELDS) or
                any(value is not None and number(value) is None for value in deliveries.values())):
            raise ValueError('invalid reliability sample')
        previous = window
    return journal


def record_reliability(data, path, now=None):
    """Called under the existing monitor lock; one immutable sample per 30-minute window."""
    now = now or datetime.now(timezone.utc)
    path = Path(path)
    try:
        journal = reliability_history(path)
        sample = reliability_sample(data, now)
        if sample is None:
            return {**reliability_view(journal, now), 'recording': 'skipped-invalid-or-replayed-observation'}
        samples = journal.get('samples') or []
        if samples and moment(sample['window']) <= moment(samples[-1]['window']):
            return {**reliability_view(journal, now), 'recording': 'already-observed'}
        cutoff = half_hour(now) - timedelta(days=RELIABILITY_DAYS)
        samples = [row for row in samples if moment(row['window']) > cutoff] + [sample]
        journal = {'version': 1, 'startedAt': journal.get('startedAt') or sample['observedAt'],
                   'sourceLimitsMinutes': SOURCE_LIMITS, 'samples': samples}
        temporary = path.with_suffix('.tmp')
        with temporary.open('w', encoding='utf-8') as handle:
            temporary.chmod(0o600)  # Restrict the empty file before writing private evidence.
            handle.write(json.dumps(journal, separators=(',', ':')) + '\n')
        temporary.replace(path)
        return {**reliability_view(journal, now), 'recording': 'recorded'}
    except (OSError, ValueError, TypeError, KeyError):
        # Measurement failure must not change existing health alerts or erase history.
        return {'state': 'unavailable', 'readiness': 'not-assessed', 'days': [],
                'recording': 'local-history-needs-review'}


def held_captions(logs, day, posts):
    """Distinct still-unscheduled caption failures in today's log, no raw log text."""
    resolved = {str(p.get('id')) for p in posts if isinstance(p, dict)
                and (p.get('bufferPostId') or p.get('sentAt') or p.get('cancelledAt'))}
    try:
        with (Path(logs) / f'run-{day}.log').open('rb') as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - 1024 * 1024))
            text = handle.read().decode('utf-8', 'replace')
    except OSError:
        return 0
    ids = re.findall(r'buffer: ([^\n]{1,180}) held back, its text fails the post check: \d+ characters', text)
    return len(set(ids) - resolved)


def same_x_post(left, right, tweet_id):
    """Buffer may canonicalize twitter.com/handle to x.com/numeric-account.

    Keep both observed URLs intact; only a valid identical status ID can bridge
    aliases. A different post, host or missing ID remains unverified.
    """
    def identity(url):
        try:
            parsed = urlsplit(url)
            match = re.fullmatch(r'/(?:[^/]+|i/web)/status/(\d{8,30})/?', parsed.path)
            if (parsed.scheme == 'https' and parsed.hostname in ('x.com', 'twitter.com', 'www.x.com', 'www.twitter.com')
                    and not parsed.username and not parsed.password and match):
                return match[1]
        except (TypeError, ValueError):
            pass
        return None
    return bool(tweet_id and identity(left) == identity(right) == str(tweet_id))


def on_swipe(post, posts, now):
    try:
        import one_swipe
        return one_swipe.quiet(post, {'posts': posts}, now)
    except (OSError, KeyError, TypeError, ValueError):
        return False


def delivery(posts, now):
    counts = {'queued': 0, 'xOverdue': 0, 'xFailed': 0, 'discordOverdue': 0,
              'discordFailed': 0, 'withheld': 0, 'xConfirmed': 0, 'discordConfirmed': 0,
              'xMediaMissing': 0, 'xMediaUnverified': 0, 'xReceiptUnverified': 0, 'discordReceiptUnverified': 0,
              'discordMediaMissing': 0, 'discordMediaUnverified': 0}
    for p in posts:
        if not isinstance(p, dict):
            continue
        due, sent = moment(p.get('dueAt')), moment(p.get('sentAt'))
        mirror = p.get('discord') if isinstance(p.get('discord'), dict) else {}
        released = (moment(mirror.get('sentAt'))
                    if p.get('kind') == 'buffer:play' and mirror.get('state') == 'sent' else None)
        recent = max((v for v in (due, sent, released) if v), default=None)
        if not recent or recent < now - timedelta(hours=48) or recent > now + timedelta(days=8):
            continue
        if (p.get('precheck') or {}).get('result') == 'withheld':
            counts['withheld'] += 1
        if p.get('cancelledAt') or p.get('deletedAt'):
            continue
        if sent:
            if p.get('link') and p.get('tweetId'):
                counts['xConfirmed'] += 1
            else:
                counts['xReceiptUnverified'] += 1
            if p.get('card'):
                media = p.get('mediaReceipt') or {}
                if media.get('state') == 'missing':
                    counts['xMediaMissing'] += 1
                elif media.get('state') != 'attached' or (media.get('postUrl') != p.get('link')
                        and not same_x_post(media.get('postUrl'), p.get('link'), p.get('tweetId'))):
                    counts['xMediaUnverified'] += 1
        elif p.get('error'):
            counts['xFailed'] += 1
        elif on_swipe(p, posts, now):
            pass                        # it is on the day's swipe, or waiting for it (owner, Dec 21)
        elif (due or released) and (due or released) < now - timedelta(minutes=15):
            counts['xOverdue'] += 1
        elif p.get('bufferPostId'):
            counts['queued'] += 1
        mirror = p.get('discord') or {}
        if not isinstance(mirror, dict):
            continue
        if mirror.get('state') == 'sent':
            if mirror.get('messageId') or mirror.get('id'):
                counts['discordConfirmed'] += 1
            else:
                counts['discordReceiptUnverified'] += 1
            if mirror.get('image') and not mirror.get('attachmentReceipt'):
                counts['discordMediaMissing' if mirror.get('attachmentState') == 'missing'
                       else 'discordMediaUnverified'] += 1
        elif mirror.get('state') in ('failed', 'error') or mirror.get('error'):
            counts['discordFailed'] += 1
        elif mirror.get('state') == 'pending':
            ready = moment(mirror.get('readyAt')) or sent
            if ready and ready < now - timedelta(minutes=15):
                counts['discordOverdue'] += 1
    return counts


def result_timeliness(record, posts, now, *, individual_only=False):
    """Measure the saved final-observation-to-result-send delay.

    ``settledAt`` is the first durable observation that the game was final. It is
    the closest auditable final timestamp in the free feeds, so the outcome
    report names that limitation instead of inventing an exact stadium clock.
    Wins and honest near misses are expected to get an individual result post.
    """
    import receipts
    import result_display
    rows = record.get('picks') if isinstance(record, dict) else None
    if not isinstance(rows, list):
        return {'state': 'unknown', 'source': 'settledAt', 'eligible': 0, 'posted': 0,
                'within30Minutes': 0, 'over30Minutes': 0, 'pendingScheduled': 0, 'missing': 0,
                'latestMinutesFromFinalToPost': None, 'maxMinutesFromFinalToPost': None}
    sent, pending, originals, recap_sent = {}, {}, set(), {}
    suppressed_finals = set()
    for post in posts:
        if not isinstance(post, dict):
            continue
        key = str(post.get('id') or '')
        if (key.startswith('receipt:day:') and post.get('sentAt')
                and not post.get('cancelledAt') and not post.get('deletedAt')):
            for pick_id in post.get('resultPickIds') or []:
                recap_sent[str(pick_id)] = moment(post['sentAt'])
        if (post.get('sentAt') and post.get('tweetId') and not post.get('cancelledAt')
                and not post.get('deletedAt') and not key.startswith(('cashed:', 'burnt:'))):
            originals.add(key)
        for prefix in ('cashed:', 'burnt:'):
            if key.startswith(prefix):
                source_id = key[len(prefix):]
                if individual_only and post.get('deletedAt'):
                    suppressed_finals.add(source_id)
                if post.get('sentAt') and (not individual_only or (post.get('tweetId')
                        and not post.get('cancelledAt') and not post.get('deletedAt'))):
                    sent[source_id] = moment(post['sentAt'])
                    originals.add(source_id)
                elif (post.get('bufferPostId') and (not individual_only or not post.get('sentAt'))
                      and not any(post.get(field) for field in
                      ('cancelledAt', 'deletedAt', 'error')) and moment(post.get('dueAt'))):
                    pending[source_id] = moment(post['dueAt'])
                    originals.add(source_id)
    delays, missing, pending_scheduled, quote_blocked = [], 0, 0, []
    missing_ids = []
    cutoff = now - timedelta(hours=72)
    for pick in rows:
        if not isinstance(pick, dict) or not pick.get('posted') or not pick.get('settledAt'):
            continue
        settled = moment(pick['settledAt'])
        if not settled or not cutoff <= settled <= now:
            continue
        result = str(pick.get('result') or '').lower()
        if receipts.quiet_parlay_result(pick) or result_display.individual_final_suppressed(pick):
            continue
        eligible = result == 'win' or (individual_only and result in ('push', 'void')
                                       and (pick.get('selectionMethod') == 'sourced-prop-ticket-v1' or receipts.neutral_straight(pick)))
        if result == 'loss' and individual_only:
            eligible = True
        elif result == 'loss':
            actual, line = pick.get('actualValue'), pick.get('line')
            if isinstance(actual, (int, float)) and isinstance(line, (int, float)):
                market = str(pick.get('market') or pick.get('marketType') or '').lower()
                threshold = 1 if market in ('rec', 'receptions') else 2 if market in ('spread', 'total') else 3
                eligible = result_display.line_distance(pick, actual) <= threshold
        if not eligible:
            continue
        pick_id = str(pick.get('id') or '')
        if pick_id in suppressed_finals:
            continue
        if pick_id not in originals:
            quote_blocked.append(pick_id)
            continue
        delivered = sent.get(pick_id) or (None if individual_only else recap_sent.get(pick_id))
        if delivered is None:
            due = pending.get(str(pick.get('id') or ''))
            if due and due >= now - timedelta(minutes=15):
                pending_scheduled += 1
            else:
                missing += 1
                missing_ids.append(pick_id)
            continue
        delays.append(max(0, round((delivered - settled).total_seconds() / 60, 1)))
    return {'state': 'available', 'source': 'settledAt',
            'eligible': len(delays) + pending_scheduled + missing,
            'posted': len(delays), 'within30Minutes': sum(delay <= 30 for delay in delays),
            'over30Minutes': sum(delay > 30 for delay in delays),
            'pendingScheduled': pending_scheduled, 'missing': missing,
            'missingIds': missing_ids, 'quoteBlocked': len(quote_blocked), 'quoteBlockedIds': quote_blocked,
            'latestMinutesFromFinalToPost': delays[-1] if delays else None,
            'maxMinutesFromFinalToPost': max(delays) if delays else None}


def basketball_missing_originals(root, posts, now):
    """Find admitted basketball picks whose original delivery never got a receipt."""
    import cbb_picks
    import nba_trial_runtime

    missing = {}
    leagues = (
        ('NBA', 'nba-trial', 'buffer:nba-trial', 'nbaPick', nba_trial_runtime.public_rows),
        ('CBB', 'cbb-picks', 'buffer:cbb-pick', 'cbbPick', cbb_picks.public_rows),
    )
    for league, directory, kind, pick_flag, read_plays in leagues:
        confirmed = set()
        for entry in posts:
            if not isinstance(entry, dict) or entry.get('kind') != kind:
                continue
            if entry.get(pick_flag) is not True:
                continue
            at = moment(entry.get('sentAt'))
            if (at is not None and at <= now and entry.get('link') and entry.get('tweetId')
                    and not entry.get('deletedAt')):
                confirmed.add(entry.get('id'))
        for play in read_plays(root / 'data' / directory):
            admitted = moment(play.get('publishedAt'))
            kickoff = moment(play.get('kickoff'))
            pick_id = play.get('id')
            quote = (play.get('sourceReview') or {}).get('quote') or {}
            checked = moment(quote.get('checkedAt'))
            deadline = min(kickoff, checked + timedelta(hours=1)) if kickoff and checked else kickoff
            urgent = deadline and deadline <= now + timedelta(minutes=15)
            if (pick_id and kickoff and now - timedelta(hours=72) <= kickoff
                    and admitted and (admitted + timedelta(minutes=30) <= now or urgent)
                    and pick_id not in confirmed):
                attempts = [p for p in posts if p.get('id') == pick_id]
                held = next((p.get('cancelReason') or p.get('error') for p in reversed(attempts)
                             if p.get('cancelReason') or p.get('error')), None)
                public_discord = any((p.get('discord') or {}).get('state') == 'sent'
                                     and moment((p.get('discord') or {}).get('sentAt')) for p in attempts)
                expired = bool(deadline and deadline <= now)
                reason = held or 'Original X receipt missing; revalidate exact quote before recovery.'
                if expired:
                    reason = (held or 'Original X receipt missing; historical quote follow-up is blocked.') if public_discord else (
                        'Expired admission without confirmed X or Discord release; keep outside the public record and never publish retrospectively.')
                missing[pick_id] = {'league': league, 'kickoff': stamp(play['kickoff']),
                    'deadline': gates.stamp(deadline) if deadline else None,
                    'state': 'expired' if expired else 'held' if held else 'awaiting',
                    'publicDiscordConfirmed': bool(public_discord),
                    'recoveryAllowed': not expired,
                    'reason': reason}
    return missing


def basketball_final_timeliness(record, posts, now):
    """Measure individual Finals by the same IDs used by the NBA and CBB publishers."""
    import buffer_post
    import cbb_picks
    import nba_results
    import result_display

    by_id = {}
    for post in posts:
        if isinstance(post, dict) and post.get('id'):
            by_id.setdefault(post['id'], []).append(post)
    views = {}
    for league, field, result_key in (('NBA', 'nbaPicks', nba_results.key), ('CBB', 'cbbPicks', cbb_picks.result_key)):
        picks = record.get(field) if isinstance(record, dict) else None
        counts = dict(state='available' if isinstance(picks, list) else 'unknown',
                      within30Minutes=0, over30Minutes=0, pendingScheduled=0, missing=0, quoteBlocked=0)
        views[league] = counts
        if not isinstance(picks, list):
            continue
        for pick in picks:
            if not isinstance(pick, dict) or not pick.get('posted') or not pick.get('id'):
                continue
            if result_display.individual_final_suppressed(pick):
                continue
            settled = moment(pick.get('settledAt'))
            if not settled or not now - timedelta(hours=72) <= settled <= now:
                continue
            if pick.get('result') not in ('win', 'loss', 'push', 'void') or 'actual' not in pick:
                continue
            key = result_key(pick)
            available = [post for post in by_id.get(key, []) if not any(
                post.get(field) for field in ('cancelledAt', 'deletedAt', 'error'))]
            sent = [at for post in available if post.get('tweetId') and (at := moment(post.get('sentAt')))
                    and settled <= at <= now]
            if sent:
                bucket = 'within30Minutes' if min(sent) - settled <= timedelta(minutes=30) else 'over30Minutes'
            elif not buffer_post.quote_tweet_id({'posts': by_id.get(pick['id'], [])}, key):
                bucket = 'quoteBlocked'
            elif any(post.get('bufferPostId') and (due := moment(post.get('dueAt')))
                     and due >= now - timedelta(minutes=15) for post in available):
                bucket = 'pendingScheduled'
            else:
                bucket = 'missing'
            counts[bucket] += 1
    return views


def delivery_outcome(post, channel, now):
    """Current saved evidence only; never infer an actual publication minute."""
    mirror = post.get('discord')
    evidence = post if channel == 'x' else mirror if isinstance(mirror, dict) else {}
    sent_raw = evidence.get('sentAt')
    sent = moment(sent_raw)
    invalid_sent = bool(sent_raw) and (sent is None or sent > now)
    if invalid_sent:
        return 'unknown'
    # A later pull cannot erase a delivery that was already confirmed on this channel.
    if sent or (channel == 'discord' and evidence.get('state') == 'sent'):
        verified = (post.get('link') and post.get('tweetId')) if channel == 'x' else (evidence.get('messageId') or evidence.get('id'))
        return 'confirmed' if verified else 'unknown'
    precheck = post.get('precheck')
    if isinstance(precheck, dict) and precheck.get('result') == 'withheld':
        return 'withheld'
    for key in ('cancelledAt', 'deletedAt'):
        if post.get(key):
            value = moment(post[key])
            return 'cancelled' if value and value <= now else 'unknown'
    if channel == 'discord' and (not isinstance(mirror, dict) or not mirror):
        return 'unknownEligibility'
    if evidence.get('error') or (channel == 'discord' and evidence.get('state') in ('failed', 'error')):
        return 'recordedFailure'
    if channel == 'x':
        if not post.get('bufferPostId'):
            return 'unknownEligibility'
        ready = moment(post.get('dueAt'))
    else:
        if evidence.get('state') != 'pending':
            return 'unknownEligibility'
        ready_raw = evidence.get('readyAt') or post.get('sentAt')
        ready = moment(ready_raw)
        if ready_raw and ready is None:
            return 'unknown'
        # Receipt/news mirrors intentionally wait until X confirms. Not yet ready
        # is not a Discord failure, and dueAt is not an invented mirror deadline.
        if ready is None or ready > now:
            return 'pending'
    return 'overdueUnconfirmed' if ready and ready < now - timedelta(minutes=15) else 'pending'


def delivery_cohorts(book, now):
    """Distinct due-post cohorts, recomputed from the stored log, not added snapshots.

    A stable publication id defines one event per channel. Duplicate records with
    conflicting due times cannot be assigned to a cohort; conflicting outcomes
    become unknown eligibility. Missing identity/time coverage stays explicit.
    """
    if not isinstance(book, dict) or not isinstance(book.get('posts'), list):
        return {'state': 'unknown', 'cohorts': [], 'reason': 'stored-post-log-unavailable',
                'readiness': 'not-assessed'}
    groups, missing_identity, invalid_rows = {}, 0, 0
    for post in book['posts']:
        if not isinstance(post, dict):
            invalid_rows += 1
            continue
        identity = post.get('id')
        if not isinstance(identity, str) or not identity.strip():
            missing_identity += 1
            continue
        groups.setdefault(identity, []).append(post)
    placed, unknown_due = [], 0
    for posts in groups.values():
        times = {moment(post.get('dueAt')) for post in posts}
        if len(times) != 1 or None in times:
            unknown_due += 1
        else:
            placed.append((times.pop(), posts))
    cohorts = []
    for days in (7, 28):
        start = now - timedelta(days=days)
        rows = [(due, posts) for due, posts in placed if start <= due <= now]
        channels = {}
        for channel in ('x', 'discord'):
            counts = {key: 0 for key in (*COHORT_OUTCOMES, *COHORT_EXCLUSIONS)}
            conflicts = 0
            for _, posts in rows:
                outcomes = {delivery_outcome(post, channel, now) for post in posts}
                if len(outcomes) != 1:
                    conflicts += 1
                    outcome = 'unknownEligibility'
                else:
                    outcome = outcomes.pop()
                counts[outcome] += 1
            eligible = sum(counts[key] for key in COHORT_OUTCOMES)
            channels[channel] = {**counts, 'eligibleDue': eligible, 'duplicateConflicts': conflicts,
                                 'knownRowsClassified': not (invalid_rows or missing_identity or unknown_due or
                                                            counts['unknownEligibility'] or counts['unknown'])}
        cohorts.append({'days': days, 'fromAt': gates.stamp(start), 'throughAt': gates.stamp(now),
                        'duePosts': len(rows), 'duplicateRowsIgnored': sum(len(posts) - 1 for _, posts in rows),
                        'futureDuePostsExcluded': sum(due > now for due, _ in placed),
                        'olderDuePostsExcluded': sum(due < start for due, _ in placed), 'channels': channels})
    return {'state': 'partial' if invalid_rows or missing_identity or unknown_due else 'available',
            'readiness': 'not-assessed', 'unknownIdentityRows': missing_identity,
            'invalidRows': invalid_rows, 'unknownDueIdentities': unknown_due, 'cohorts': cohorts}


def opportunity_plan(slate, sports, now):
    """Seven actual Eastern dates, cached fixtures only, never selected bets."""
    start = now.astimezone(gates.EASTERN).date()
    dates = {(start + timedelta(days=i)).isoformat(): {} for i in range(7)}
    seen = set()
    rows = [(g.get('league'), g) for g in slate.get('games') or []]
    rows += [(league, g) for league, block in (sports.get('leagues') or {}).items()
             for g in block.get('games') or []]
    for league, game in rows:
        kickoff = moment(game.get('kickoff'))
        identity = (league, game.get('id'))
        if not league or not game.get('id') or identity in seen or not kickoff or kickoff <= now:
            continue
        day = kickoff.astimezone(gates.EASTERN).date().isoformat()
        if day not in dates or game.get('state') == 'post':
            continue
        seen.add(identity)
        dates[day][league] = dates[day].get(league, 0) + 1
    return [{'day': day, 'storedUpcomingGames': counts,
             'footballScreen': any(counts.get(league, 0) for league in ('NFL', 'CFB')),
             'nbaTrialScreen': bool(counts.get('NBA')),
             'climbResearchWindow': any(counts.get(league, 0) >= 2 for league in ('NFL', 'CFB'))}
            for day, counts in dates.items()]


def summary(root=ROOT, conf=CONF, logs=LOGS, now=None, book=None):
    now = now or datetime.now(timezone.utc)
    root, conf = Path(root), Path(conf)
    state = read(conf / 'status.json')
    post_book = book if book is not None else read(root / 'data/x-posted.json')
    posts = post_book.get('posts') or []
    posts = posts if isinstance(posts, list) else []
    issues = []

    def issue(code, label):
        issues.append({'code': code, 'message': label})

    finished = moment(state.get('finishedAt'))
    local = now.astimezone(gates.EASTERN)
    # Forty-five minutes allows the documented slot tolerance plus ordinary run time.
    expected = max(slot for delta in (-1, 0) for slot in gates.scheduled((local + timedelta(days=delta)).date())
                   if slot <= local - timedelta(minutes=45))
    if not state:
        issue('desk-missing', 'No cached desk-run status is available.')
    elif str(state.get('outcome', '')).startswith(('failed', 'crashed')):
        issue('desk-failed', 'The latest desk run failed; inspect its private log.')
    elif not finished or finished < expected or finished > now + timedelta(minutes=1):
        issue('desk-late', 'No completed desk run is recorded after the latest expected slot.')

    slate = read(root / 'site/data/slate.json', max_bytes=SLATE_LIMIT)
    active = set()
    for game in slate.get('games') or []:
        kickoff = moment(game.get('kickoff'))
        if game.get('league') in ('NFL', 'CFB') and game.get('state') == 'pre' and kickoff and now < kickoff <= now + timedelta(hours=6):
            active.add(game['league'])
    checks = [source('Football schedule', slate.get('updatedAt'), now, 6, True),
              source('Injury context', read(root / 'site/data/research-context.json').get('updatedAt'), now, 6, bool(active))]
    sports = read(root / 'site/data/sports.json')
    checks.append(source('Multi-sport snapshots', sports.get('updatedAt'), now, 6, True))
    for league in LEAGUES:
        block = (sports.get('leagues') or {}).get(league) or {}
        upcoming = any(moment(g.get('kickoff')) and now - timedelta(hours=5) < moment(g['kickoff']) < now + timedelta(hours=6)
                       for g in block.get('games') or [])
        checks.append(source(f'{league} score snapshot', block.get('lastSuccessfulAt'), now, 6,
                             upcoming, block.get('status') not in (None, 'ok')))
    odds = read(root / 'data/odds/status.json')
    for league in ('NFL', 'CFB'):
        checks.append(source(f'{league} multi-book prices', ((odds.get('leagues') or {}).get(league) or {}).get('lastAt'),
                             now, 4, league in active))
    checks.append(source('Sharp prop capture', read(root / 'data/prop-odds/sharp-status.json').get('at'), now, 4, bool(active)))
    nba_store=root/'data/nba-capture'
    nba_slate=read(nba_store/'slate.json')
    nba_games=nba_slate.get('games',[]) or ((sports.get('leagues') or {}).get('NBA') or {}).get('games',[])
    nba_nearby=any(moment(g.get('kickoff')) and now<moment(g['kickoff'])<=now+timedelta(hours=6)
                   for g in nba_games)
    nba_today=any(moment(g.get('kickoff')) and moment(g['kickoff']).astimezone(gates.EASTERN).date()==local.date()
                  for g in nba_games)
    nba_injuries=read(nba_store/'injuries-current.json');nba_official=nba_injuries.get('official') or {}
    # These prospective diagnostics must not change the frozen source family or
    # rewrite/reset its existing reliability journal.
    nba_checks=[]
    if nba_slate or nba_nearby:
        nba_checks.append(source('NBA injury context',nba_injuries.get('retrievedAt'),now,1,nba_nearby))
        nba_checks.append(source('NBA official availability',nba_official.get('reportedAt'),now,1,nba_nearby,
                                 nba_official.get('state')=='unavailable'))
    import nba_morning_health
    nba_morning=nba_morning_health.status(nba_store,now)
    issues.extend(nba_morning['issues'])
    if nba_today and local.hour>=9 and nba_morning['state']=='unavailable':
        issue('nba-morning-unknown','NBA morning capture evidence could not be verified; inspect the stored receipt.')
    for check in checks+nba_checks:
        if check['requiredNow'] and check['state'] != 'fresh':
            issue('source-' + check['name'], f"{check['name']} needs a freshness check before the nearby slate.")

    counts = delivery(posts, now)
    counts['heldCaptions'] = held_captions(logs, local.date().isoformat(), posts)
    labels = {'xOverdue': 'X delivery is overdue and unconfirmed.', 'xFailed': 'An X delivery has a recorded failure.',
              'discordOverdue': 'Discord delivery is overdue and unconfirmed.', 'discordFailed': 'A Discord delivery has a recorded failure.',
              'heldCaptions': 'Research copy was held for length and has not been queued.',
              'xMediaMissing': 'A Sent X post is missing its required image; inspect it without duplicating the post.',
              'xMediaUnverified': 'A Sent X post has no actual attachment receipt; card intent is not media proof.',
              'xReceiptUnverified': 'An X sent timestamp lacks its actual post URL or ID.',
              'discordReceiptUnverified': 'A Discord sent flag lacks its actual message ID.',
              'discordMediaMissing': 'Discord returned no durable card attachment; an external embed is not an uploaded attachment.',
              'discordMediaUnverified': 'A Discord card lacks an actual attachment receipt; inspect without resending.'}
    for field, label in labels.items():
        if counts[field]:
            issue('delivery-' + field, label)
    try:
        basketball_missing = basketball_missing_originals(root, posts, now)
    except (OSError, ValueError, TypeError, AttributeError):
        basketball_missing = None
        issue('basketball-originals-unavailable', 'Basketball original delivery could not be checked.')
    if basketball_missing:
        ids = ', '.join(sorted(basketball_missing))
        issue('basketball-originals-unconfirmed', f'Basketball picks without an original X receipt: {ids}.')
    record = read(root / 'site/data/app/record.json')
    import features, settlement_audit
    stat_drift = settlement_audit.drift(record.get('picks') or [],
                                       features.load(root=root / 'data/boxscores'))
    for mismatch in stat_drift:
        issue('settlement-stat-drift', f"{mismatch['id']}: settled {mismatch['settledValue']}, "
              f"current official box {mismatch['currentBoxValue']}; dated correction required.")
    result_speed = result_timeliness(record, posts, now)
    basketball_finals = basketball_final_timeliness(record, posts, now)
    if result_speed['state'] == 'available' and result_speed['missing']:
        issue('result-post-missing', f"{result_speed['missing']} settled win or near miss with a confirmed original X post has no individual Final in the last 72 hours.")
    if result_speed['state'] == 'available' and result_speed.get('quoteBlocked'):
        issue('result-quote-blocked', f"{result_speed['quoteBlocked']} settled result cannot be quoted because its original X delivery was never confirmed.")
    if result_speed['state'] == 'available' and result_speed['over30Minutes']:
        issue('result-post-late', f"{result_speed['over30Minutes']} football result(s) took more than 30 minutes from the stored final.")
    for league, finals in basketball_finals.items():
        for field, suffix, label in (
                ('missing', 'missing', 'missing an individual Final'),
                ('over30Minutes', 'late', 'posted over 30 minutes after the stored final'),
                ('quoteBlocked', 'quote-blocked', 'missing a confirmed original X post')):
            if finals[field]:
                issue(f'{league.lower()}-final-{suffix}', f"{finals[field]} {league} result(s) {label}.")
    watch = read(conf / 'live-watch.json')
    pilot = read(conf / 'live-progress.json')
    attempts = pilot.get('attempts') or []
    attempted = len(attempts)
    uncertain = any(not isinstance(a, dict) or a.get('state') != 'sent' for a in attempts)
    if attempted >= 3 or uncertain or pilot.get('reviewRequestedAt'):
        issue('pilot-review', 'The live-update pilot needs owner review before more sends.')
    usage = odds.get('usage') or {}
    used, remaining = number(usage.get('used')), number(usage.get('remaining'))
    verified = used is not None and remaining is not None and used + remaining == 500
    if verified and used >= 400:
        issue('odds-eighty-percent', 'The Odds API has used at least 80% of its 500 free credits.')
    if verified and remaining <= 48:
        issue('odds-reserve', 'The stored Odds API balance is near the protected free reserve.')
    projected = odds_api.capped_month_projection(odds, now) if verified else None
    if projected is not None and projected > 450:
        issue('odds-pace', 'The stored Odds API pace projects past 450 free credits this month.')
    request_counts = quota.monthly_counts(root / 'work/quota', now)
    buffer_used, buffer_limit = request_counts['buffer'], 3000
    try:
        journal=root/'work/quota/buffer.jsonl'
        buffer_rows=[json.loads(line) for line in journal.read_text().splitlines() if line.strip()] if journal.exists() else []
        observed=quota.observed_buffer_usage(root/'work/quota',buffer_rows,now)
        if observed is not None:
            buffer_used = observed
            buffer_limit = quota.observed_buffer_limit(root / 'work/quota')
            request_counts['bufferProviderConservative'] = observed
    except (OSError,ValueError,TypeError,quota.QuotaBlocked):
        issue('buffer-usage-review','Buffer usage observation needs review; publication stays fail-closed.')
    if buffer_used >= .8*buffer_limit:
        issue('buffer-api-pace', f'Counted Buffer requests reached 80% of the {buffer_limit:,}-request allowance.')
    try:
        sharp_rows = [json.loads(line) for line in (root / 'work/quota/sharp.jsonl').read_text().splitlines() if line.strip()]
        recent = sum(1 for row in sharp_rows if moment(row.get('at')) and
                     0 <= (now - moment(row['at'])).total_seconds() < 60)
        if recent >= 10:
            issue('sharp-minute-pace', 'SharpAPI used at least 10 of 12 free requests this minute.')
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    sgo_state = read(conf / 'sgo-shadow.json')
    sgo_usage = sgo_state.get('usage') or {}
    sgo_team_totals = sgo_state.get('teamTotals') or {}
    sgo_used = number(sgo_usage.get('usedBefore'))
    if sgo_usage.get('maximum') == 2500 and sgo_used is not None and sgo_used >= 1440:
        issue('sgo-evaluation-pace', 'SportsGameOdds used at least 80% of the 1,800-object evaluation stop.')
    official_unscheduled = int((state.get('x') or {}).get('officialUnscheduled') or 0)
    if official_unscheduled:
        issue('official-unscheduled', f'{official_unscheduled} official plays were not scheduled in the last run.')
    chosen_not_posted = int((state.get('x') or {}).get('chosenNotPosted') or 0)
    if chosen_not_posted:
        issue('chosen-not-posted', f'{chosen_not_posted} chosen plays have no scheduled delivery receipt.')
    private = read(conf / 'pending/play-releases.json')
    unresolved = [r for r in private.get('plays', []) if isinstance(r, dict)
                  and not any(r.get(k) for k in ('releasedAt', 'discordSentAt', 'publicPath'))]
    # A caption/role/price guard is an intentional safety outcome, not a delivery
    # backlog.  Keep it visible, but never describe it as waiting or delayed.
    safety_held = [r for r in unresolved if r.get('held')]
    waiting = [r for r in unresolved if not r.get('held')]
    delayed = [r for r in waiting if r.get('deliveryDelay') or
               (moment(r.get('admittedAt')) and now - moment(r['admittedAt']) >= timedelta(minutes=30))]
    if delayed:
        issue('private-release-delayed', f'{len(delayed)} privately admitted plays await delivery; not public plays or a no-selection day.')
    private_release = {'waiting': len(waiting), 'delayed': len(delayed),
                       'safetyHeld': len(safety_held),
                       'providerRetryAt': min((stamp(r['bufferRetryAt']) for r in waiting
                                               if moment(r.get('bufferRetryAt'))), default=None)}
    if (root / 'site/data/app').is_dir():
        try:
            payload = payload_budget.check(root / 'site')
            for warning in payload['warnings']:
                issue('payload-budget', f'{payload_path(warning)} is near or over its phone-first budget '
                      f'({warning}); publishing remains available.')
            for failure in payload['issues']:
                issue('payload-budget-hosted-shell', f'{payload_path(failure)} fails the hosted publish budget '
                      f'({failure}); the next deployment would stop.')
        except (OSError, ValueError, TypeError):
            issue('payload-budget-unknown', 'Public payload sizes could not be checked from the cached site build.')
    review_health = {'state': 'unknown'}
    review_paths = sorted(Path(logs).glob('review-routing-????-??-??.json'))
    if review_paths:
        review_path = review_paths[-1]
        reviewed = read(review_path)
        stats = reviewed.get('localCalls') or {}
        failed_summary = reviewed.get('summaryAvailable') is False or (
            reviewed.get('engine') == 'local' and (stats.get('calls') or 0) > 0
            and (stats.get('failures') or 0) >= stats['calls'])
        review_health = {'state': 'failed' if failed_summary else 'recorded',
                         'date': review_path.stem.removeprefix('review-routing-'),
                         'engine': reviewed.get('engine'), 'failures': stats.get('failures', 0)}
        if failed_summary:
            issue('weekly-summary-failed', 'The latest weekly model summary failed; the evidence packet is not a successful model review.')
    model_stats = (state.get('llm') or {}).get('calls') or {}
    model_calls = number(model_stats.get('calls'))
    model_failures = number(model_stats.get('failures'))
    if model_failures:
        issue('local-model-failed', f'{int(model_failures)} local-model calls failed in the latest run.')
    published = number(state.get('published')) if state.get('outcome') == 'ok' else None
    if published:
        selection = 'published'
    elif waiting:
        selection = 'awaiting-delivery'
    elif safety_held:
        selection = 'held-for-review'
    elif published is None:
        selection = 'unknown'
    else:
        selection = 'no-new-play'
    prior_day = (local.date() - timedelta(days=1)).isoformat()
    recap = next((post for post in reversed(posts) if post.get('id') == f'receipt:day:{prior_day}'), {})
    prior_recap = {
        'date': prior_day,
        'xUrl': recap.get('link') if moment(recap.get('sentAt')) else None,
        'discordSentAt': stamp((recap.get('discord') or {}).get('sentAt')),
    }
    try:
        reliability = reliability_view(reliability_history(conf / 'desk-health-reliability.json'), now)
    except (OSError, ValueError, TypeError, KeyError):
        reliability = {'state': 'unavailable', 'readiness': 'not-assessed', 'days': []}
    try:
        import reasoned_edges
        reasoned = reasoned_edges.report(conf / 'reasoned-edges' / 'observations.jsonl')
    except (OSError, ValueError, TypeError, KeyError):
        reasoned = []
    try:
        import projection_shadows
        projection_shadow = projection_shadows.report(conf / 'projection-shadows' / 'observations.jsonl')
    except (OSError, ValueError, TypeError, KeyError):
        projection_shadow = {'rows': 0, 'graded': 0, 'status': 'unavailable'}
    import prop_ticket_review
    ticket_games = {g['id']: g for g in slate.get('games', []) if g.get('id')}
    ticket_games.update({f"NBA-{g['providerId']}": dict(g, league='NBA',
        state='pre' if g.get('status') == 'scheduled' else g.get('status'))
        for g in nba_slate.get('games', []) if g.get('providerId')})
    prop_tickets = prop_ticket_review.summary(conf, ticket_games, now)
    return {'checkedAt': gates.stamp(now), 'mode': 'private-cached-only', 'issues': issues,
            'propTicketWorkbench': prop_tickets,
            'desk': {'outcome': 'ok' if state.get('outcome') == 'ok' else 'not-ok-or-unknown',
                     'finishedAt': stamp(state.get('finishedAt')), 'expectedSlot': gates.stamp(expected),
                     'selection': selection},
            'priorRecap': prior_recap,
            'bufferUsage': {'used': buffer_used, 'limit': buffer_limit},
            'reliability': reliability,
            'sources': checks, 'nbaSources': nba_checks, 'nbaMorning': nba_morning, 'deliveriesLast48h': counts,
            'deliveryLogState': 'available' if isinstance(post_book.get('posts'), list) else 'unknown',
            'deliveryCohorts': delivery_cohorts(post_book, now),
            'resultTimeliness': result_speed, 'settlementStatDrift': stat_drift,
            'basketballFinalTimeliness': basketball_finals,
            'basketballMissingOriginals': basketball_missing,
            'officialUnscheduled': official_unscheduled, 'requestCounts': request_counts,
            'chosenNotPosted': chosen_not_posted,
            'privateReleases': private_release,
            'opportunityPlan': opportunity_plan(slate, sports, now),
            'sgoEvaluation': {'usedBefore': sgo_used, 'limit': sgo_usage.get('maximum') if sgo_usage.get('maximum') == 2500 else None,
                              'localStop': 1800, 'observedAt': stamp(sgo_state.get('lastAt')),
                              'teamTotals': sgo_team_totals},
            'oddsBudget': {'observedAt': stamp(usage.get('at')), 'used': used if verified else None, 'projectedMonth': projected,
                           'remaining': remaining if verified else None, 'verifiedFromStoredSnapshot': verified},
            'weeklyReview': review_health,
            'reasonedEdges': reasoned,
            'projectionShadows': projection_shadow,
            'localModel': {'enabledLastRun': (state.get('llm') or {}).get('used') is True,
                           'usedLastRun': (model_calls or 0) > (model_failures or 0),
                           'calls': model_calls,
                           'failures': model_failures,
                           'homepageStories': number((state.get('localEditor') or {}).get('stories'))},
            'livePilot': {'lastObserverAt': stamp(watch.get('lastPollAt')), 'attempts': attempted,
                          'state': 'review-required' if attempted >= 3 or uncertain else 'not-exercised' if not attempted else 'in-pilot'}}


def markdown(data):
    lines = [f"Official plays not scheduled: {data.get('officialUnscheduled', 0)}", '', '## Private desk health', '', f"Cached evidence checked {data['checkedAt']}. No new feed calls."]
    lines += ['PROBLEM: ' + row['message'] for row in data['issues']]
    if not data['issues']:
        lines.append('No actionable issue found in the available cached checks; this is not a live service guarantee.')
    lines.append(f"Last completed desk run: {data['desk']['finishedAt'] or 'unknown'}.")
    recap = data.get('priorRecap') or {}
    if recap:
        lines.append(f"Prior recap ({recap['date']}): X {recap['xUrl'] or 'unconfirmed'} | "
                     f"Discord {recap['discordSentAt'] or 'unconfirmed'}.")
    tickets = data.get('propTicketWorkbench') or {}
    if tickets:
        lines.append(f"Prop parlay workbench: {tickets['counts']}; private planning only. {tickets['nextAction']}. No provider calls or automatic release.")
    pending = data.get('privateReleases') or {}
    lines.append(f"Private admissions awaiting delivery: {pending.get('waiting', 0)}; delayed {pending.get('delayed', 0)}; "
                 f"safety-held {pending.get('safetyHeld', 0)}; provider retry time "
                 f"{pending.get('providerRetryAt') or 'not recorded'}. These are not published bets.")
    lines.append('Seven-day preparation windows (stored fixtures only; not promised bets or complete league coverage):')
    for day in data.get('opportunityPlan') or []:
        fixtures = ', '.join(f'{league} {count}' for league, count in sorted(day['storedUpcomingGames'].items())) or 'no upcoming fixtures stored'
        lines.append(f"{day['day']}: {fixtures}; football screen {day['footballScreen']}; NBA trial screen {day['nbaTrialScreen']}; "
                     f"multi-game Climb research {day['climbResearchWindow']}.")
    morning=data.get('nbaMorning') or {}
    if morning:
        lines.append(f"NBA morning capture: {morning.get('state','unknown')}; completion {morning.get('completedAt') or 'not recorded'}. Capture/source evidence only, not model approval or delivery proof.")
    for row in data['sources']+data.get('nbaSources',[]):
        lines.append(f"{row['name']}: {row['state']}; last successful observation {row['observedAt'] or 'unknown'}.")
    counts = data['deliveriesLast48h']
    lines.append('Delivery evidence (48h): ' + ', '.join(f'{key} {value}' for key, value in counts.items()) + '.')
    lines.append('Stored delivery log: ' + data.get('deliveryLogState', 'unknown') + '; missing evidence is not a successful delivery.')
    speed = data.get('resultTimeliness') or {}
    lines.append('Minutes from final to post: '
                 f"{speed.get('within30Minutes', 0)}/{speed.get('eligible', 0)} within 30 minutes; "
                 f"{speed.get('pendingScheduled', 0)} queued; {speed.get('missing', 0)} missing; "
                 f"max {speed.get('maxMinutesFromFinalToPost') if speed.get('maxMinutesFromFinalToPost') is not None else 'unknown'}. "
                 'Final means the first saved final observation (settledAt).')
    for league, finals in (data.get('basketballFinalTimeliness') or {}).items():
        if finals['state'] != 'available':
            lines.append(f'{league} individual Finals: evidence unavailable.')
            continue
        lines.append(f"{league} individual Finals (72h): {finals['within30Minutes']} within 30 minutes, "
                     f"{finals['over30Minutes']} late, {finals['pendingScheduled']} queued, "
                     f"{finals['missing']} missing, {finals['quoteBlocked']} missing an original X post.")
    cohorts = data.get('deliveryCohorts') or {}
    for pick_id, gap in (data.get('basketballMissingOriginals') or {}).items():
        lines.append(f"X delivery {pick_id}: {gap['state']}; deadline {gap.get('deadline') or gap['kickoff']}; {gap.get('reason', 'receipt missing')}")
    lines.append('Distinct delivery cohorts: ' + str(cohorts.get('state', 'unknown')) + '.')
    for cohort in cohorts.get('cohorts') or []:
        lines.append(f"Scheduled {cohort['fromAt']} through {cohort['throughAt']} (inclusive).")
        for channel, counts in cohort['channels'].items():
            lines.append(f"{cohort['days']}-day {channel}: {counts['confirmed']}/{counts['eligibleDue']} known eligible "
                         f"due posts confirmed; {counts['recordedFailure']} recorded failures, "
                         f"{counts['overdueUnconfirmed']} overdue/unconfirmed, {counts['pending']} pending, "
                         f"{counts['unknown']} unknown. Excluded: {counts['withheld']} withheld, "
                         f"{counts['cancelled']} cancelled, {counts['unknownEligibility']} unknown eligibility.")
    if cohorts.get('cohorts'):
        lines.append(f"Unplaceable coverage in the stored log: {cohorts['unknownIdentityRows']} rows without an ID, "
                     f"{cohorts['unknownDueIdentities']} identities without one valid due time, {cohorts['invalidRows']} invalid rows. "
                     'The 7-day cohort overlaps 28 days; never add them. This is confirmation evidence, not on-time performance. '
                     'No-new-play is not a delivery event; missing records cannot establish complete coverage.')
    budget = data['oddsBudget']
    lines.append(f"Stored Odds API budget: {budget['used']} used, {budget['remaining']} remaining; observed {budget['observedAt'] or 'unknown'}.")
    lines.append(f"Projected month: {budget.get('projectedMonth') or 'unknown'} credits. Counted free-plan requests this month: "
                 f"SharpAPI {(data.get('requestCounts') or {}).get('sharp', 0)}, Buffer {(data.get('requestCounts') or {}).get('buffer', 0)}.")
    sgo = data.get('sgoEvaluation') or {}
    lines.append(f"SportsGameOdds last stored usage: {sgo.get('usedBefore') if sgo.get('usedBefore') is not None else 'unknown'}"
                 f"/{sgo.get('limit') or 'unknown'} objects; local stop {sgo.get('localStop', 1800)}."
                 " Free plans only; no upgrade or paid trial is authorized.")
    team_totals = sgo.get('teamTotals') or {}
    team_total_units = number(team_totals.get('units')) or 0
    lines.append(f"Private team-total trial: {team_totals.get('graded', 0)} graded, "
                 f"{team_totals.get('record', '0-0')}, {team_total_units:+.2f}u; "
                 "not eligible for public picks.")
    llm = data['localModel']
    lines.append(f"Local model last run: {llm['calls']} calls, {llm['failures']} failures; {llm['homepageStories']} homepage stories.")
    lines.append(f"Live Discord pilot: {data['livePilot']['state']}; {data['livePilot']['attempts']} attempts. X remains off.")
    evidence = data.get('reliability') or {}
    lines.append('Reliability history: ' + str(evidence.get('state', 'not-started')) + '. Readiness is not assessed.')
    proof = evidence.get('operationalProof7d') or {}
    lines.append(f"Seven-day operational proof: {proof.get('state', 'collecting')}; "
                 f"{proof.get('passedDays', 0)}/{proof.get('requiredDays', OPERATIONAL_PROOF_DAYS)} completed days passed. "
                 'This is operations evidence, not betting-model validation.')
    for row in proof.get('days') or []:
        lines.append(f"{row.get('date')}: {'passed' if row.get('passed') else 'not passed'}; "
                     f"{'; '.join(row.get('reasons') or []) or 'no recorded gaps'}.")
    if evidence.get('state') == 'collecting':
        lines.append(f"Sampled required-source freshness: {evidence['fresh']}/{evidence['eligibleSourceChecks']} "
                     f"({evidence['freshPercent']}%); {evidence['observedWindows']} observed half-hours, "
                     f"{evidence['unobservedWindows']} unobserved since the retained start.")
        lines.append('Unknown required checks are in the denominator. Missing windows are not successes. '
                     'Delivery snapshots are not summed; no-new-play is not a delivery failure.')
    return '\n'.join(lines) + '\n'


def html_report(data):
    """Allowlisted local-only companion; no scripts, links, assets or raw payloads."""
    def text(value):
        return html.escape('Unknown' if value is None else str(value), quote=True)

    def rows(pairs):
        return ''.join(f'<tr><th scope="row">{text(label)}</th><td>{text(value)}</td></tr>'
                       for label, value in pairs)

    issues = data.get('issues') or []
    notices = ('<ul>' + ''.join(f'<li>{text(row.get("message"))}</li>' for row in issues) + '</ul>') if issues else \
        '<p>No actionable issue found in the cached checks. This is not a live service guarantee.</p>'
    source_rows = ''.join('<tr>' + ''.join(f'<td>{text(value)}</td>' for value in (
        row.get('name'), row.get('state'), row.get('observedAt'), row.get('ageMinutes'),
        'Yes' if row.get('requiredNow') else 'No')) + '</tr>' for row in (data.get('sources') or [])+data.get('nbaSources',[]))
    desk, budget = data.get('desk') or {}, data.get('oddsBudget') or {}
    local, pilot = data.get('localModel') or {}, data.get('livePilot') or {}
    delivery_labels = {'queued': 'X queued', 'xOverdue': 'X overdue', 'xFailed': 'X failed',
                       'discordOverdue': 'Discord overdue', 'discordFailed': 'Discord failed',
                       'withheld': 'Withheld', 'xConfirmed': 'X confirmed',
                       'discordConfirmed': 'Discord confirmed', 'heldCaptions': 'Caption length holds',
                       'xMediaMissing': 'X image missing', 'xMediaUnverified': 'X image unverified',
                       'xReceiptUnverified': 'X receipt unverified', 'discordReceiptUnverified': 'Discord receipt unverified',
                       'discordMediaMissing': 'Discord attachment missing', 'discordMediaUnverified': 'Discord attachment unverified'}
    deliveries = data.get('deliveriesLast48h') or {}
    cohorts = data.get('deliveryCohorts') or {}
    cohort_rows = ''
    for cohort in cohorts.get('cohorts') or []:
        for channel, counts in cohort['channels'].items():
            cohort_rows += '<tr>' + ''.join(f'<td>{text(value)}</td>' for value in (
                f"{cohort['days']} days · {channel}", f"{counts['confirmed']}/{counts['eligibleDue']}",
                counts['recordedFailure'], counts['overdueUnconfirmed'], counts['pending'], counts['unknown'],
                counts['withheld'], counts['cancelled'], counts['unknownEligibility'])) + '</tr>'
    cohort_html = f'''<section><h2>Distinct scheduled-post outcomes</h2>
<p>Stored evidence: {text(cohorts.get('state', 'unknown'))}. Each channel counts one event per saved publication ID,
using its stored scheduled time within the last 7 or 28 days. The 7-day cohort is inside 28 days; never add them.</p>
<div class="scroll"><table><thead><tr><th>Cohort</th><th>Confirmed / eligible due</th><th>Recorded failure</th><th>Overdue / unconfirmed</th><th>Pending</th><th>Unknown</th><th>Withheld</th><th>Cancelled</th><th>Unknown eligibility</th></tr></thead><tbody>{cohort_rows}</tbody></table></div>
<p>Coverage not assignable to either window: {text(cohorts.get('unknownIdentityRows'))} rows without a stable ID;
{text(cohorts.get('unknownDueIdentities'))} identities without a single valid scheduled time;
{text(cohorts.get('invalidRows'))} invalid rows. Missing channel intent and conflicting duplicate states are unknown
eligibility, outside the denominator. Known eligible events with unclear outcomes remain inside it.</p>
<p>Withheld/cancelled posts and future or older scheduled times are excluded. A confirmed send still counts if later
pulled on that channel. Zero eligible events has no success rate. A no-new-play run creates no delivery event.
Unconfirmed is not proof a send failed. Approximate confirmation times cannot establish on-time performance.
This reports only the available log, not complete historical coverage, audience retention or membership readiness.</p></section>'''
    evidence = data.get('reliability') or {}
    proof = evidence.get('operationalProof7d') or {}
    proof_rows = ''.join('<tr>' + ''.join(f'<td>{text(value)}</td>' for value in (
        row.get('date'), 'yes' if row.get('passed') else 'no',
        row.get('observedWindows'), row.get('freshPercent'),
        '; '.join(row.get('reasons') or []) or 'none')) + '</tr>'
        for row in proof.get('days') or [])
    evidence_rows = ''.join('<tr>' + ''.join(f'<td>{text(value)}</td>' for value in (
        row.get('date'), row.get('observedWindows'),
        f"{row.get('fresh')}/{row.get('eligibleSourceChecks')}", row.get('stale'), row.get('failed'),
        row.get('unknown'), row.get('invalid'))) + '</tr>' for row in evidence.get('days') or [])
    reliability = f'''<section><h2>Prospective reliability evidence</h2>
<p>{text(evidence.get('state', 'not-started'))} · readiness is not assessed. First observation: {text(evidence.get('startedAt'))}.</p>
<table>{rows([('Retained observed half-hours', evidence.get('observedWindows')),
              ('Unobserved half-hours since retained start', evidence.get('unobservedWindows')),
              ('Required-source checks', evidence.get('eligibleSourceChecks')),
              ('Fresh required-source checks', evidence.get('fresh')),
              ('Fresh percent of observed required checks', evidence.get('freshPercent'))])}</table>
<p>One actual sample per half-hour, retained for 56 days. Unknown required checks count in the denominator;
optional sources do not. Missing windows are unobserved, not successes. The current half-hour stays pending until
observed or finished. These are cached freshness checks, not feed latency, uptime or a four-week approval.</p>
<div class="scroll"><table><thead><tr><th>Eastern date</th><th>Samples</th><th>Fresh/required</th><th>Stale</th><th>Failed</th><th>Unknown</th><th>Invalid time</th></tr></thead><tbody>{evidence_rows}</tbody></table></div>
<p>Delivery figures remain last-48-hour snapshots, never added across observations. No-new-play and withheld decisions
are not technical failures. Display incidents and grading reconciliation still need separate review.</p></section>'''
    reliability += f'''<section><h2>Seven-day operational proof</h2>
<p>{text(proof.get('state', 'collecting'))} · {text(proof.get('passedDays', 0))}/{text(proof.get('requiredDays', 7))}
completed Eastern days passed. This measures observable coverage and delivery only, never betting-model validity.</p>
<div class="scroll"><table><thead><tr><th>Eastern date</th><th>Passed</th><th>Observed windows</th><th>Required-source freshness</th><th>Recorded gaps</th></tr></thead><tbody>{proof_rows}</tbody></table></div>
<p>A day requires at least {text(proof.get('minimumObservedWindowsPerDay'))} observed half-hours,
{text(proof.get('minimumRequiredSourceFreshPercent'))}% required-source freshness, a known selection outcome,
no late/failed/unknown desk observation, and zero known or unknown X/Discord overdue or failed evidence.
Missing evidence cannot pass.</p></section>'''
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Kook’n · Private desk health</title>
<style>body{{margin:0;background:#0b141c;color:#e9f2f6;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1000px;margin:auto;padding:28px 20px}}h1{{font-size:28px;margin:8px 0}}h2{{font-size:20px;margin:0 0 12px}}p{{color:#b5c8d5}}section{{padding:20px;background:#142330;border:1px solid #314a5b;border-radius:12px;margin:18px 0}}.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:9px 8px;border-bottom:1px solid #314a5b;overflow-wrap:anywhere}}thead th{{color:#81e2bc}}th{{font-weight:600}}.private{{color:#81e2bc;font-size:13px;letter-spacing:.08em}}time{{font-variant-numeric:tabular-nums}}@media(max-width:600px){{main{{padding:16px 10px}}section{{padding:14px}}th,td{{font-size:14px;padding:8px 5px}}}}</style>
</head><body><main><div class="private">LOCAL ONLY · PRIVATE OPERATIONS</div>
<h1>Desk health</h1><p>Updated at <time>{text(data.get('checkedAt'))}</time> · cached evidence only.</p>
<p>This page does not refresh feeds or send posts. Reload to see the next saved snapshot.</p>
<section><h2>Needs attention</h2>{notices}</section>
<section><h2>Desk run</h2><table>{rows([('Latest outcome', desk.get('outcome')), ('Finished at', desk.get('finishedAt')), ('Expected slot', desk.get('expectedSlot'))])}</table></section>
<section><h2>Source observations</h2><p>Age is time since the stored observation, not measured feed latency.</p><div class="scroll"><table><thead><tr><th>Source</th><th>Status</th><th>Observed at</th><th>Age (minutes)</th><th>Required now</th></tr></thead><tbody>{source_rows}</tbody></table></div></section>
{reliability}
<section><h2>Delivery evidence · last 48 hours</h2><p>Stored log: {text(data.get('deliveryLogState', 'unknown'))}. Missing evidence is not a successful delivery.</p><table>{rows((label, deliveries.get(key)) for key, label in delivery_labels.items())}</table></section>
<section><h2>Football result speed · last 72 hours</h2><table>{rows([
('Eligible wins and near misses', (data.get('resultTimeliness') or {}).get('eligible')),
('Posted within 30 minutes', (data.get('resultTimeliness') or {}).get('within30Minutes')),
('Over 30 minutes', (data.get('resultTimeliness') or {}).get('over30Minutes')),
('Queued result post', (data.get('resultTimeliness') or {}).get('pendingScheduled')),
('Missing result post', (data.get('resultTimeliness') or {}).get('missing')),
('Maximum minutes from final to post', (data.get('resultTimeliness') or {}).get('maxMinutesFromFinalToPost'))])}</table>
<p>Final means the first durable final observation saved as settledAt; no exact stadium final time is invented.</p></section>
<section><h2>Basketball individual Finals · last 72 hours</h2><table>{rows(
    (league, 'Evidence unavailable' if counts['state'] != 'available' else
     f"{counts['within30Minutes']} on time, {counts['over30Minutes']} late, {counts['pendingScheduled']} queued, "
     f"{counts['missing']} missing, {counts['quoteBlocked']} missing an original X post")
    for league, counts in (data.get('basketballFinalTimeliness') or {}).items()
)}</table></section>
{cohort_html}
<section><h2>Stored free odds budget</h2><table>{rows([('Verified stored balance', 'Yes' if budget.get('verifiedFromStoredSnapshot') else 'No'), ('Observed at', budget.get('observedAt')), ('Used', budget.get('used')), ('Remaining', budget.get('remaining'))])}</table></section>
<section><h2>Local model · last run</h2><table>{rows([('Used', 'Yes' if local.get('usedLastRun') else 'No'), ('Calls', local.get('calls')), ('Failures', local.get('failures')), ('Homepage stories', local.get('homepageStories'))])}</table></section>
<section><h2>Live-update pilot</h2><table>{rows([('Status', pilot.get('state')), ('Attempts', pilot.get('attempts')), ('Last observer check', pilot.get('lastObserverAt'))])}</table><p>X live updates remain off. No attempts means the delivery pilot is not yet validated.</p></section>
</main></body></html>'''


def monitor(data, state_path, notify):
    """Private snapshot plus stable change-only alerts, on an existing job's clock.

    Require two matching problem sets before alerting, avoiding transient reads
    while another desk job atomically replaces its captures. Counts/timestamps do
    not churn the alert key. Recovery is reported once, after an alerted issue.
    """
    path = Path(state_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 'busy'
        prior = read(path)
        codes = sorted(row['code'] for row in data['issues'])
        consecutive = min(2, int(prior.get('consecutive', 0)) + 1) if prior.get('observed') == codes else 1
        alerted = prior.get('alerted') or []
        message = None
        if codes and consecutive >= 2 and codes != alerted:
            message = '\n'.join(row['message'] for row in data['issues'])
            alerted = codes
        elif not codes and alerted:
            message = 'The previously reported cached desk-health checks have recovered.'
            alerted = []
        # Uses the same existing job/lock. No additional notification, source call
        # or write to any public store; repeated windows do not inflate counts.
        data = dict(data, reliability=record_reliability(
            data, path.with_name(path.stem + '-reliability.json')))
        saved = {'observed': codes, 'consecutive': consecutive, 'alerted': alerted, 'summary': data}
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(saved, indent=2) + '\n', encoding='utf-8')
        temporary.chmod(0o600)
        temporary.replace(path)
        page = path.with_suffix('.html')
        temporary = page.with_suffix('.html.tmp')
        temporary.write_text(html_report(data), encoding='utf-8')
        temporary.chmod(0o600)
        temporary.replace(page)
        if message:
            notify(message)
        return 'changed' if message else 'quiet'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    data = summary()
    print(json.dumps(data, indent=2) if args.json else markdown(data))
