#!/usr/bin/env python3
"""Today's posted plays as a swipe post on X, each with its last ten games and why we like it (owner, Dec 4).

The owner on these graphics: "As long as the reasonings fit and actually are good reasons not just common sense". The
chart already shows how the player has been going, so the reasons have to be something else: who is out and what that gives
this player, what the opponent gives up, a bigger share of the work, the coach's words. A play without two of those gets no slip.

The slips are the pictures on the day's card post (scripts/tonights_card.py): same words, same one post a day. This command
checks the reasons, draws the slips so they can be looked at, and saves them for the website to draw. Without a saved
rail, or if its pictures are not up in time, the card goes out as plain text.

Usage (through the standard wrapper, from the production checkout):
    scripts/play_rail.py                          # today's posted plays that can still go on it, with their ids
    scripts/play_rail.py --spec PATH              # check the reasons and draw the slips to look at
    scripts/play_rail.py --spec PATH --publish    # save, commit and push; the website draws them in about 25 minutes

Spec JSON (two to five plays; the Chef's Pick always goes first). X shows four pictures on a post, so a fifth slip goes in our
own reply right under it (owner, Dec 4, about a five-play card that showed four: "But why arent all 5 on here."):
    {"post_at": "10:40",                          # Eastern, optional; 5:45 PM without it
     "slips": [{"play": "NBA-reviewed-...",
                "reasons": [{"text": "Two or three short reasons a reader has not already seen.", "source": "https://..."}]}]}
A slip holds about five lines of 45 characters in all.
"""
import difflib
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gates
import recap_rail
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
FOLDER = 'data/rail'
FEWEST, MOST = 2, 5                # four on the post, the fifth in our reply under it
REPLY = 'One more 👇'              # the words on that reply
SHORTEST, LONGEST = 30, 125        # characters that fit on a slip and say something
BEFORE = timedelta(minutes=25)     # attach the pictures this long before the post is due
LAST = timedelta(minutes=8)        # then it goes out as plain words
BUILD = timedelta(minutes=40)      # from the push until every picture is up


def path(day, root=ROOT):
    return Path(root) / FOLDER / f'{day}.json'


def saved(day, root=ROOT):
    """The day's saved rail, or None."""
    try:
        rail = json.loads(path(day, root).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return rail if rail.get('day') == str(day) and rail.get('cards') else None


def reason_refusal(row, reasons):
    """Why these reasons cannot go on the slip, or None."""
    import nba_reviewed_props
    import play_case
    import social_copy
    import social_style
    import x_post
    if not isinstance(reasons, list) or not 2 <= len(reasons) <= 3:
        return 'two or three reasons, each {"text", "source"}'
    texts = [str((r or {}).get('text') or '').strip() for r in reasons if isinstance(r, dict)]
    if len(texts) != len(reasons):
        return 'two or three reasons, each {"text", "source"}'
    for n, (text, reason) in enumerate(zip(texts, reasons)):
        if not SHORTEST <= len(text) <= LONGEST:
            return f'"{text}" is {len(text)} characters; keep each reason between {SHORTEST} and {LONGEST}'
        if not str(reason.get('source') or '').startswith('https://'):
            return f'"{text}" needs the https page it came from'
        if play_case.STREAK.search(text) and not play_case.real(text):
            return f'"{text}" is his recent games, and the chart on the slip already shows those'
        if any(difflib.SequenceMatcher(None, text.lower(), other.lower()).ratio() > .7 for other in texts[:n]):
            return f'"{text}" says the same thing twice'
        problems = x_post.x_style(text) + social_style.issues(text)
        if problems or social_copy.decimal_projection(text):
            return f'"{text}" fails the public voice check ({", ".join(problems) or "no projections"})'
        wrong = nba_reviewed_props.reason_side_refusal(row, {'why': text})
        if wrong:
            return wrong
    if sum(play_case.real(text) for text in texts) < 2:
        return ('at least two of the reasons have to be real ones: who is out and what that gives him, what this opponent gives up to '
                'his spot, a bigger share of the work, his coach\'s words')
    return None


def due_time(spec, now):
    import tonights_card
    day = eastern_date(now)
    value = spec.get('post_at')
    if value is None:
        return tonights_card.at(day, tonights_card.DUE)
    found = re.fullmatch(r'(\d{1,2}):(\d{2})', str(value))
    return tonights_card.at(day, (int(found[1]), int(found[2]))) if found and int(found[1]) < 24 and int(found[2]) < 60 else None


def build(spec, rows, games, now, root=ROOT):
    """(the rail to save, None) or (None, why not). ``rows`` is tonights_card.plays: [(start, play)]."""
    day = eastern_date(now)
    known = {row['id']: (begins, row) for begins, row in rows}
    slips = spec.get('slips')
    if not isinstance(slips, list) or not FEWEST <= len(slips) <= MOST or not all(isinstance(s, dict) for s in slips):
        return None, f'Pick {FEWEST} to {MOST} plays'
    ids = [s.get('play') for s in slips]
    if len(set(ids)) != len(ids):
        return None, 'Each play goes on one slip'
    missing = [i for i in ids if i not in known]
    if missing:
        return None, f"Not a posted straight that is still to start today: {', '.join(map(str, missing))}"
    due = due_time(spec, now)
    if due is None:
        return None, 'post_at is an Eastern time like "10:40"'
    first = min(known[i][0] for i in ids)
    if due < now + BUILD:
        return None, f'The website needs about {int(BUILD.total_seconds() // 60)} minutes to draw the slips; post later than that'
    if first - due < timedelta(minutes=20):
        return None, 'The first of these games starts too soon after the post'
    cards = []
    for slip in slips:
        begins, row = known[slip['play']]
        name = row.get('player') or row.get('title') or row['id']
        held = reason_refusal(row, slip.get('reasons'))
        if held:
            return None, f'{name}: {held}'
        log = recap_rail.game_log(dict(row, kickoff=row.get('kickoff') or gates.stamp(begins)), root, played=False)
        data = log and recap_rail.slip_base(row, games, *log, root)
        if not data:
            return None, f'{name}: no chart, his games this season are not all stored'
        cards.append((not data['chef'], begins, dict(
            data, starts=f'{begins.astimezone(gates.EASTERN):%-I:%M %p}'.replace(':00', ''), reasons=[r['text'].strip() for r in slip['reasons']])))
    cards.sort(key=lambda c: c[:2] + (c[2]['id'],))
    when, stamp = f'{day:%a}, {day:%b} {day.day}'.upper(), f'{day.isoformat()}T16:00:00Z'
    drawn = [{'kind': 'slip', 'data': dict(data, when=when, place=[n, len(cards)], published=stamp)}
             for n, (_, _, data) in enumerate(cards, 1)]
    digest = hashlib.sha256(json.dumps(drawn, sort_keys=True).encode('utf-8')).hexdigest()[:10]
    return {'day': day.isoformat(), 'due': gates.stamp(due), 'savedAt': gates.stamp(now),
            'sources': {s['play']: [r['source'] for r in s['reasons']] for s in slips},
            'cards': [dict(card, key=f'plays-{day.isoformat()}-{digest}-{n}') for n, card in enumerate(drawn, 1)]}, None


def draw(rail, folder):
    """Every slip as a PNG, or an exception when the words do not fit or break a house rule."""
    import pick_card
    import swipe_cards
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = {card['key']: folder / f"{card['key']}.png" for card in rail['cards']}
    ready = {card['key']: recap_rail.draw(card) for card in rail['cards'] if not out[card['key']].exists()}
    for key, svg in ready.items():
        pick_card.render(svg, out[key], size=(swipe_cards.W, swipe_cards.H))
    return out


def render_due(folder, log_book, now, log=print, root=ROOT):
    """The website's part: draw today's slips until the post has gone out. All of them or none."""
    day = eastern_date(now)
    rail = saved(day, root)
    if not rail or any(e.get('id') == f'tonight:{day}' and e.get('sentAt') for e in log_book.get('posts', [])):
        return {}
    try:
        return draw(rail, folder)
    except Exception as error:              # the card post still has its words
        log(f"today's slips not drawn: {error}")
        return {}


def images(rail, opener=None):
    """Every slip's live address in order, or [] until the website has them all."""
    import buffer_post
    urls = [buffer_post.live_card_url(card['key'], opener) for card in rail['cards']]
    good = all(urls) and all(buffer_post.ticket_art_live(url) and buffer_post.plain_art_live(url) for url in urls)
    return urls if good else []


def attach(guid, text, due, now, opener=None, log=print, root=ROOT):
    """(pictures for the day's card post, wait). Waiting means a later pass can still make the post's time."""
    rail = saved(str(guid).removeprefix('tonight:'), root)
    if not rail:
        return [], False
    import tonights_card
    if tonights_card.SWIPE not in text:         # one of these plays has been pulled or has started
        return [], False
    urls = images(rail, opener)
    return urls, not urls and due - now > LAST


def without_swipe(text):
    """The card's words without the ask to swipe, for when it goes out with no pictures."""
    import tonights_card
    return text.replace(f'{tonights_card.SWIPE}\n\n', '')


def ready(now, log_book, opener=None, root=ROOT):
    """Is today's card due, with its slips up or no time left to wait for them? Reads only our own website."""
    day = eastern_date(now)
    rail = saved(day, root)
    if not rail or any(e.get('id') == f'tonight:{day}' and not e.get('cancelledAt') and not e.get('deletedAt')
                       for e in log_book.get('posts', [])):
        return False
    due = gates.when(rail['due'])
    return due - BEFORE <= now < due + timedelta(hours=1) and (now >= due - LAST or bool(images(rail, opener)))


def main():
    import argparse
    import release_queue
    import run
    import tonights_card
    import x_post
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--spec', type=Path)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()

    def board(now):
        ctx = gates.Stores().as_of(now)
        release_queue.merge_context(ctx, run.CONF)
        return ctx, tonights_card.plays(ctx.first, ctx.latest, ctx.games, x_post.load_log(), now)

    if not args.spec:
        _, rows = board(datetime.now(timezone.utc))
        print(json.dumps([{'play': row['id'], 'starts': f'{begins.astimezone(gates.EASTERN):%-I:%M %p}',
                           'bet': tonights_card.line(row, {})} for begins, row in rows], indent=1, ensure_ascii=False))
        return 0
    spec = json.loads(args.spec.read_text(encoding='utf-8'))

    def attempt():
        now = datetime.now(timezone.utc)
        ctx, rows = board(now)
        rail, held = build(spec, rows, ctx.games, now)
        if rail:
            try:
                return rail, None, draw(rail, ROOT / 'work' / 'rail' / rail['day'])
            except ValueError as error:
                return None, f'{error}. A slip holds about five lines of 45 characters: shorten them, or use two reasons', {}
        return None, held, {}

    if not args.publish:
        rail, held, drawn = attempt()
        print(json.dumps({'state': 'held' if held else 'preview', 'reason': held, 'pictures': [str(p) for p in drawn.values()]}, indent=1))
        return 1 if held else 0
    with run.Lock(run.CONF / 'run.lock', wait=run.RUN_LOCK_WAIT):
        run.sync()
        rail, held, drawn = attempt()
        day = rail and rail['day']
        if rail and any(e.get('id') == f'tonight:{day}' and not e.get('cancelledAt') and not e.get('deletedAt')
                        for e in x_post.load_log().get('posts', [])):
            rail, held = None, "Today's card is already scheduled on X"
        if rail:
            target = path(day)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(rail, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
            run.commit_log(datetime.now(timezone.utc), push=True, paths=(FOLDER + '/',))
    print(json.dumps({'state': 'held' if held else 'published', 'reason': held, 'due': rail and rail['due'],
                      'pictures': [str(p) for p in drawn.values()]}, indent=1))
    return 1 if held else 0


if __name__ == '__main__':
    raise SystemExit(main())
