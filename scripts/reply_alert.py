"""Send the owner one X reply draft as a phone alert.

The owner approved two or three a day on Dec 4: an answer under a big account's fresh post, with one real fact about a
play of ours. Tapping the alert opens X's reply box with the words filled in, and the owner presses Post. Nothing here
posts to X. The alert goes to the phone topic the posted-play alerts use.

Usage: scripts/reply_alert.py --who @JimmySportPicks --post https://x.com/.../status/123 \\
           --about "Who's riding?" --text "Punch my ticket, Jimmy."
       scripts/reply_alert.py --list        what went out this week, so the words never repeat
"""
import argparse
import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import run
from sports_refresh import eastern_date

TOPIC = 'KEENROUDY_POSTED_PLAY_NTFY_TOPIC'
A_DAY = 3
LENGTH = 240
STATUS = re.compile(r'^https://(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})/status/(\d{5,25})(?:[/?].*)?$')
PUSHY = re.compile(r'https?://|\bwww\.|\bt\.co/|\bfollow (?:me|us|@?keenkooks)\b|\bguarantee|\block of\b', re.I)


def saved(path):
    try:
        rows = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return rows if isinstance(rows, list) else []


def wording(text):
    return ' '.join(re.sub(r'[^a-z0-9 ]', '', text.lower()).split())


def refusal(who, post, text, rows, now):
    """Why this draft should not go out, or None. X treats repeated replies as spam, so the limits are small."""
    match = STATUS.match(post)
    if not match:
        return 'the post link must look like https://x.com/name/status/123'
    if match.group(1).lower() != who.lstrip('@').lower():
        return f'that post belongs to @{match.group(1)}, not {who}'
    if not text.strip() or len(text) > LENGTH:
        return f'the reply must be 1 to {LENGTH} characters'
    if PUSHY.search(text):
        return 'no links, promises or asking for a follow in a reply'
    today = [r for r in rows if eastern_date(r['at']) == eastern_date(now)]
    if len(today) >= A_DAY:
        return f'{A_DAY} replies already went to the phone today'
    if any(r['post'] == match.group(2) for r in rows):
        return 'a reply to that post was already sent'
    if any(r['who'].lower() == who.lower() for r in today):
        return f'{who} already got a reply today'
    if any(wording(r['text']) == wording(text) for r in rows):
        return 'those words were already used'
    return None


# Owner, Dec 8: "when you ping my phone let me know in case I miss it how long I have to actually send the reply."
# A reply gets seen while the big account's post is still climbing, roughly its first hour or two.
REPLY_WINDOW = timedelta(hours=2)


def posted_at(post):
    """When an X post went up, read from its id (X ids carry their own millisecond timestamp)."""
    try:
        return datetime.fromtimestamp(((int(STATUS.match(post).group(2)) >> 22) + 1288834974657) / 1000, timezone.utc)
    except (AttributeError, ValueError, OverflowError, OSError):
        return None


def deadline(post, now):
    """One line for the alert: when to reply by, in Eastern time."""
    from zoneinfo import ZoneInfo
    at = posted_at(post)
    if at is None:
        return 'Reply soon: replies get seen in the first hour or two of their post.'
    by = (at + REPLY_WINDOW).astimezone(ZoneInfo('America/New_York'))
    clock = by.strftime('%-I:%M %p ET')
    if by <= now:
        return f'Their post is past its best window ({clock}); reply only if it is still getting replies.'
    return f'Reply by {clock} ({int((by - now).total_seconds() // 60)} minutes left).'


def link(post, text):
    return f'https://x.com/intent/post?in_reply_to={STATUS.match(post).group(2)}&text={quote(text)}'


def main(argv=None, now=None, send=None, path=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    for name in ('who', 'post', 'about', 'text'):
        parser.add_argument('--' + name)
    parser.add_argument('--list', action='store_true')
    args = parser.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    path = path or run.CONF / 'reply-drafts.json'
    rows = saved(path)
    if args.list:
        for row in rows:
            print(f"{row['at']} {row['who']}: {row['text']}")
        return 0
    if not all((args.who, args.post, args.about, args.text)):
        parser.error('--who, --post, --about and --text are all needed')
    who = '@' + args.who.lstrip('@')
    why = refusal(who, args.post, args.text, rows, now)
    if why:
        print(f'Not sent: {why}.')
        return 1
    topic = os.environ.get(TOPIC, '').strip()
    if not topic:
        print('Not sent: the phone topic is not set.')
        return 1
    before, os.environ['KEENROUDY_NTFY_TOPIC'] = os.environ.get('KEENROUDY_NTFY_TOPIC'), topic
    try:
        sent = run.alert(f'X reply ready: {who}',
                         f'{deadline(args.post, now)}\n\n{who} posted: {args.about}\n\nYour reply:\n{args.text}\n\nTap to open it in X, then press Post.',
                         now=now, send=send, click=link(args.post, args.text))
    finally:
        if before is None:
            os.environ.pop('KEENROUDY_NTFY_TOPIC', None)
        else:
            os.environ['KEENROUDY_NTFY_TOPIC'] = before
    if not sent:
        print('Not sent: the phone alert did not go through.')
        return 1
    rows.append({'at': run.stamp(now), 'who': who, 'post': STATUS.match(args.post).group(2), 'text': args.text})
    keep = run.stamp(now - timedelta(days=30))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([r for r in rows if r['at'] >= keep], indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Sent to the phone: reply to {who}.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
