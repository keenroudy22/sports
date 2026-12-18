#!/usr/bin/env python3
"""Record or review bowl lineup checks (scripts/bowl_checks.py explains the gate).

    bowl_check.py list [--date YYYY-MM-DD] [--days N]
        College football postseason games on that Eastern date (default today) and their check state.
    bowl_check.py add --game CFB-401874405 --status clear|changed --note "..." --source https://... [--source ...]
                      [--home-points N] [--total-points N]
        Validate against the stored slate and append one row to data/bowl-checks/<season>.jsonl.
        With --status changed, --home-points moves the home side's projected margin (negative lowers it) and
        --total-points the total; the board then shows "Adjusted for bowl absences". The note must name who is out,
        e.g. "ALA: 4 draft opt-outs, RB Crowell, 2 OL out, OC fired". Without an adjustment, "changed" holds the
        projection.

A check needs a real source you read (team release, beat reporter, the school's depth chart, a reported opt-out
list). Never add one without reading it. A correction is a new row; the newest row for a game wins.
Standard library only, no network.
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bowl_checks
from sports_refresh import eastern_date

ROOT = Path(__file__).resolve().parents[1]
SLATE = ROOT / 'site' / 'data' / 'slate.json'


def load_games(slate=None):
    path = Path(slate) if slate else SLATE
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return {g['id']: g for g in data.get('games', []) if isinstance(g, dict) and g.get('id')}


def matchup(game):
    side = lambda key: (game.get(key) or {}).get('abbreviation') or (game.get(key) or {}).get('name') or '?'
    return f"{side('away')} at {side('home')}"


def listing(games, checks, day, days=1):
    last = day + timedelta(days=max(1, days) - 1)
    rows = [g for g in games.values() if bowl_checks.applies(g)
            and day <= eastern_date(datetime.fromisoformat(g['kickoff'].replace('Z', '+00:00'))) <= last]
    lines = []
    for game in sorted(rows, key=lambda g: (g['kickoff'], g['id'])):
        block = bowl_checks.state(game, checks)
        label = 'ADJUSTED' if block['adjusted'] else {'pending': 'PENDING', 'clear': 'CLEAR', 'changed': 'CHANGED'}[block['status']]
        when = datetime.fromisoformat(game['kickoff'].replace('Z', '+00:00'))
        adj = block['adjustment']
        moved = f" home {adj['homePoints']:+g}, total {adj['totalPoints']:+g} |" if adj else ''
        detail = '' if block['status'] == 'pending' else f" |{moved} {block['note']} (checked {block['checkedAt']})"
        lines.append(f"{label:8} {game['id']:16} {when:%Y-%m-%d %H:%MZ} {matchup(game)}{detail}")
    return lines


def main(argv=None, now=None, store=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--slate', help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest='command', required=True)
    show = sub.add_parser('list', help="postseason CFB games and their check state")
    show.add_argument('--date', help='Eastern date YYYY-MM-DD (default today)')
    show.add_argument('--days', type=int, default=1, help='how many days from --date (default 1)')
    add = sub.add_parser('add', help='append one reviewed check')
    add.add_argument('--game', required=True)
    add.add_argument('--status', required=True, choices=bowl_checks.STATUSES)
    add.add_argument('--note', required=True)
    add.add_argument('--source', action='append', default=[], help='https URL you read; repeat for more')
    add.add_argument('--home-points', type=float, help='changed only: points added to the home projected margin')
    add.add_argument('--total-points', type=float, help='changed only: points added to the projected total')
    args = parser.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    games = load_games(args.slate)
    checks = bowl_checks.load(store)
    if args.command == 'list':
        try:
            day = date.fromisoformat(args.date) if args.date else eastern_date(now)
        except ValueError:
            print(f'bad --date {args.date!r}; use YYYY-MM-DD', file=sys.stderr)
            return 2
        lines = listing(games, checks, day, args.days)
        print('\n'.join(lines) if lines else f'No college football postseason games on {day}.')
        return 0
    if not args.source:
        print('refused: at least one --source URL is required', file=sys.stderr)
        return 2
    try:
        row = bowl_checks.new_row(games.get(args.game), args.status, args.note, args.source, now,
                                  args.home_points, args.total_points)
    except ValueError as error:
        print(f'refused: {error}', file=sys.stderr)
        return 2
    path = bowl_checks.append(row, games[args.game].get('season') or now.year, store)
    print(f"added {row['status']} check for {row['gameId']} ({matchup(games[args.game])}) to {path}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
