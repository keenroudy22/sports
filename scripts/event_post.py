#!/usr/bin/env python3
"""One event post (a launch, teaser or milestone for the Tasting Menu or a holiday event) with its card.

Owner, Dec 9: "get some better graphics for these events/climbs we do... just words will never get attraction."
An event carries the Tasting Menu board or a PNG made for it. Lists people save (hit rates, the day's menu) may go out as
words alone with --text-only (owner, Dec 21: "not everything needs a graphic").

  run.sh py scripts/event_post.py --key tasting-menu-teaser:2026-12-10 --text-file PATH --menu-board "COURSE 1 TONIGHT"
  run.sh py scripts/event_post.py --key low-and-slow-launch:2026-12-11 --text-file PATH --low-slow-board "FIRST COOK SATURDAY"
  run.sh py scripts/event_post.py --key soup-bowls-launch:2026-12-18 --text-file PATH --image work/events/soup.png
  run.sh py scripts/event_post.py --key owner-slip:2027-01-01 --text-file PATH --owner-slip CROPPED.png --slip-checked --channel plays
  ... add --go to publish. Without --go it only checks the words and writes the card for a look.

Publishing: the Discord channel named by --channel first (the upload is the durable image), then X through Buffer with
that image, then one buffer:hype row in the post log. A key posts once. Dollar amounts are allowed only on the Tasting
Menu and Low & Slow boards, and only the amounts the board itself shows ($50 start, the money riding, $500 and
$1,000). A full-rollover challenge made for the day (Open to Close) lists its own with --amounts.
--channel (owner, Dec 19: posts were in the wrong places): plays for anything to bet, recaps for records and results,
wins for a cashed ticket. Low & Slow (owner, Dec 11) is run 7: $50 cooks into $1,000 by Christmas Day, one oven hour a day."""
import argparse
import hashlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work' / 'events'


def menu_state(ctx=None):
    """Where the Tasting Menu stands, from the Climb ledger: next course, its step and the money riding into it."""
    import gates
    import ladder
    ctx = ctx or gates.Stores().as_of(datetime.now(timezone.utc))
    if ended := ladder.menu_refusal(ctx):
        raise SystemExit(ended)
    where = ladder.state(*ladder.with_nba(ctx))
    if where['run'] < ladder.CHRISTMAS_RUN or ladder.low_slow(where['run']):
        raise SystemExit('The Tasting Menu is not the current Climb run' + (
            '; Low & Slow is (use --low-slow-board)' if ladder.low_slow(where['run']) else ''))
    riding = where['banked'] + where['stake']
    nxt = ladder.course(where['run'], where['step'], riding, riding, ladder.after_dinner_served(where))
    return {'course': nxt, 'step': where['step'], 'stake': where['stake'], 'banked': 0}


def slow_state(ctx=None):
    """Where Low & Slow stands, from the Climb ledger: the next oven hour and the money riding into it.
    The board may go out before the first cook (the launch), so only a burnt or finished roast stops it."""
    import gates
    import ladder
    ctx = ctx or gates.Stores().as_of(datetime.now(timezone.utc))
    where = ladder.state(*ladder.with_nba(ctx), getattr(ctx, 'now', None))
    if ended := ladder.low_slow_ended(where):
        raise SystemExit(ended)
    if not ladder.low_slow(where['run']):
        raise SystemExit('Low & Slow is not the current Climb run')
    return {'course': f"Hour {where['step']}", 'step': where['step'], 'stake': where['stake'], 'banked': 0}


def allowed_amounts(state):
    import ticket_kit
    return tuple(sorted({'$50', '$500', '$1,000', '$1000', ticket_kit.money(float(state['stake']))}))


def check_text(text, amounts=()):
    import buffer_post
    import public_copy
    import social_style
    import x_post
    problems = []
    length = x_post.tweet_length(buffer_post.with_age_notice(text))   # what X really gets, with the 21+ line
    if length > 280:
        problems.append(f'too long for X ({length} of 280 with the 21+ line)')
    problems += x_post.x_style(text)
    if public_copy.issues(text):
        problems.append('public copy rule (betting-advice wording)')
    problems += social_style.privacy_issues(text, challenge=amounts)
    if 'santa' in text.lower():
        problems.append('Secret Santa never goes public')
    return problems


def render_board(state, kicker, out, slow=False):
    import pick_card
    import ticket_cards
    board = ticket_cards.low_slow_board_card if slow else ticket_cards.menu_board_card
    card = board(dict(state, kicker=kicker))
    import ticket_kit
    problems = ticket_kit.qa(card, 'menu-board')
    if problems:
        raise SystemExit('; '.join(problems))
    pick_card.render(card.svg(), out)
    return out


def discord_hook(channel):
    import discord_post
    return {'plays': discord_post.webhook, 'recaps': discord_post.recaps_webhook,
            'wins': discord_post.wins_webhook}[channel]()


def publish(key, text, image_path, amounts, now=None, *, channel, owner_slip=False):
    import buffer_post
    import discord_post
    import run
    import x_post
    with run.Lock(run.CONF / 'run.lock', wait=2400):
        now = now or datetime.now(timezone.utc)
        log = x_post.load_log()
        if any(entry.get('id') == key for entry in log['posts']):
            raise SystemExit(f'{key} already posted')
        webhook = discord_hook(channel)
        if not webhook:
            raise SystemExit(f'the Discord {channel} webhook is not set; nothing was posted')
        art = {}
        if image_path:
            image = (Path(image_path).read_bytes(), 'image/png', f'kookn-{key.split(":")[0]}.png')
            art = {'image_url': 'https://keenkooks.com/event.png', 'fetch': lambda _url: image}
        receipt = discord_post.send_message(webhook, text, return_receipt=True, **art,
                                            **({'challenge': amounts} if amounts else {}))
        image_url = (receipt or {}).get('image')
        if image_path and not image_url:
            raise SystemExit('Discord sent the post without a durable image; X was not scheduled')
        due = buffer_post.free_slot(now + timedelta(minutes=3), buffer_post.taken(log, now))
        post_id = buffer_post.create_post(text, buffer_post.x_channel()['id'], due, image_url=image_url)
        stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        entry = {'id': key, 'kind': 'buffer:hype', 'postedAt': stamp, 'dueAt': due.strftime('%Y-%m-%dT%H:%M:%SZ'),
                 'bufferPostId': post_id, 'textHash': x_post.text_hash(text), 'queuedText': text, 'card': bool(image_path),
                 'cardTheme': 'owner-screenshot' if owner_slip else 'event' if image_path else 'none',
                 'discord': {'state': 'sent', 'sentAt': stamp, 'channel': channel, 'messageId': (receipt or {}).get('id')}}
        if image_path:                  # the uploaded attachment's own URL is the receipt (desk_health checks for it)
            entry['image'] = image_url
            entry['discord'].update(image=image_url, attachmentReceipt=image_url, attachmentState='attached')
        if owner_slip:                  # buffer_post.owner_slip_post reads this: a real slip has no style mark
            entry['ownerSlip'] = {'sha256': hashlib.sha256(image[0]).hexdigest(), 'checked': True}
        if amounts:
            entry['climbAmounts'] = list(amounts)
        log['posts'].append(entry)
        x_post.save_log(log)
        print(run.commit_log(now, paths=('data/x-posted.json',)))
        return entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--key', required=True, help='unique id, e.g. tasting-menu-teaser:2026-12-10')
    parser.add_argument('--text-file', required=True)
    art = parser.add_mutually_exclusive_group(required=True)
    art.add_argument('--menu-board', metavar='KICKER', help='draw the Tasting Menu board with this top line')
    art.add_argument('--low-slow-board', metavar='KICKER', help='draw the Low & Slow roast board with this top line')
    art.add_argument('--image', help='a finished 1080x1350 PNG for another event')
    art.add_argument('--owner-slip', metavar='PNG', help="the owner's own bet slip, cropped, when they ask for it to be posted")
    art.add_argument('--text-only', action='store_true', help='a list people save, with no card')
    parser.add_argument('--channel', required=True, choices=('plays', 'recaps', 'wins'),
                        help='Discord channel: plays = anything to bet, recaps = records and results, wins = a cashed ticket')
    parser.add_argument('--amounts', default='', help="with --image: a full-rollover challenge's own dollars, like '$100 $177 $1,000'")
    parser.add_argument('--slip-checked', action='store_true',
                        help='with --owner-slip: you opened the picture and it shows no bet ID, account name or balance')
    parser.add_argument('--go', action='store_true', help='publish (otherwise check and draw only)')
    args = parser.parse_args(argv)
    if ':' not in args.key:
        parser.error('--key needs a name and a date, like tasting-menu-teaser:2026-12-10')
    text = Path(args.text_file).read_text(encoding='utf-8').strip()
    amounts = ()
    if args.menu_board or args.low_slow_board:
        slow = bool(args.low_slow_board)
        state = slow_state() if slow else menu_state()
        amounts = allowed_amounts(state)
        OUT.mkdir(parents=True, exist_ok=True)
        image = render_board(state, args.low_slow_board or args.menu_board, OUT / f"{args.key.replace(':', '-')}.png",
                             slow=slow)
    elif args.text_only:
        image = None
    else:
        image = Path(args.image or args.owner_slip)
        if not image.is_file() or image.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n':
            parser.error(f'{image} is not a PNG')
        amounts = tuple(args.amounts.split())
    problems = check_text(text, amounts)
    if args.image:
        import social_style
        if not social_style.current_png(image, challenge=amounts):
            # The queue check cancels an unattested card minutes later, after Discord already has it (Dec 19).
            problems.append('the card has no current style mark (render it with pick_card.render; dollars need --amounts)')
    if args.owner_slip:                 # owner, Jan 1: "post that banger", "with my pic"
        if not args.key.startswith('owner-slip:'):
            problems.append('an owner slip needs a key like owner-slip:2027-01-01')
        if args.channel == 'recaps':
            problems.append('an owner slip goes to plays before the game or wins after it')
        if not args.slip_checked:
            problems.append('open the picture first: no bet ID, account name or balance, then add --slip-checked')
    print(text)
    print(f"\ncard: {image or 'none (text only)'}")
    if problems:
        print('NOT READY:\n- ' + '\n- '.join(problems))
        return 1
    if not args.go:
        print('ready (add --go to publish)')
        return 0
    entry = publish(args.key, text, image, amounts, channel=args.channel,
                    **({'owner_slip': True} if args.owner_slip else {}))
    print(f"scheduled on X for {entry['dueAt']} (Buffer {entry['bufferPostId']}); Discord {entry['discord']['messageId']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
