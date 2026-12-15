"""Web-sourced facts for a candidate pick, from a headless coding agent run, verified before anyone uses them.

The local model reads what the pipeline hands it. It cannot read the web. Researched favorites need
what the web says: an official availability report, a beat reporter on a role change, a forecast for
an outdoor game. This module asks an agent's command line, running headless with only web search, for
structured facts about one game, each with a source URL, through OpenAI's `codex exec`
(KEENROUDY_RESEARCHER=codex, the owner's ChatGPT plan, with live web search in a read-only sandbox).
Nothing it says is used until verify() has fetched the URL itself and found every named person on the page.
Unverified facts are dropped, never argued from. It is off when the variable is unset or unknown.

  python scripts/researcher.py GAME_ID [--market total|spread|recYds ...]
Stdlib only.
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gates

ROOT = Path(__file__).resolve().parents[1]
KINDS = ('injury', 'role', 'weather', 'stats')
DIRECTIONS = ('for', 'against', 'neutral')
MAX_FACTS = 8
SPORTSBOOK_DOMAINS = ('draftkings.', 'fanduel.', 'betmgm.', 'caesars.', 'betrivers.', 'bet365.',
                     'fanatics.', 'hardrock.bet', 'espnbet.', 'thescore.bet')
USER_AGENT = 'KeenRoudySports/1.0 (+https://keenkooks.com/)'

PROMPT = """You are a research assistant for a small football stats site. Find sourced facts about ONE game and return
them as JSON. You never predict, never recommend, never compute a number, and never invent a source.

Game: {away} at {home}, {league}, kickoff {kickoff}.
Market being considered: {market}.{player_line}

First find who is expected to play: each team's starting quarterback and whether he is healthy, suspended or
benched; key starters listed out, doubtful or questionable; and, for a player market, that player's own status and
role this week. Then anything else a reasonable person would say bears on this market. College teams often do
not publish injury reports, so the local beat reporting and the teams' own depth charts and press conferences
matter most there.

Tie any directional claim to this exact wager's stat. More carries or a plan to
run the ball is not support for a receptions/receiving-yards over. A teammate's
injury alone is availability context, not proof this player inherits targets or
minutes: keep it neutral unless sourced reporting establishes that connection.
Do not invent that connection from positions, depth order, or an injury list.

For a player market, look for actual opportunities in a comparable lineup or role and explain why the
opponent and likely game script change those opportunities. Look for a plausible way the workload goes
the other way, especially a lead or a teammate absence that can lift an under. A season hit count
alone does not explain how the player gets there in this game. Keep missing role evidence explicit.

Look only at: official team or league injury and availability reports, the teams' own sites, and established
beat reporting (major outlets or the local paper that covers the team). Prefer reporting from the last four days.
You have room for about eight searches or page reads. Answer with what you have found by then; an answer with
two solid facts is worth more than a search that never finishes.
For each fact, give:
  kind: one of injury, role, weather, stats
  direction: "for" if it argues the market's price is wrong in the direction of "{side}", "against" if it argues
             the other way, "neutral" if it matters but does not point either way
  claim: one plain sentence, no opinion, with the numbers exactly as the source states them
  entities: the full names of the people the claim is about (players, coaches); empty for weather
  source: the exact https URL you read the fact on
  publishedAt: the date the source gives, if any

Return ONLY this JSON, nothing else:
{{"facts": [{{"kind": "...", "direction": "...", "claim": "...", "entities": ["..."], "source": "https://...", "publishedAt": "..."}}]}}
If you find nothing solid, return {{"facts": []}}."""

SETTLEMENT_PROMPT = """You are checking a completed player-prop result before a public record is graded.

Game: {away} at {home}, {league}, kickoff {kickoff}.
Player: {player}.

Find out whether this player suffered an injury during this game or left early for an injury evaluation. If so,
report when it happened (quarter/half or game time when the source gives it) and whether the player returned. Do not
infer an injury from a low stat line, reduced usage, a benching, or an absence from the second-half box score.

Use only an official team or league report, the team's own postgame coverage, or established beat reporting. For
each supported injury fact return kind "injury", direction "neutral", one plain factual claim, the player's full
name in entities, the exact https source URL, and the source date. If no trustworthy source explicitly reports an
in-game injury or evaluation for this player, return an empty facts list. Never decide how a sportsbook grades it.

Return ONLY this JSON, nothing else:
{{"facts": [{{"kind": "injury", "direction": "neutral", "claim": "...", "entities": ["{player}"],
"source": "https://...", "publishedAt": "..."}}]}}"""


ENGINES = ('codex',)
ORIGINS = ('codex researcher', 'claude researcher')     # a stored fact's origin; older facts say "claude researcher"
DEFAULT_CODEX_MODEL = 'gpt-6-sol'
DEFAULT_CODEX_REASONING = 'low'


def engine(env=None):
    """The agent that reads the web for the desk, or None when the researcher is off."""
    value = (env if env is not None else os.environ).get('KEENROUDY_RESEARCHER', '').strip().lower()
    return value if value in ENGINES else None


def enabled(env=None):
    return engine(env) is not None


def from_web(fact):
    """Did this fact come from the web researcher (either engine)?"""
    return fact.get('origin') in ORIGINS


def prompt_for(game, market, side, policy=None, player=None, quarterbacks=None):
    """The prompt, plus what learning has found about sources: sites whose facts kept checking out come first,
    sites whose facts kept failing the check are left out."""
    away, home = game.get('away') or {}, game.get('home') or {}
    text = PROMPT.format(away=away.get('name') or away.get('abbreviation'), home=home.get('name') or home.get('abbreviation'),
                         league=game.get('league'), kickoff=game.get('kickoff'), market=market, side=side,
                         player_line=(f'\nPlayer: {player}.' if player else '') + quarterback_line(quarterbacks))
    if not player and side in ('home', 'away'):
        selected = game.get(side) or {}
        opponent = game.get('home' if side == 'away' else 'away') or {}
        text += (f"\nSelected team: {selected.get('name') or selected.get('abbreviation')}. "
                 f"Opponent: {opponent.get('name') or opponent.get('abbreviation')}. "
                 "For and against refer to the selected team's wager. "
                 "A bare absence on the selected team's roster is availability context, "
                 "not a supporting reason. Explain the sourced impact before assigning a direction. "
                 "Keep an unresolved impact neutral and identify which team loses the player.")
    if policy is None:
        import learning
        policy = learning.load_policy()
    learned = policy.get('researcher') or {}
    if learned.get('preferDomains'):
        text += '\n\nSites whose facts have checked out for us before, worth trying first: ' + ', '.join(learned['preferDomains']) + '.'
    if learned.get('avoidDomains'):
        text += '\nSites whose facts have not checked out for us; do not use them: ' + ', '.join(learned['avoidDomains']) + '.'
    return text


def settlement_prompt_for(game, player):
    """A narrow postgame check: injury and return status only, never a sportsbook ruling."""
    away, home = game.get('away') or {}, game.get('home') or {}
    return SETTLEMENT_PROMPT.format(away=away.get('name') or away.get('abbreviation'),
                                    home=home.get('name') or home.get('abbreviation'),
                                    league=game.get('league'), kickoff=game.get('kickoff'), player=player)


# The researcher runs apart from everything else on the machine: its own empty folder (no project context, no
# memory, no instruction files), web search and page reads as its only tools, no other tool servers, and a system
# prompt that makes it a researcher and nothing else. Run from the repository with the default prompt, it had
# picked up the folder's context and spent its turns trying to run code instead of researching.
SANDBOX = Path.home() / '.config' / 'keenroudy' / 'research'
SYSTEM = ('You are a careful sports news researcher. Your only job is to answer the research request you are given, '
          'using web search and web page reads, and to return exactly the JSON it asks for. You have no other tools '
          'and no other task: never write code, run commands, or discuss anything but the request.')
def quarterback_line(quarterbacks):
    """The quarterbacks to ask about by name: everyone who has started for each team this season, latest first."""
    parts = [f"{team}: {', '.join(names)}" for team, names in (quarterbacks or {}).items() if names]
    if not parts:
        return ''
    return ('\nQuarterbacks who have started this season (latest first), whose status you must confirm first: '
            + '; '.join(parts) + '.')


CODEX_SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['facts'], 'properties': {'facts': {
    'type': 'array', 'items': {'type': 'object', 'additionalProperties': False,
                               'required': ['kind', 'direction', 'claim', 'entities', 'source', 'publishedAt'],
                               'properties': {'kind': {'type': 'string', 'enum': list(KINDS)},
                                              'direction': {'type': 'string', 'enum': list(DIRECTIONS)},
                                              'claim': {'type': 'string'}, 'entities': {'type': 'array', 'items': {'type': 'string'}},
                                              'source': {'type': 'string'}, 'publishedAt': {'type': 'string'}}}}}}


def codex_model(env=None):
    return (env if env is not None else os.environ).get('KEENROUDY_RESEARCHER_MODEL', '').strip() or DEFAULT_CODEX_MODEL


def codex_reasoning(env=None):
    value = (env if env is not None else os.environ).get('KEENROUDY_RESEARCHER_REASONING', '').strip().lower()
    return value if value in ('low', 'medium', 'high', 'xhigh', 'max') else DEFAULT_CODEX_REASONING


def run_codex(prompt, runner=subprocess.run, timeout=120, folder=None, env=None):
    """`codex exec`'s last message (the JSON the prompt asks for), or None when the command fails or is missing.

    Codex runs in the researcher's own empty folder, read-only, with live web search and no approvals to wait on,
    answers to a JSON schema, and writes its last message to a file; it has no system-prompt flag, so the researcher's
    role leads the prompt. Sign in once with `codex login` (the ChatGPT plan); the desk never holds a key for it."""
    folder = Path(folder or SANDBOX)
    folder.mkdir(parents=True, exist_ok=True)
    schema, answer = folder / 'facts.schema.json', folder / 'codex-answer.json'
    schema.write_text(json.dumps(CODEX_SCHEMA), encoding='utf-8')
    if answer.exists():
        answer.unlink()
    command = ['codex', 'exec', '--skip-git-repo-check', '--ephemeral', '--model', codex_model(env),
               '--config', f'model_reasoning_effort="{codex_reasoning(env)}"', '--sandbox', 'read-only',
               '--config', 'web_search="live"', '--config', 'approval_policy="never"', '--cd', str(folder),
               '--output-schema', str(schema), '--output-last-message', str(answer), f'{SYSTEM}\n\n{prompt}']
    try:
        result = runner(command, capture_output=True, text=True, timeout=timeout, cwd=str(folder))
    except (OSError, subprocess.TimeoutExpired):
        return None
    try:
        return answer.read_text(encoding='utf-8')
    except OSError:
        return None if result.returncode else (result.stdout or None)


def ask(prompt, runner=subprocess.run, env=None):
    """The configured engine's answer to the research prompt, or None."""
    return run_codex(prompt, runner, env=env) if engine(env) == 'codex' else None


def extract(text):
    """The facts list from the model's answer, tolerating prose around the JSON."""
    if not text:
        return []
    start, end = text.find('{'), text.rfind('}')
    if start < 0 or end <= start:
        return []
    try:
        payload = json.loads(text[start:end + 1])
    except ValueError:
        return []
    facts = payload.get('facts') if isinstance(payload, dict) else None
    return [f for f in (facts or []) if isinstance(f, dict)][:MAX_FACTS]


def shape(fact, game_id, index, now, origin=None):
    """A fact in the run's shape, unverified, with anything malformed dropped."""
    kind = str(fact.get('kind') or '').lower()
    direction = str(fact.get('direction') or '').lower()
    source = str(fact.get('source') or '')
    claim = str(fact.get('claim') or '').strip()
    entities = [str(e).strip() for e in (fact.get('entities') or []) if str(e).strip()]
    host = urlparse(source).netloc.lower().removeprefix('www.')
    published = fact.get('publishedAt') or None
    try:
        published_at = datetime.fromisoformat(str(published).replace('Z', '+00:00')) if published else None
        if published_at and published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
    except ValueError:
        published_at = None
    recent = bool(published_at and now - timedelta(days=7) <= published_at <= now + timedelta(hours=1))
    if kind not in KINDS or direction not in DIRECTIONS or not source.startswith('https://') or not claim \
            or any(domain in host for domain in SPORTSBOOK_DOMAINS) or not recent:
        return None
    return {'id': f'web-{game_id}-{index}', 'kind': kind, 'direction': direction, 'claim': claim[:400], 'entities': entities[:6],
            'source': source, 'publishedAt': published, 'retrievedAt': gates.stamp(now), 'verified': False,
            'origin': origin or 'codex researcher'}


def fetch_text(url, opener=None, timeout=20):
    """The visible text of a page, or None when it cannot be read."""
    try:
        if opener:
            raw = opener(url)
        else:
            request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                if response.status != 200:
                    return None
                raw = response.read(2_000_000)
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return None
    text = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw)
    text = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    return html.unescape(re.sub(r'\s+', ' ', text)).lower()


def verify(fact, opener=None):
    """Fetch the source and require every named person's surname on the page; weather needs the page alone."""
    page = fetch_text(fact['source'], opener)
    if page is None:
        return dict(fact, verified=False, verifyNote='source could not be read')
    missing = [name for name in fact.get('entities') or [] if name.split()[-1].lower() not in page]
    if missing:
        return dict(fact, verified=False, verifyNote=f"not on the page: {', '.join(missing)}")
    if fact['kind'] in ('injury', 'role') and not fact.get('entities'):
        return dict(fact, verified=False, verifyNote='an injury or role fact must name someone')
    if fact['kind'] in ('injury', 'role') and not status_near_name(fact, page):
        return dict(fact, verified=False, verifyNote="the page does not put the claim's status next to the name")
    return dict(fact, verified=True)


STATUS_WORDS = ('out', 'doubtful', 'questionable', 'probable', 'injur', 'hurt', 'suspend', 'ruled', 'return',
                'practice', 'limited', 'start', 'starter', 'starting', 'backup', 'bench', 'available', 'active',
                'inactive', 'reserve', 'surgery', 'concussion', 'protocol', 'sidelined', 'expected to play',
                'will not play', 'did not', 'depth chart', 'game-time', 'week-to-week', 'day-to-day', 'season-ending')
NEAR = 300                  # characters either side of the name


# A sentence ends at . ! ? or ; followed by space, but not after "jr", "sr", "st" or a lone initial.
SENTENCE_END = re.compile(r'(?<!\bjr)(?<!\bsr)(?<!\bst)(?<!\b[a-z])[.!?;](?=\s)')
PRONOUN = re.compile(r'\s*(?:he|she|they|his|her|their)\b')
NEGATED = re.compile(r"(?:\bnot|n't|\bno longer|\bnever)\s+(?:\w+\s+){0,2}$")


def negated(text, at):
    """Whether the word at `at` is negated by a not/never/no longer just before it."""
    return bool(NEGATED.search(text[max(0, at - 40):at]))


def claim_scope(page, start, end):
    """The text a name's claim may come from: its own sentence, plus the next one when it opens with a pronoun
    ("Horvath was hurt Saturday. He is out."), never another player's sentence. At most NEAR characters each way."""
    low, high = max(0, start - NEAR), min(len(page), end + NEAR)
    before = [m.end() for m in SENTENCE_END.finditer(page, low, start)]
    begin = before[-1] if before else low
    after = SENTENCE_END.search(page, end, high)
    finish = after.end() if after else high
    if after and PRONOUN.match(page, finish):
        following = SENTENCE_END.search(page, finish, high)
        finish = following.end() if following else high
    return begin, finish


def status_near_name(fact, page):
    """An injury or lineup claim counts only when a status word from the claim itself sits in the same sentence as
    the person's name on the page (audit Dec 14: "X is out. Y is active." verified "X is active"). The full name is
    used when the page prints it, else the surname. A negated status ("is not active") does not confirm the plain
    one, and the plain one does not confirm a negated claim."""
    claim = str(fact.get('claim') or '').lower()
    words = {}
    for w in STATUS_WORDS:
        found = re.search(r'\b' + re.escape(w), claim)
        if found:
            words[w] = negated(claim, found.start())
    if not words:
        return True         # the claim names no status to look for; the name check stands alone
    for name in fact.get('entities') or []:
        full = ' '.join(name.lower().split())
        surname = full.split()[-1] if full else ''
        if not surname:
            continue
        target = full if full in page else surname
        for match in re.finditer(re.escape(target), page):
            begin, finish = claim_scope(page, match.start(), match.end())
            for w, negative in words.items():
                for hit in re.finditer(r'\b' + re.escape(w), page[begin:finish]):
                    if negated(page, begin + hit.start()) == negative:
                        return True
    return False


def research(game, market, side, runner=subprocess.run, opener=None, now=None, player=None, quarterbacks=None, env=None):
    """Verified facts for one game and market. Empty when the researcher is silent or nothing survives."""
    now = now or datetime.now(timezone.utc)
    answer = ask(prompt_for(game, market, side, player=player, quarterbacks=quarterbacks), runner, env)
    origin = 'codex researcher'
    shaped = [s for s in (shape(f, game['id'], i, now, origin) for i, f in enumerate(extract(answer))) if s]
    checked = [verify(f, opener) for f in shaped]
    return [f for f in checked if f['verified']], [f for f in checked if not f['verified']]


def settlement_injury(game, player, runner=subprocess.run, opener=None, now=None, env=None):
    """Whether a postgame injury search completed, plus verified and unverified facts about this player.

    An empty verified list is meaningful only when ``checked`` is true. The caller still applies the listed book's
    official settlement; this function never turns an injury into a push or void.
    """
    now = now or datetime.now(timezone.utc)
    answer = ask(settlement_prompt_for(game, player), runner, env)
    if answer is None:
        return {'checked': False, 'facts': [], 'dropped': []}
    start, end = answer.find('{'), answer.rfind('}')
    try:
        payload = json.loads(answer[start:end + 1])
    except (json.JSONDecodeError, TypeError):
        return {'checked': False, 'facts': [], 'dropped': []}
    if not isinstance(payload, dict) or not isinstance(payload.get('facts'), list):
        return {'checked': False, 'facts': [], 'dropped': []}
    surname = str(player or '').split()[-1].lower()
    shaped = [s for s in (shape(f, game['id'], i, now, 'codex researcher')
                          for i, f in enumerate(payload['facts'][:MAX_FACTS]))
              if s and s.get('kind') == 'injury'
              and any(str(entity).split()[-1].lower() == surname for entity in s.get('entities') or [])]
    verified = [verify(f, opener) for f in shaped]
    return {'checked': True, 'facts': [f for f in verified if f['verified']],
            'dropped': [f for f in verified if not f['verified']]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('game_id')
    parser.add_argument('--market', default='total')
    parser.add_argument('--side', default='over')
    args = parser.parse_args(argv)
    slate = json.loads((ROOT / 'site' / 'data' / 'slate.json').read_text(encoding='utf-8'))
    game = next((g for g in slate.get('games', []) if g['id'] == args.game_id), None)
    if not game:
        sys.exit(f'{args.game_id} is not in the slate')
    kept, dropped = research(game, args.market, args.side)
    print(f'{len(kept)} verified facts, {len(dropped)} dropped')
    for fact in kept:
        print(f"  [{fact['direction']}] {fact['kind']}: {fact['claim']}\n      {fact['source']}")
    for fact in dropped:
        print(f"  dropped ({fact.get('verifyNote')}): {fact['claim'][:100]}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
