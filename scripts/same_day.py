#!/usr/bin/env python3
"""The same-day $100 to $1,000 (Open to Close) on the site's Climb page (owner, Dec 19 and 21).

data/same-day/legs.jsonl is append-only: one row when a leg is posted, one when it settles. A leg goes in only after its
public post, with that post's key, so the page never shows a leg nobody saw. Dollars follow the posted price; nothing here
touches the straights record.

  run.sh py scripts/same_day.py list
  run.sh py scripts/same_day.py leg --date 2026-12-25 --leg 1 --bet "Spurs -3.5" --game "Spurs at Knicks" --time "12:00 PM" \\
      --odds -130 --book DraftKings --post open-to-close:2026-12-25
  run.sh py scripts/same_day.py settle --date 2026-12-25 --leg 1 --result win --final "112-104"
"""
import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = 'data/same-day/legs.jsonl'
START, GOAL, LEGS = 100, 1000, 4
RESULTS = ('win', 'loss', 'push')


def rows(root=ROOT):
    path = Path(root) / STORE
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []


def pays(stake, odds):
    return round(stake * (1 + (odds / 100 if odds > 0 else 100 / -odds)), 2)


def runs(found):
    """Every day's run, newest first: its legs in order with the money in and the money back."""
    days = {}
    for row in found:
        legs = days.setdefault(row['date'], {})
        if row['kind'] == 'leg':
            legs.setdefault(row['leg'], {k: row[k] for k in ('leg', 'bet', 'game', 'time', 'odds', 'book')} | {'result': None, 'final': None})
        elif row['leg'] in legs and legs[row['leg']]['result'] is None:
            legs[row['leg']].update(result=row['result'], final=row.get('final'))
    out = []
    for day in sorted(days, reverse=True):
        money, state, made = START, 'open', []
        for number in sorted(days[day]):
            leg = days[day][number]
            made.append({**leg, 'stake': money, 'returns': pays(money, leg['odds'])})
            if leg['result'] == 'win':
                money = made[-1]['returns']
            elif leg['result'] == 'loss':
                money, state = 0, 'ended'
        if state == 'open' and made and made[-1]['leg'] == LEGS and made[-1]['result']:
            state = 'done'
        out.append({'date': day, 'state': state, 'money': money, 'legs': made})
    return out


def public(root=ROOT):
    return {'start': START, 'goal': GOAL, 'of': LEGS, 'runs': runs(rows(root))}


def refusal(row, found, posted):
    """Why this row cannot go in, or None."""
    day = next((r for r in runs(found) if r['date'] == row['date']), {'legs': [], 'state': 'open'})
    legs = {leg['leg']: leg for leg in day['legs']}
    if row['kind'] == 'settle':
        if row['leg'] not in legs:
            return 'That leg is not on the page'
        return 'That leg is already settled; a correction is a new dated note' if legs[row['leg']]['result'] else None
    if row['leg'] in legs:
        return 'That leg is already on the page'
    if day['state'] != 'open' or not 1 <= row['leg'] <= LEGS:
        return 'That run is over'
    if row['leg'] != len(legs) + 1 or any(not leg['result'] for leg in legs.values()):
        return 'The leg before it has to be posted and settled first'
    if row['odds'] == 0 or -100 < row['odds'] < 100:
        return 'The price is not an American price'
    if row['post'] not in posted:
        return 'No public post has that key; post the leg first'
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('list', 'leg', 'settle'))
    parser.add_argument('--date', type=lambda v: date.fromisoformat(v).isoformat())
    parser.add_argument('--leg', type=int)
    parser.add_argument('--odds', type=int)
    parser.add_argument('--result', choices=RESULTS)
    for name in ('bet', 'game', 'time', 'book', 'post', 'final'):
        parser.add_argument('--' + name)
    args = parser.parse_args(argv)
    found = rows()
    if args.command == 'list':
        print(json.dumps(public(), indent=1))
        return 0
    wanted = ('date', 'leg', 'bet', 'game', 'time', 'odds', 'book', 'post') if args.command == 'leg' else ('date', 'leg', 'result', 'final')
    row = {'kind': args.command, **{name: getattr(args, name) for name in wanted}}
    if missing := [name for name, value in row.items() if value in (None, '')]:
        parser.error('missing ' + ', '.join('--' + name for name in missing))
    posts = json.loads((ROOT / 'data/x-posted.json').read_text(encoding='utf-8')).get('posts', [])
    seen = {p.get('id') for p in posts if p.get('tweetId') or (p.get('discord') or {}).get('messageId')}
    if why := refusal(row, found, seen):
        print(f'Not added: {why}')
        return 1
    path = ROOT / STORE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as out:
        out.write(json.dumps({**row, 'at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}, sort_keys=True) + '\n')
    print('Added; it shows on the Climb page after the next publish')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
