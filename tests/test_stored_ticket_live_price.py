"""The ticket is priced from the same live moneylines its release check reads (Dec 20)."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import prop_ticket_review
import release_queue
import run
import stored_ticket


class LivePrice(unittest.TestCase):
    def test_preview_builds_from_the_live_football_market(self):
        old = {'id': 'NFL-1', 'league': 'NFL', 'market': {'awayML': '-171'}}
        new = dict(old, market={'awayML': '-173'})
        hoops = {'id': 'NBA-2', 'league': 'NBA'}
        ctx = SimpleNamespace(games={'NFL-1': old, 'NBA-2': hoops}, root=ROOT)
        seen = {}

        def build(spec, given, now, style):
            seen.update(given.games)
            return None, 'stop here'
        with TemporaryDirectory() as folder:
            spec = Path(folder) / 'spec.json'
            spec.write_text(json.dumps({'legs': []}))
            with mock.patch.object(stored_ticket.gates, 'Stores') as stores, \
                    mock.patch.object(release_queue, 'merge_context'), \
                    mock.patch.object(prop_ticket_review, 'nba_fixtures', return_value={}), \
                    mock.patch.object(run, 'live_games', return_value={'NFL-1': new}) as live, \
                    mock.patch.object(stored_ticket, 'build', build), \
                    mock.patch.object(sys, 'argv', ['stored_ticket.py', '--spec', str(spec)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                stores.return_value.as_of.return_value = ctx
                self.assertEqual(stored_ticket.main(), 1)
        self.assertEqual(live.call_args.args[1], {'NFL-1': old}, 'only football has that feed')
        self.assertEqual(seen, {'NFL-1': new, 'NBA-2': hoops})


if __name__ == '__main__':
    unittest.main()
