"""Bowl lineup checks: the reviewed, append-only store that gates college postseason projections.

Owner, Dec 18: the board showed FAU beating UConn 33-30 in a bowl UConn led 28-0 at half. The score model
(v2, elo-total) learns from regular-season results only; it knows nothing about opt-outs, the transfer portal,
bowl injuries or a coach who left. So a college postseason game (CFB, ESPN seasonType 3) shows no projected
winner, win chance or lean, and the desk takes no model read from it, until a person has checked both rosters
and appended a row here with a source:

    data/bowl-checks/<season>.jsonl   one JSON object per line, never edited, newest row for a game wins
      gameId     "CFB-401874405"
      checkedAt  ISO UTC time of the check
      status     "clear"   = no material absences, the projection may show
                 "changed" = key starters out or a coaching change, the projection stays on hold
      note       short public note ("FAU starting QB and two DL opted out")
      sources    one or more https URLs
      homePoints optional, "changed" only: points added to the home side's projected margin (negative lowers it)
      totalPoints optional, "changed" only: points added to the projected total

      homeLine, bookTotal  optional: the book's home spread and total when the check was made (saved by the tool)

Owner, Dec 30 (Louisville without its quarterback and seven more, ours Auburn by 5.5, the book by 14.5): roster points
alone are too small. In the 22 bowls with a changed lineup before that day our adjusted margin missed by 13.1 points,
the closing line by 12.9 and the average of the two by 12.8 (typical error 16.3, 15.6 and 15.8). So a changed row that
saved a line shows the halfway point. A small sample; recheck after the bowls.

Owner, Dec 18 ("update your score predictions"): a "changed" row with an adjustment shows an UPDATED projection,
"Adjusted for bowl absences": the stored model margin and total plus the adjustment, the two scores recomputed from
them and the win chance recomputed with the model's own conversion (a normal on the margin with the forecast's sd).
A "changed" row without an adjustment keeps the projection on hold. The note must say who is out.

The stored forecasts are never touched; only what the board displays and what the desk may select changes.
Standard library only.
"""
import copy
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'data' / 'bowl-checks'
STATUSES = ('clear', 'changed')
NOTE_MAX = 200

PENDING_TITLE = 'Bowl lineup check pending'
CHANGED_TITLE = 'Lineup changed: projection on hold'
CLEAR_TITLE = 'Lineup checked'
ADJUSTED_TITLE = 'Adjusted for bowl absences'
ADJUSTMENT_MAX = 28        # points; a bigger swing is a typo or a different game, not a lineup adjustment
PENDING_NOTE = ('No projected winner until both rosters are checked for opt-outs, transfers, '
                'injuries and coaching changes.')


def applies(game):
    """A college football postseason game: bowls, the playoff and its championship."""
    return bool(game) and game.get('league') == 'CFB' and game.get('seasonType') == 3


def stamp(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def _moment(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else None


def https(url):
    try:
        parts = urlsplit(str(url))
    except ValueError:
        return False
    return parts.scheme == 'https' and bool(parts.netloc) and ' ' not in str(url)


def row_problems(row):
    """Why a stored or proposed row is not a usable check; [] when it is."""
    problems = []
    if not isinstance(row, dict):
        return ['not an object']
    if not str(row.get('gameId') or '').startswith('CFB-'):
        problems.append('gameId must be a CFB game id')
    if row.get('status') not in STATUSES:
        problems.append(f"status must be one of {', '.join(STATUSES)}")
    note = row.get('note')
    if not isinstance(note, str) or not note.strip():
        problems.append('note is required')
    elif len(note) > NOTE_MAX:
        problems.append(f'note is longer than {NOTE_MAX} characters')
    sources = row.get('sources')
    if not isinstance(sources, list) or not sources:
        problems.append('at least one source URL is required')
    elif not all(https(url) for url in sources):
        problems.append('every source must be an https URL')
    if _moment(row.get('checkedAt')) is None:
        problems.append('checkedAt must be an ISO time with a zone')
    for key in ('homePoints', 'totalPoints'):
        if key not in row:
            continue
        value = row[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
                or abs(value) > ADJUSTMENT_MAX:
            problems.append(f'{key} must be a number of points between -{ADJUSTMENT_MAX} and {ADJUSTMENT_MAX}')
        elif row.get('status') != 'changed':
            problems.append('an adjustment needs status changed')
    for key, low, high in (('homeLine', -70, 70), ('bookTotal', 15, 120)):
        value = row.get(key)
        if key in row and (isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high):
            problems.append(f'{key} must be a number between {low} and {high}')
    return problems


def adjustment(row):
    """{'homePoints', 'totalPoints'} from a changed row that carries one, else None."""
    if not row or row.get('status') != 'changed' or not ({'homePoints', 'totalPoints'} & set(row)):
        return None
    out = {'homePoints': float(row.get('homePoints') or 0), 'totalPoints': float(row.get('totalPoints') or 0)}
    return {**out, **{key: float(row[key]) for key in ('homeLine', 'bookTotal') if key in row}}


def win_prob(margin, sd):
    """The model's own margin-to-chance conversion (model_v2: a normal on the margin)."""
    return 0.5 * (1 + math.erf(margin / (sd * math.sqrt(2))))


def adjust_snapshot(snapshot, block):
    """A copy of a stored v2 snapshot moved by the check's adjustment; the stored row is never changed.

    Margin and total move by the adjustment, each side's points are recomputed from them, the win chance comes from
    the same normal the model used with the snapshot's own margin sd, and the 80% ranges shift with their means.
    """
    adj = (block or {}).get('adjustment')
    if not snapshot or not adj or snapshot.get('margin') is None or snapshot.get('total') is None:
        return snapshot
    out = copy.deepcopy(snapshot)
    margin = float(snapshot['margin']) + adj['homePoints']
    total = float(snapshot['total']) + adj['totalPoints']
    if adj.get('homeLine') is not None:
        margin = (margin - adj['homeLine']) / 2      # a home spread of -14.5 is home by 14.5
    if adj.get('bookTotal') is not None:
        total = (total + adj['bookTotal']) / 2
    out['margin'], out['total'] = round(margin, 2), round(total, 2)
    out.setdefault('home', {})['points'] = round((total + margin) / 2, 1)
    out.setdefault('away', {})['points'] = round((total - margin) / 2, 1)
    sd = (snapshot.get('sd') or {}).get('margin')
    out['homeWinProb'] = round(win_prob(margin, sd), 3) if isinstance(sd, (int, float)) and sd > 0 else None
    for key, delta in (('margin', margin - float(snapshot['margin'])), ('total', total - float(snapshot['total']))):
        bounds = (out.get('range80') or {}).get(key)
        if isinstance(bounds, list) and len(bounds) == 2:
            out['range80'][key] = [round(bounds[0] + delta, 1), round(bounds[1] + delta, 1)]
    out['bowlAdjustment'] = {**adj, 'note': block.get('note'), 'checkedAt': block.get('checkedAt'),
                             'modelMargin': snapshot['margin'], 'modelTotal': snapshot['total']}
    return out


def load(store=None):
    """gameId -> the newest valid check, reading every season file in append order.

    A malformed line is skipped, never repaired: the store is append-only and a correction is a new row.
    """
    folder = Path(store) if store is not None else STORE
    latest = {}
    for path in sorted(folder.glob('*.jsonl')) if folder.is_dir() else []:
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row_problems(row):
                continue
            latest[row['gameId']] = row  # append order wins: a later row is the correction
    return latest


def state(game, checks):
    """The public check block for a postseason CFB game, or None for every other game.

    {'status': 'pending'|'clear'|'changed', 'held': bool, 'adjusted': bool, 'adjustment': {...}|None,
     'title', 'note', 'checkedAt', 'sources'}
    """
    if not applies(game):
        return None
    row = (checks or {}).get(game.get('id'))
    if not row:
        return {'status': 'pending', 'held': True, 'adjusted': False, 'adjustment': None, 'title': PENDING_TITLE,
                'note': PENDING_NOTE, 'checkedAt': None, 'sources': []}
    changed, adj = row['status'] == 'changed', adjustment(row)
    title = ADJUSTED_TITLE if adj else CHANGED_TITLE if changed else CLEAR_TITLE
    return {'status': row['status'], 'held': changed and not adj, 'adjusted': bool(adj), 'adjustment': adj,
            'title': title, 'note': row['note'].strip(), 'checkedAt': row['checkedAt'], 'sources': list(row['sources'])}


def held(game, checks):
    """True when the projection for this game must not be shown or used: postseason CFB without a clear check."""
    block = state(game, checks)
    return bool(block and block['held'])


def grade_note(block, player=False):
    """The board's reason a model grade is missing on a held game's line."""
    if block['status'] == 'pending':
        return f"{block['title']}: no model read until the rosters are checked"
    if block.get('adjusted') and player:
        return f"Lineup changed: player projections on hold ({block['note']})"
    return f"{block['title']}: {block['note']}"


def new_row(game, status, note, sources, now=None, home_points=None, total_points=None):
    """Validate a proposed check against its game and return the row to append; raises ValueError."""
    if not game:
        raise ValueError('unknown game: not on the stored slate')
    if not applies(game):
        raise ValueError(f"{game.get('id')} is not a college football postseason game (seasonType 3)")
    if game.get('completed'):
        raise ValueError(f"{game.get('id')} is already final; a lineup check is a pregame review")
    row = {'gameId': game['id'], 'checkedAt': stamp(now or datetime.now(timezone.utc)), 'status': status,
           'note': (note or '').strip(), 'sources': [str(url).strip() for url in (sources or []) if str(url).strip()]}
    if home_points is not None:
        row['homePoints'] = home_points
    if total_points is not None:
        row['totalPoints'] = total_points
    market = game.get('market') or {}
    if adjustment(row):
        for key, value in (('homeLine', market.get('spread')), ('bookTotal', market.get('total'))):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                row[key] = value
    problems = row_problems(row)
    if problems:
        raise ValueError('; '.join(problems))
    return row


def append(row, season, store=None):
    """Append one validated row to <store>/<season>.jsonl. Never rewrites an existing line."""
    problems = row_problems(row)
    if problems:
        raise ValueError('; '.join(problems))
    folder = Path(store) if store is not None else STORE
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{int(season)}.jsonl'
    with path.open('a') as handle:
        handle.write(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')
    return path
