"""Bounded runtime release checks. Full suites remain mandatory at deployment.

Exact current price, exposure, hard news, report schema and caption/art checks
still execute on every ticket in run.release_private. These regressions protect
that boundary without running unrelated model experiments under the send lock.
"""
import os
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    'test_integrity', 'test_gates', 'test_staking', 'test_release_queue',
    'test_moneyline_release', 'test_moneyline_projection_agreement',
    'test_nba_moneyline_agreement', 'test_post_windows', 'test_parlay_caption',
    'test_social_age_notice', 'test_discord_post', 'test_record_audit',
    'test_publication_guard', 'test_chef_picks', 'test_daily_straight_card',
    'test_prop_ticket_release', 'test_community_unit_settlement',
)


# Names whose values are private destinations or keys on the desk's Mac.
PRIVATE_NAME = re.compile(r'WEBHOOK|TOKEN|SECRET|PASSWORD|NTFY|API_KEY|_KEY$|^DISCORD_|^BUFFER_|^X_|^SHARP_API$')
PRIVATE_LINK = re.compile(r'https?://[^\s\'")\]]*discord(?:app)?\.com/api/webhooks/[^\s\'")\]]+', re.I)


def desk_setting_names(path=None):
    """Names (never values) set in the desk's private env file; empty when it is absent."""
    path = Path(path) if path else Path.home() / '.config' / 'keenroudy' / 'env'
    try:
        lines = path.read_text(encoding='utf-8').splitlines()
    except OSError:
        return set()
    return {line.split('=', 1)[0].strip() for line in lines
            if '=' in line and not line.lstrip().startswith('#')} - {''}


def clean_environment(env=None, settings=None):
    """Run the checks the way deployment does: without the desk's private settings.

    A real destination or key in the environment changed four Discord results on
    December 3 and put a private link in the failure text. The checks never need one.
    """
    env = os.environ if env is None else env
    listed = desk_setting_names() if settings is None else set(settings)
    removed = sorted(name for name in list(env) if name in listed or PRIVATE_NAME.search(name))
    for name in removed:
        del env[name]
    return removed


def scrub(text, env=None):
    """Failure text reaches the log and the owner's phone: never a private link or a key."""
    text = PRIVATE_LINK.sub('[private link]', str(text))
    for name, value in (os.environ if env is None else env).items():
        if len(value) >= 12 and PRIVATE_NAME.search(name):
            text = text.replace(value, f'[{name}]')
    return text


def suite(root=ROOT):
    tests = Path(root) / 'tests'
    missing = [name for name in MODULES if not (tests / (name + '.py')).is_file()]
    if missing:
        raise RuntimeError('Missing mandatory release tests: ' + ', '.join(missing))
    sys.path.insert(0, str(tests))
    return unittest.defaultTestLoader.loadTestsFromNames(MODULES)


if __name__ == '__main__':
    for name in ('SHARP_API', 'SHARP_API_KEY'):
        os.environ.pop(name, None)      # a check never reads the live price feed for a betslip link
    result = unittest.TextTestRunner(verbosity=1).run(suite())
    raise SystemExit(0 if result.wasSuccessful() else 1)
