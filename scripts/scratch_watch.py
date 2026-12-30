#!/usr/bin/env python3
"""Catch a posted player who is ruled out before kickoff (owner, Dec 21: Jalen Buckley was out an hour before anyone knew).

  run.sh py scripts/scratch_watch.py check
      Reads RotoWire's free headline feeds and ESPN's NBA and NFL injury lists, and phones the owner once per player and
      headline when it says someone in a play posted in the last 20 hours
      is out, doubtful, questionable or limited (the alert repeats the headline). launchd runs it every two minutes; the feeds
      hold only five headlines. It writes nothing public.
  run.sh py scripts/scratch_watch.py note --pick CFB-2026-W1-... --text "Buckley is out..." --source https://...
      One dated update on that play's own site page (data/play-updates/updates.jsonl, append-only). The play, its price and
      its grading never change here.
"""
import argparse
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STORE = 'data/play-updates/updates.jsonl'
STATE = Path.home() / '.config/keenroudy/scratch-watch.json'
FEED = 'https://www.rotowire.com/rss/news.php?sport='
INJURIES = 'https://site.api.espn.com/apis/site/v2/sports/{}/injuries'
KINDS = ('buffer:play', 'buffer:nba-trial', 'buffer:cbb-pick', 'buffer:community', 'buffer:menu')
WINDOW = timedelta(hours=20)
BAD = re.compile(r"\b(out|won't|will not|not (?:play|playing|available|expected)|inactive|scratched|unavailable|doubtful|questionable|"
                 r"downgraded|suspended|portal|opts? out|leaves|exits|limited|sitting|resting|misses|to miss)\b", re.I)


def plain(text):
    text = unicodedata.normalize('NFKD', text.replace('’', "'")).encode('ascii', 'ignore').decode().lower()
    text = re.sub(r"[.']", '', text)
    text = re.sub(r'\b(jr|sr|ii|iii|iv)\b', ' ', text)
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', text).split())


def when(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def plays(posts, now):
    """The bet lines of recent posted plays: (id, line, searchable words). The reason's sentences are skipped, since they
    name players already known to be out."""
    out = []
    for post in posts:
        at = (post.get('discord') or {}).get('sentAt') or post.get('sentAt')
        if post.get('kind') in KINDS and at and timedelta(0) <= now - when(at) <= WINDOW:
            for line in (post.get('queuedText') or post.get('text') or '').split('\n'):
                line = line.strip()
                if re.search(r'\d', line) and not line.endswith(('.', '!', '?')):
                    out.append((post['id'], line[:120], f' {plain(line)} '))
    return out


def headlines(xml):
    """(player, headline) for each item that sounds like a missing player."""
    found = []
    for item in ET.fromstring(xml).iter('item'):
        name, _, status = (item.findtext('title') or '').partition(':')
        if status and BAD.search(status.replace('’', "'")):
            found.append((name.strip(), status.strip()))
    return found


def listed(data):
    """(player, status) for everyone ESPN lists as out or doubtful."""
    return [(row['athlete']['displayName'], row['status']) for team in data.get('injuries') or [] for row in team.get('injuries') or []
            if (row.get('athlete') or {}).get('displayName') and row.get('status') in ('Out', 'Doubtful')]


def matches(news, open_plays):
    """One row per player, headline and posted play that names the player in full."""
    out = {}
    for name, status in news:
        if len(plain(name).split()) < 2:
            continue
        for key, title, words in open_plays:
            # Tickets shorten a leg to the last name: "Garland 6+ assists".
            if f' {plain(name)} ' in words or re.match(rf" {' '.join(plain(name).split()[1:])} \d", words):
                out.setdefault(f'{key}|{plain(name)}|{plain(status)}', (name, status, title))
    return out


def read(url):
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=15) as response:
        return response.read()


def gather(fetch=read, log=print):
    news = []
    for sport in ('NFL', 'NBA', 'CFB', 'CBB'):
        try:
            news += headlines(fetch(FEED + sport))
        except Exception as error:
            log(f'scratch watch: RotoWire {sport} not read ({type(error).__name__})')
    for league in ('basketball/nba', 'football/nfl'):
        try:
            news += listed(json.loads(fetch(INJURIES.format(league))))
        except Exception as error:
            log(f'scratch watch: ESPN {league} not read ({type(error).__name__})')
    return news


def check(now, posts, state, fetch=read, send=None, log=print):
    """Alert once for each new match; one that did not send is tried again on the next pass."""
    open_plays = plays(posts, now)
    if not open_plays:
        return state
    state = {key: at for key, at in state.items() if now - when(at) < timedelta(days=3)}
    for key, (name, status, title) in matches(gather(fetch, log), open_plays).items():
        if key in state:
            continue
        if send(f'{name}: {status}'[:120], f'In a posted play: {title}. Check your slip and any ticket with this player in it.'):
            state[key] = now.strftime('%Y-%m-%dT%H:%M:%SZ')
            log(f'scratch watch: {name}: {status} ({key.split("|")[0]})')
    return state


def updates(root=ROOT):
    """Each play's newest update, dated, for its site page."""
    path = Path(root) / STORE
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []
    return {row['pick']: row['text'] for row in sorted(rows, key=lambda row: row['at'])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('check', 'note'))
    for name in ('pick', 'text', 'source'):
        parser.add_argument('--' + name)
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    posts = json.loads((ROOT / 'data/x-posted.json').read_text(encoding='utf-8')).get('posts', [])
    if args.command == 'note':
        if not (args.pick and args.text and (args.source or '').startswith('https://')):
            parser.error('note needs --pick, --text and an https --source')
        if args.pick not in {p.get('id') for p in posts}:
            print('Not added: no public post has that id')
            return 1
        path = ROOT / STORE
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as out:
            out.write(json.dumps({'pick': args.pick, 'text': args.text, 'source': args.source, 'at': now.strftime('%Y-%m-%dT%H:%M:%SZ')},
                                 sort_keys=True) + '\n')
        print("Added; it shows on the play's page after the next publish")
        return 0
    import run
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    new = check(now, posts, state, send=lambda title, body: run.alert(title, body, click='https://keenkooks.com/', topic_env=run.POSTED_PLAY_TOPIC))
    if new != state:
        spare = STATE.with_suffix('.tmp')
        spare.write_text(json.dumps(new, indent=1))
        spare.replace(STATE)
    try:
        import lineup_watch
        games = json.loads((ROOT / 'site/data/slate.json').read_text(encoding='utf-8')).get('games', [])
        before = lineup_watch.load()
        after = lineup_watch.run(now, games, before, read,
                                 lambda title, body: run.alert(title, body, click='https://keenkooks.com/', topic_env=run.POSTED_PLAY_TOPIC))
        if after != before:
            lineup_watch.save(after)
    except Exception as error:   # game news must never stop the check on posted plays
        print(f'lineup watch: failed ({type(error).__name__})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
