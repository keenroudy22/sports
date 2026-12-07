"""Words that cannot appear in a hosted page or outbound public message.

The check is deliberately word-bounded: a player's name and ordinary phrases
such as "No automatic betting" are not claims about the publishing system.
"""
import re


BANNED = re.compile(
    r"\b(?:launchd|pipeline|deskRuns|desk runs?|next run|automated|automation|"
    r"I look again|hosted refresh|every 5 min|every 30 min|climb check|"
    r"behind the scenes|pre-post review|delivery checks|release schedule|"
    r"data status|scans?|scheduled check|the desk|the owner|kitchen.s closed|"
    r"ladder step)\b|closed to new entries at \d{1,2}:\d{2}", re.I)


def issues(text):
    return bool(BANNED.search(str(text or '')))


def timing_keys(value):
    if isinstance(value, list):
        return any(timing_keys(child) for child in value)
    if not isinstance(value, dict):
        return False
    for key, child in value.items():
        name = re.sub(r'[^a-z]', '', str(key).lower())
        if name in ('deskruns', 'launchd', 'startcalendarinterval'):
            return True
        if name == 'runs' and isinstance(child, list) and any(
                isinstance(row, dict) and {'h', 'm'} <= set(row) for row in child):
            return True
        if timing_keys(child):
            return True
    return False


def review_issue(review):
    """Why a review's public words would stop the site build; None when every one may be published.

    The reason, role, countercase and each source fact reach the public page. One posted play whose
    source fact said "the desk" blocked every site publish on Dec 7, so admission refuses it first.
    """
    review = review if isinstance(review, dict) else {}
    texts = [(field, review.get(field)) for field in ('why', 'role', 'countercase', 'risk')]
    texts += [('source fact', source.get('fact')) for source in review.get('sources') or []
              if isinstance(source, dict)]
    for field, value in texts:
        found = BANNED.search(str(value or ''))
        if found:
            return (f'The {field} says "{found.group(0)}", which the public site cannot show; '
                    'rewrite it in plain words about the game')
    return None
