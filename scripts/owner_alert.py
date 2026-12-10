"""Send the owner one phone alert about late news on a posted play (owner, Dec 8).

Gemini caught Josh Giddey's late scratch at 7:29 PM on Dec 7, but the owner heard it first from a reply on X.
Usage: run.sh py scripts/owner_alert.py "Giddey out: Bulls ML, Buzelis under" "Ruled out 6:45 PM; both plays stand."
Uses run.alert on the posted-play topic the phone subscribes to (ntfy, deduplicated for six hours, never
prints the topic). Prints sent or skipped.
"""
import sys

import run


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or not all(a.strip() for a in args):
        print('usage: owner_alert.py "title" "message"', file=sys.stderr)
        return 2
    sent = run.alert(args[0].strip()[:120], args[1].strip()[:900], click='https://keenkooks.com/',
                     topic_env=run.POSTED_PLAY_TOPIC)
    print('sent' if sent else 'skipped (no topic set, or the same alert went out in the last six hours)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
