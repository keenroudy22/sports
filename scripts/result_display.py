"""Factual public settlement copy from stored box scores; never edits a report."""
import re
from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo


DAILY_RECAP_ONLY_FROM = date(2026, 11, 22)
STRAIGHTS_RECAP_FROM = date(2026, 11, 23)
EASTERN = ZoneInfo('America/New_York')


def individual_final_suppressed(pick, kickoff=None):
    """Straight results are bundled; fun-ticket wins and corrections may post."""
    clock = (kickoff or pick.get('firstKickoff') or pick.get('kickoff')
             or (pick.get('game') or {}).get('kickoff'))
    if pick.get('correctedAt') or (pick.get('ladder') or {}).get('course') or not clock:
        return False
    try:
        instant = datetime.fromisoformat(str(clock).replace('Z', '+00:00'))
    except ValueError:
        return False
    if instant.tzinfo is None:
        return False
    day = instant.astimezone(EASTERN).date()
    if (day >= STRAIGHTS_RECAP_FROM and pick.get('result') == 'win'
            and pick.get('parlayType') != 'ladder' and (pick.get('legs') or pick.get('parlayType'))):
        return False
    return day >= DAILY_RECAP_ONLY_FROM


def player_name(pick, box_player=None):
    for value in ((box_player or {}).get('name'), pick.get('player')):
        if value and not str(value).isdigit():
            return str(value).strip()
    title = str(pick.get('title') or '')
    match = re.match(r'^(.*?)\s+(?:OVER|UNDER)\s+[-+]?\d', title, re.I)
    return match.group(1).strip() if match else 'Player'


def line_distance(pick, actual):
    """Distance from the settlement boundary using the selected side's scoring margin."""
    line = pick['line']
    return abs(actual + line) if pick.get('marketType') == 'spread' else abs(actual - line)


def spread_detail(pick):
    if pick.get('marketType') != 'spread':
        return None
    value, line = _number(pick.get('actualValue')), _number(pick.get('line'))
    if value is None or line is None:
        return None
    cover = value + line
    result = 'win' if cover > 0 else 'loss' if cover < 0 else 'push'
    if pick.get('result') != result:
        return None
    margin = 'landed on the line' if result == 'push' else f"{'cleared' if cover > 0 else 'missed'} by {abs(cover):g}"
    score = clean_actual(pick)
    return f"Final: {score} · {margin}" if score else margin


def clean_actual(pick):
    actual = str(pick.get('actual') or '').strip()
    return re.sub(r'^\d{5,}:\s*', player_name(pick) + ': ', actual)


@lru_cache(maxsize=1)
def stored_games():
    import features
    return {f"{game['league']}-{game['eventId']}": game for game in features.load()}


def box_player(pick, game=None):
    athlete = str(pick.get('athleteId') or '')
    if not athlete:
        return None
    snapshot = pick.get('settlementStats')
    if isinstance(snapshot, dict):
        row = dict(snapshot, id=athlete)
    else:
        if game is None:
            game = stored_games().get(pick.get('gameId') or (pick.get('gameIds') or [None])[0])
        row = next((row for row in (game or {}).get('players', []) if str(row.get('id')) == athlete), None)
    market, value = str(pick.get('market') or ''), _number(pick.get('actualValue'))
    # A later box revision cannot silently replace the settled stat. Until a
    # dated correction exists, omit newer contextual stats if the versions differ.
    if pick.get('result') and value is not None and row is not None and (row.get(market) != value and not
            (market in ('rec', 'recYds') and value == 0 and row.get(market) is None and row.get('pbpTgt') is not None)):
        return {'id': athlete, market: value}
    return row


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def stat_line(pick, game=None):
    if not pick.get('result') or not pick.get('athleteId'):
        return None
    row = box_player(pick, game)
    if row is None:
        return None
    market = str(pick.get('market') or '')
    value = _number(pick.get('actualValue'))
    def unit(number, singular, plural=None):
        return f'{number:g} {singular if number == 1 else (plural or singular + "s")}'
    targets = _number(row.get('tgt'))
    if targets is None:
        targets = _number(row.get('pbpTgt'))
    if market in ('recYds', 'rec'):
        catches = _number(row.get('rec'))
        if catches is None and targets is not None:
            catches = 0  # ESPN omitted the zero-catch box row but retained play-by-play targets.
        yards = _number(row.get('recYds'))
        if yards is None and market == 'recYds':
            yards = value
        catches_text = unit(catches, 'catch', 'catches') if catches is not None else None
        targets_text = unit(targets, 'target') if targets is not None else None
        parts = [f'{catches_text} on {targets_text}' if catches_text and targets_text else catches_text or targets_text]
        if market == 'recYds' and yards is not None:
            parts.append(unit(yards, 'yard'))
        return ', '.join(part for part in parts if part) or None
    if market in ('rushYds', 'car'):
        carries = _number(row.get('car'))
        yards = _number(row.get('rushYds'))
        if yards is None and market == 'rushYds':
            yards = value
        carries_text = unit(carries, 'carry', 'carries') if carries is not None else None
        yards_text = unit(yards, 'yard') if yards is not None else None
        if market == 'rushYds' and carries_text and yards_text:
            return f'{yards_text} on {carries_text}'
        return carries_text or yards_text
    if market in ('passYds', 'att', 'cmp'):
        complete, attempts = _number(row.get('cmp')), _number(row.get('att'))
        yards = _number(row.get('passYds'))
        if yards is None and market == 'passYds':
            yards = value
        parts = [f'{complete:g} of {attempts:g}' if complete is not None and attempts is not None else None,
                 unit(yards, 'yard') if yards is not None else None]
        return ', '.join(part for part in parts if part) or None
    return None


OT_FIELDS = {'car': ('otCar', 'carry', 'carries'), 'rec': ('otRec', 'catch', 'catches'),
             'rushYds': ('otRushYds', 'yard', 'yards'), 'recYds': ('otRecYds', 'yard', 'yards'),
             'passYds': ('otPassYds', 'yard', 'yards'), 'att': ('otAtt', 'attempt', 'attempts')}


def overtime_detail(pick, game=None):
    """Explain a near miss only when stored play-by-play proves overtime flipped it."""
    if pick.get('result') != 'loss' or str(pick.get('direction') or '').lower() not in ('over', 'under'):
        return None
    game = game or stored_games().get(pick.get('gameId') or (pick.get('gameIds') or [None])[0])
    periods = [side.get('periods') or [] for side in ((game or {}).get('home') or {}, (game or {}).get('away') or {})]
    if not any(len(row) > 4 for row in periods):
        return None
    row = box_player(pick, game)
    field = OT_FIELDS.get(str(pick.get('market') or ''))
    value, line = _number(pick.get('actualValue')), _number(pick.get('line'))
    if row is None or field is None or value is None or line is None:
        return None
    delta = _number(row.get(field[0]))
    if delta in (None, 0):
        return None
    regulation = value - delta
    direction = str(pick.get('direction')).lower()
    flipped = (direction == 'under' and regulation < line < value) or \
              (direction == 'over' and regulation > line > value)
    if not flipped:
        return None
    singular, plural = field[1], field[2]
    unit = singular if abs(regulation) == 1 else plural
    delta_unit = singular if abs(delta) == 1 else plural
    if delta > 0:
        turn = f'OT added {delta:g} {delta_unit} and pushed him to {value:g}'
    else:
        turn = f'OT took away {abs(delta):g} {delta_unit} and left him at {value:g}'
    return f'{regulation:g} {unit} through regulation. {turn} · missed by {abs(value - line):g}'


def detail(pick, game=None):
    """Stat line plus an exact-line margin when the saved grade agrees with it."""
    if spread := spread_detail(pick):
        return spread
    overtime = overtime_detail(pick, game)
    if overtime:
        return overtime
    base = stat_line(pick, game)
    if not base:
        return None
    value, line = _number(pick.get('actualValue')), _number(pick.get('line'))
    direction, result = str(pick.get('direction') or '').lower(), pick.get('result')
    if value is None or line is None or direction not in ('over', 'under') or result not in ('win', 'loss'):
        return base
    won = value > line if direction == 'over' else value < line
    if won != (result == 'win') or value == line:
        return base
    return f"{base} · {'cleared' if won else 'missed'} by {abs(value - line):g}"
