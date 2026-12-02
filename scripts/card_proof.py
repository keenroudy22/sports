"""A second pair of eyes on every straight's card (owner, Dec 2: use the Mac's full potential).

The local model looks at the finished picture without being told what it should say and copies down what is printed.
Code compares that with the play. The model never decides or holds anything: when two separate looks agree that the
player, side, number, price, book or stake is wrong, the owner gets one phone alert. If the model is busy, slow or
missing the card is simply not read. Each card is read once, within a few hours of going out.

Tested Dec 2 on 60 published singles with no false alarm, at two to six seconds each; tickets are not read yet.

  python3 scripts/card_proof.py CARD.png PLAY.json     read one card and print what differs
"""
import argparse
import base64
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import timedelta
from pathlib import Path

import gates
import llm

CONF = Path(os.environ.get('KEENROUDY_CONF') or (Path.home() / '.config' / 'keenroudy'))
KEEP = 200
TIMEOUT = 60
WINDOW = timedelta(hours=3)
PER_PASS = 5
LOOKS = ('Copy exactly what is printed on this sports betting card. Do not guess or correct anything.',
         'Read this betting card slowly, one line at a time, and write down only the words and numbers you can see.')
LEG = {'type': 'object', 'properties': {'player': {'type': 'string'}, 'bet': {'type': 'string'}},
       'required': ['player', 'bet'], 'additionalProperties': False}
SCHEMA = {'type': 'object', 'properties': {
    'bets': {'type': 'array', 'items': LEG}, 'odds': {'type': 'string'}, 'book': {'type': 'string'},
    'risk_units': {'type': 'string'}}, 'required': ['bets', 'odds', 'book', 'risk_units'], 'additionalProperties': False}
STATS = {'pts': 'point|pts', 'reb': 'reb', 'ast': 'assist|ast', 'fg3m': 'three|3pt', 'rec': 'catch|reception',
         'recYds': 'rec', 'rushYds': 'rush', 'passYds': 'pass', 'car': 'carr', 'att': 'attempt', 'cmp': 'completion'}


def plain(value):
    text = unicodedata.normalize('NFKD', str(value or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', text.lower())


def figures(value):
    """Numbers in a printed string; a printed minus may be any dash."""
    return re.findall(r'[+-]?\d+(?:\.\d+)?', re.sub('[−–—]', '-', str(value or '')))


def bets(play):
    """What the card has to say for each bet: (player, acceptable numbers, side or None, stat word or None)."""
    out = []
    for leg in play.get('legs') or [play]:
        line = leg.get('line')
        player = leg.get('player') or (re.split(r'\s(?:OVER|UNDER)\s', leg.get('title') or '')[0]
                                       if leg.get('athleteId') else None)
        if not player or not isinstance(line, (int, float)) or leg.get('direction') not in ('over', 'under'):
            return None                                  # a game line or an older shape: not this reader's job
        numbers = {f'{line:g}'}
        if leg['direction'] == 'over' and line % 1:
            numbers.add(f'{int(line + .5)}')             # over 24.5 is printed 25+
        out.append((player, numbers, leg['direction'], STATS.get(leg.get('stat') or leg.get('market'))))
    return out


def differences(play, seen):
    """{what: what the picture says that the play does not}, empty when they agree."""
    want = bets(play)
    if want is None:
        return {}
    out, printed = {}, seen.get('bets') or []
    if len(printed) != len(want):
        out['count'] = f'{len(printed)} bets printed, {len(want)} expected'
    for player, numbers, side, stat in want:
        row = next((b for b in printed if plain(player) in plain(b.get('player')) + plain(b.get('bet'))), None)
        if not row:
            out[f'{player} name'] = f'{player} is not on it'
            continue
        text = f"{row.get('bet')} {row.get('player')}"
        found = {n.lstrip('+') for n in figures(text)}
        if not numbers & found:
            out[f'{player} line'] = f"{player}: printed {row.get('bet')!r}, expected {' or '.join(sorted(numbers))}"
        other = 'under' if side == 'over' else 'over'
        if re.search(rf'\b{other}\b', text, re.I) and not re.search(rf'\b{side}\b', text, re.I):
            out[f'{player} side'] = f'{player}: printed {other}, expected {side}'
        if stat and not re.search(stat, text, re.I):
            out[f'{player} stat'] = f"{player}: printed {row.get('bet')!r}, expected {stat.split('|')[0]}"
    odds = play.get('odds')
    if isinstance(odds, int) and f'{odds:+d}' not in figures(seen.get('odds')):
        out['price'] = f"price printed {seen.get('odds')!r}, expected {odds:+d}"
    if play.get('book') and plain(play['book']) not in plain(seen.get('book')):
        out['book'] = f"book printed {seen.get('book')!r}, expected {play['book']}"
    units = play.get('riskUnits')
    if isinstance(units, (int, float)) and f'{units:g}' not in {f'{float(n):g}' for n in figures(seen.get('risk_units'))}:
        out['stake'] = f"stake printed {seen.get('risk_units')!r}, expected {units:g}u"
    return out


def look(image, prompt, send=None):
    body = {'model': llm.model_name(), 'stream': False, 'think': False, 'format': SCHEMA, 'keep_alive': llm.KEEP_ALIVE,
            'options': {'num_ctx': llm.NUM_CTX, 'temperature': 0, 'num_predict': 700},
            'messages': [{'role': 'user', 'content': prompt + ' "bets" has one entry for each player on the card: the '
                          'player, and the bet with its number and stat.', 'images': [base64.b64encode(image).decode()]}]}
    raw = (send or llm.transport)(f'{llm.base_url()}/api/chat', body, {}, TIMEOUT)
    return json.loads(llm.strip_thinking(json.loads(raw)['message']['content']))


def read(play, image, send=None):
    """What two separate looks agree is wrong, as short plain strings. Raises llm.LLMUnavailable when it cannot look."""
    if bets(play) is None:
        return []
    try:
        wrong = differences(play, look(image, LOOKS[0], send))
        again = differences(play, look(image, LOOKS[1], send)) if wrong else {}
    except (KeyError, ValueError, TypeError) as error:
        raise llm.LLMUnavailable(f'card reading came back malformed: {type(error).__name__}') from None
    return [text for what, text in wrong.items() if what in again]


def load(conf=None):
    try:
        return json.loads((Path(conf or CONF) / 'card-proof.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save(state, conf=None):
    path = Path(conf or CONF) / 'card-proof.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = dict(sorted(state.items(), key=lambda kv: kv[1].get('at', ''))[-KEEP:])
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(kept, indent=1, sort_keys=True), encoding='utf-8')
    temporary.replace(path)


def fetched(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'KooknSports/1.0'})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read(16 * 1024 * 1024)


def waiting(log_book, now, state):
    """Posts with a card that went out in the last few hours and have not been read."""
    return [e for e in log_book.get('posts', [])
            if e.get('kind') in ('buffer:play', 'buffer:nba-trial') and e.get('id') not in state
            and (e.get('discord') or {}).get('image') and e.get('postedAt')
            and timedelta(0) <= now - gates.when(e['postedAt']) <= WINDOW]


def sweep(log_book, plays, now, *, log=print, alert=None, conf=None, send=None, fetch=fetched):
    """Read the new cards. ``plays`` is a callable, so nothing is loaded when there is nothing new. Never raises."""
    if os.environ.get('KEENROUDY_CARD_PROOF') == '0':
        return
    try:
        state = load(conf)
        posts = waiting(log_book, now, state)
        known = plays() if posts else {}
        for entry in [e for e in posts if e['id'] in known and not known[e['id']].get('legs') and bets(known[e['id']])][:PER_PASS]:
            key, play = entry['id'], known[entry['id']]
            try:
                wrong = read(play, fetch(entry['discord']['image']), send)
            except (OSError, llm.LLMUnavailable) as error:
                log(f'card proof: {key} not read ({type(error).__name__}); tried again on the next pass')
                return
            state[key] = {'at': now.isoformat(timespec='seconds'), 'wrong': wrong}
            save(state, conf)
            log(f'card proof: {key} ' + ('; '.join(wrong) if wrong else 'matches the play'))
            if wrong and alert:
                alert("Kook'n card looks wrong", f"{play.get('player') or play.get('title') or key}: {'; '.join(wrong)}")
    except Exception as error:                # the reader is a courtesy; delivery never waits on it
        log(f'card proof unavailable ({type(error).__name__})')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('card')
    parser.add_argument('play')
    args = parser.parse_args(argv)
    wrong = read(json.loads(Path(args.play).read_text()), Path(args.card).read_bytes())
    print(json.dumps(wrong, indent=1))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
