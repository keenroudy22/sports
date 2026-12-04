"""Players the lead looked at and left off today's card, so nothing can put them back (owner, Dec 3).

That morning the lead ruled out Colby Parkinson and took him out of the queue, and the desk's next run admitted him
again. "You should've caught Parkinson prior": once a play is posted it is ours, so the no has to hold beforehand.
Every admission route asks ``refusal`` first, and the football queue asks again before a play goes out, so a play that
is still waiting is withdrawn (Dec 4). The list is private, one Eastern day long, and never touches a posted play.

Usage: scripts/passed_today.py add "Colby Parkinson" --why "two targets in each of his last two" [--tickets]
       scripts/passed_today.py remove "Colby Parkinson"
       scripts/passed_today.py list
"""
import argparse
import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from sports_refresh import eastern_date

CONF = Path(os.environ.get('KEENROUDY_CONF') or (Path.home() / '.config' / 'keenroudy'))
SIDE = re.compile(r'\s+(?:over|under)\s', re.I)


def path():
    return CONF / 'passed-today.json'


def plain(name):
    text = unicodedata.normalize('NFKD', str(name or '')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.sub(r'[^a-z ]', '', text.replace('-', ' ')).split())


def rows(now):
    """Today's list; a file from another day, or one that cannot be read, is empty."""
    try:
        saved = json.loads(path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    day = eastern_date(now).isoformat()
    return [row for row in saved if isinstance(row, dict) and row.get('day') == day and plain(row.get('player'))]


def players(candidate):
    """Every player a straight or a ticket names."""
    found = []
    for row in candidate.get('legs') or [candidate]:
        if isinstance(row, dict):
            title = str(row.get('title') or '')
            found.append(plain(row.get('player') or row.get('_player') or (SIDE.split(title)[0] if SIDE.search(title) else '')))
    return [name for name in found if name]


def refusal(candidate, now=None):
    """Why this play may not be admitted today, or None."""
    named = players(candidate)
    for row in rows(now or datetime.now(timezone.utc)):
        if plain(row['player']) in named and (row.get('tickets') is True or not candidate.get('legs')):
            return (f"{row['player']} was ruled out for today: {row.get('why') or 'no reason saved'}. "
                    'That is final for the day; pick someone else or leave the place empty')
    return None


def save(kept):
    path().parent.mkdir(parents=True, exist_ok=True)
    temp = path().with_suffix('.tmp')
    temp.write_text(json.dumps(kept, indent=1) + '\n', encoding='utf-8')
    temp.replace(path())


def waiting(name):
    """Plays still in the private queue for this player; the next release pass withdraws the ones the list covers."""
    import release_queue
    return [row.get('id') for row in release_queue.load(CONF).get('plays', [])
            if plain(name) in players(row.get('pick') or {})]


def main(argv=None, now=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('action', choices=('add', 'remove', 'list'))
    parser.add_argument('player', nargs='?')
    parser.add_argument('--why', default='')
    parser.add_argument('--tickets', action='store_true', help='keep the player off tickets too, not only straights')
    args = parser.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    kept = rows(now)
    if args.action != 'list':
        if not plain(args.player):
            parser.error('name the player')
        if args.action == 'add' and not args.why.strip():
            parser.error('--why is what the desk reads when it is refused')
        kept = [row for row in kept if plain(row['player']) != plain(args.player)]
        if args.action == 'add':
            kept.append({'day': eastern_date(now).isoformat(), 'player': args.player.strip(), 'why': args.why.strip(),
                         'tickets': args.tickets, 'at': now.strftime('%Y-%m-%dT%H:%M:%SZ')})
        save(kept)
    print(json.dumps({'ruledOutToday': kept, **({'stillQueued': waiting(args.player)} if args.action == 'add' else {})},
                     indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
