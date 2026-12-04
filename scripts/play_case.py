"""The longer case under a straight (owner, Dec 2: "I think the reasonings need to be a little better or lengthier maybe").

An X post has room for one sentence, so ``why`` stays the hook. ``case`` is the two or three facts behind it, and they go
where there is room: under the play in Discord, in our own reply on X above the betslip link, and after the reason on the
site. Every fact carries a number, and that number has to be in the review's own sourced facts, so nothing here is new
evidence. Tickets and the automated backstop have no case.
"""
import difflib
import re
from datetime import datetime, timezone

FROM = datetime(2026, 12, 3, 5, tzinfo=timezone.utc)      # the card of Dec 3 is the first that needs one
FEWEST, MOST = 2, 3
LENGTH = 90                  # two facts this long still fit on X with the link
LEAD = 'The case:'
NUMBER = re.compile(r'\d+(?:\.\d+)?')
# Owner, Dec 4: "As long as the reasonings fit and actually are good reasons not just common sense". His last few box
# scores are already in the line, so the card of Dec 5 is the first where something else has to be true as well.
REAL_FROM = datetime(2026, 12, 5, 5, tzinfo=timezone.utc)
CAUSE = re.compile(
    r"\b(?:out|without|injur\w*|on IR|return(?:s|ed|ing)?|back from|(?:came|comes|coming|is|are) back|available|starters?|starting|bench\w*|"
    r"role|share|snaps?|routes?|usage|rotation|traded?|against|on them|opponents?|allow\w*|g(?:ives?|iven|ave|iving) up|rank\w*|defen[sc]\w*|"
    r"secondary|pace|coach\w*|wind|rain|snow|mph|blowouts?|blitz\w*|back-to-back|second game in|"
    r"of (?:the|their|his) team's)\b|\b\d+% of", re.I)
STREAK = re.compile(
    r"\b(?:\w+|\d+)(?: out)? of (?:his|their|the)? ?(?:last|past|first|previous)\b|\bin each of\b|\bin a row\b|\bstraight (?:games|overs|unders)\b|"
    r"\bhit rate\b|\b(?:last|past) (?:\d+|two|three|four|five|six|seven|eight|nine|ten)\s*:|\b\d+ (?:out )?of \d+\b", re.I)
NEEDS_CAUSE = ('Every fact here is his recent games, and the line already knows those. Swap one for a real reason: who is out and what '
               'he picks up, what this opponent gives up to his spot, a bigger share of the work, or his coach\'s words')
HELP = ('"case": two or three short facts with numbers that back the reason, strongest first, like '
        '["Nine shots a game since Castle came back, down from 14.", "San Antonio has won its last four by 15 or more."]')


def spaced(text):
    """"2,4,5 rebounds" reads as one number; "1,200 yards" is left alone."""
    return re.sub(r'(?<=\d),(?=\d{1,2}(?!\d))', ', ', text)


def facts(play):
    """The saved case for a posted straight, or an empty list."""
    case = (play.get('sourceReview') or {}).get('case') if not play.get('legs') else None
    if not isinstance(case, list) or not all(isinstance(fact, str) and fact.strip() for fact in case):
        return []
    return [spaced(fact.strip()) for fact in case]


def real(text):
    """Is this a reason, rather than a count of his recent games or a better price?"""
    return bool(CAUSE.search(re.sub(r'\b(\d+) out of (\d+)', r'\1 of \2', str(text))))


def refusal(play, review, at):
    """Why this review's case is not good enough to admit, or None."""
    import nba_reviewed_props
    import social_copy
    import social_style
    import x_post
    if review.get('automated') is True:
        return None
    case = review.get('case')
    if case is None:
        return f'Add {HELP}' if at >= FROM else None
    if not isinstance(case, list) or not FEWEST <= len(case) <= MOST or len(facts({'sourceReview': review})) != len(case):
        return f'The case is {FEWEST} or {MOST} facts. Add {HELP}'
    why = str(review.get('why') or '')
    if any(re.search(r'\bmedian\b', str(line), re.I) for line in (why, *case)):
        return 'Readers do not say "median"; write what he usually plays, like "24, 29 and 21 minutes in his last three"'
    known = {float(n) for n in NUMBER.findall(' '.join(
        [why, *(str(review.get(key) or '') for key in ('role', 'matchup', 'risk', 'countercase')),
         *(str(row.get('fact') or '') for row in review.get('sources') or [] if isinstance(row, dict))]))}
    known.add(float(play['line']))
    for n, fact in enumerate(case):
        if len(fact.strip()) > LENGTH:
            return f'Keep each fact in the case to {LENGTH} characters; "{fact}" is {len(fact.strip())}'
        if not nba_reviewed_props.COUNTED.search(fact.lower()):
            return f'Every fact in the case needs a number a reader can check; "{fact}" has none'
        loose = [number for number in NUMBER.findall(fact) if float(number) not in known]
        if loose:
            return f'{", ".join(loose)} in "{fact}" is not in any sourced fact of this review; add the source or drop it'
        if any(difflib.SequenceMatcher(None, fact.lower(), other.lower()).ratio() > .8 for other in (why, *case[:n])):
            return f'"{fact}" says the same thing twice; use a different fact'
        wrong = nba_reviewed_props.reason_side_refusal(play, {'why': fact})
        if wrong:
            return wrong
        if x_post.x_style(fact) or social_style.issues(fact) or social_copy.decimal_projection(fact):
            return f'"{fact}" fails the public voice check'
    if at >= REAL_FROM and not any(real(line) for line in (why, *case)):
        return NEEDS_CAUSE
    return None


def listed(rows):
    return '\n'.join(f'• {fact}' for fact in rows)


def reply(play, url=None, book=None, lead=None):
    """Our own reply on X: as many facts as fit, strongest first, then the link when there is one."""
    import x_post
    rows = facts(play)
    tail = f'{lead or f"👉 Add it on {book}:"} {url}\nCheck the price first. 21+ only' if url else '21+ only'
    while rows:
        text = f'{LEAD}\n{listed(rows)}\n\n{tail}'
        if x_post.tweet_length(text) <= x_post.LIMIT:
            return text
        rows = rows[:-1]
    return None


def after(why, play):
    """The reason with its case, as one paragraph for the site."""
    rows = [fact if fact.endswith(('.', '!', '?')) else f'{fact}.' for fact in facts(play)]
    return ' '.join([str(why).strip(), *rows]) if why and rows else why
