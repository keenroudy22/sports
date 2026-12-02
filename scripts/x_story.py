"""Queue one editor-written X post: a real story from the desk's numbers (owner, Nov 30).

The owner wants the account to sound like a person who follows the numbers: fresh angles people want, not the
same template every day. The X editor (a GPT task) reads scripts/story_digest.py, writes a post in Kook'n's voice
and hands it here. This command only checks and queues; the ordinary desk run schedules it through Buffer like any
other house post, after the morning recap.

Accuracy first (owner, Nov 30: a wrong number makes the account look fake). The editor never supplies numbers:
each story cites leads from scripts/story_digest.py by id, this command recomputes the digest from the desk's own
stores (official box scores, stored book lines, the official injury report) and refuses the post unless every
number in the text is one of those leads' exact numbers. Stories are verified again when the desk schedules them;
one whose lead changed or vanished is dropped, never posted.

Other checks: the post check every caption passes, the X length, one "21+ only" ending, no website links or
promises, at most three stories a day and no subject twice in a day.

If we like it, it's a play (owner, Dec 2, about a lean we were about to post without betting it: "if we arent taking that
bet then why would we post it?"). A story may lean over or under only on the subject's own play already on X today, named
by its id in "play"; otherwise it tells the news or says why we are leaving the number alone.

Usage (through the standard wrapper):
    scripts/x_story.py --spec PATH            # check only
    scripts/x_story.py --spec PATH --queue    # add to today's story queue

Spec JSON:
    {"subject": "Paul Reed", "angle": "injury ripple",
     "text": "the post, ending with 21+ only",
     "leads": ["out:4433134:401910064", "move:4278562:reb:FanDuel"],
     "play": "NBA-reviewed-..." only when the story backs that posted play,
     "post_at": "now" or an ISO time today (optional)}
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
from sports_refresh import eastern_date

MAX_PER_DAY = 3
BANNED = ('lock of the', 'guaranteed', 'can\'t lose', 'free money', 'sure thing', 'http://', 'https://',
          'keenroudy.com', 'keenkooks.com', 'tail me', 'max bet')
STALE_AFTER = timedelta(hours=6)
LEAN = re.compile(r"\bI(?:['’]m|['’]d|['’]ll| am| would)?\s+(?:still |also )?(?:lean(?:ing)?|like|love|want|take|taking|play(?:ing)?|"
                  r"ride|riding|on|back(?:ing)?)\s+(?:the\s+|on\s+the\s+)?(?:over|under|it\b|him\b|that one|this one)", re.I)


def conf():
    import os
    return Path(os.environ.get('KEENROUDY_CONF') or (Path.home() / '.config' / 'keenroudy'))


def path(conf):
    return Path(conf) / 'pending' / 'x-stories.json'


def load(conf):
    try:
        return json.loads(path(conf).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'stories': []}


def numbers(text):
    return {n.rstrip('.') for n in re.findall(r'(?<![\w#])[-+]?\d+(?:\.\d+)?', text)} - {'21'}


def verify(text, cited, digest):
    """None when every number in the text is an exact number of a cited, current lead."""
    import story_digest
    if not isinstance(cited, list) or not cited:
        return 'Cite at least one lead id from story_digest.py'
    current = story_digest.leads(digest)
    missing = [lead for lead in cited if lead not in current]
    if missing:
        return f"Lead no longer current or unknown: {', '.join(map(str, missing))}"
    allowed = set().union(*(set(current[lead]['numbers']) for lead in cited))
    loose = sorted(numbers(text) - allowed)
    if loose:
        return f"Numbers not in the cited leads: {', '.join(loose)}"
    names = [current[lead].get('player') for lead in cited if current[lead].get('player')]
    if names and not any(name in text for name in names):
        return 'Name the player from the cited lead'
    return None


def lean_refusal(spec, now, log_book=None):
    """A read on a line is only for a line we bet."""
    if not LEAN.search(str(spec.get('text') or '')):
        return None
    if log_book is None:
        import x_post
        log_book = x_post.load_log()
    last = str(spec.get('subject') or '').lower().split()[-1:]
    for entry in log_book.get('posts', []):
        if (spec.get('play') and entry.get('id') == spec['play'] and entry.get('sentAt')
                and eastern_date(gates.when(entry['sentAt'])) == eastern_date(now)
                and last and last[0] in str(entry.get('queuedText') or '').lower()):
            return None
    return ("If we like it, it's a play: a story can't lean on a line we haven't posted. Back a play already on X today "
            '(put its id in "play"), tell the news without a side, or say why we are leaving the number alone')


def refusal(spec, book, now, digest=None):
    import x_post
    if digest is None:
        import story_digest
        digest = story_digest.digest(now)
    text = str(spec.get('text') or '').strip()
    subject = str(spec.get('subject') or '').strip()
    if not text or not subject:
        return 'A subject and the post text are required'
    if not text.endswith('21+ only') or text.count('21+ only') != 1:
        return 'End the post with one "21+ only" line'
    lower = text.lower()
    hit = next((word for word in BANNED if word in lower), None)
    if hit:
        return f'Remove "{hit}": no links, promises or pressure'
    problems = x_post.x_style(text)
    if problems:
        return 'Post check: ' + '; '.join(problems)
    if x_post.tweet_length(text) > x_post.LIMIT:
        return f'{x_post.tweet_length(text)} characters; X allows {x_post.LIMIT}'
    held = verify(text, spec.get('leads'), digest) or lean_refusal(spec, now)
    if held:
        return held
    day = eastern_date(now).isoformat()
    today = [s for s in book['stories'] if s.get('day') == day]
    if len(today) >= MAX_PER_DAY:
        return f'Already {len(today)} stories today; the cap is {MAX_PER_DAY}'
    if any(s.get('subject', '').lower() == subject.lower() for s in today):
        return f'{subject} already had a story today'
    return None


def due_time(spec, now):
    value = spec.get('post_at') or 'now'
    if value == 'now':
        return now + timedelta(minutes=10)
    try:
        due = gates.when(value)
    except (TypeError, ValueError):
        return None
    return due if due > now and eastern_date(due) == eastern_date(now) else None


def queue(spec, conf, now, digest=None):
    book = load(conf)
    held = refusal(spec, book, now, digest)
    if held:
        return None, held
    due = due_time(spec, now)
    if due is None:
        return None, 'post_at must be "now" or a later time today'
    day = eastern_date(now).isoformat()
    number = 1 + sum(1 for s in book['stories'] if s.get('day') == day)
    story = {'key': f'story:{day}:{number}', 'day': day, 'subject': spec['subject'].strip(),
             'angle': str(spec.get('angle') or '').strip(), 'text': spec['text'].strip(), 'leads': spec['leads'],
             'due': gates.stamp(due), 'stale': gates.stamp(due + STALE_AFTER), 'queuedAt': gates.stamp(now)}
    book['stories'].append(story)
    target = path(conf)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps(book, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    temp.replace(target)
    return story, None


def posts(conf, log_book, now, digest=None, log=print):
    """Today's queued stories as house posts, each verified again against the current digest."""
    posted = {e.get('id') for e in log_book.get('posts', []) if not e.get('cancelledAt') and not e.get('deletedAt')}
    out = []
    for story in load(conf).get('stories', []):
        if story['key'] in posted or story.get('day') != eastern_date(now).isoformat():
            continue
        stale = gates.when(story['stale'])
        if stale <= now:
            continue
        if digest is None:
            import story_digest
            digest = story_digest.digest(now)
        held = verify(story['text'], story.get('leads'), digest)
        if held:
            log(f"X story {story['key']} dropped before scheduling: {held}")
            continue
        out.append({'key': story['key'], 'kind': 'story', 'card': None, 'text': story['text'],
                    'due': max(gates.when(story['due']), now), 'stale': stale, 'title': story['subject'],
                    'label': 'STORY'})
    return out


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--queue', action='store_true')
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding='utf-8'))
    now = datetime.now(timezone.utc)
    if args.queue:
        story, held = queue(spec, conf(), now)
    else:
        held = refusal(spec, load(conf()), now)
        story = None if held else {'text': spec.get('text'), 'due': gates.stamp(due_time(spec, now) or now)}
    print(json.dumps({'state': 'held' if held else 'queued' if args.queue else 'ok', 'reason': held,
                      'story': story}, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
