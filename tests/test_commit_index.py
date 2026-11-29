import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run


class ReportIndexCommit(unittest.TestCase):
    def test_the_derived_report_index_may_be_committed_with_its_reports(self):
        self.assertTrue(run.allowed('site/data/research.json'))
        self.assertFalse(run.allowed('site/data/app/record.json'))

    def test_commit_rebuilds_the_index_when_a_report_changed(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'run.py').read_text(encoding='utf-8')
        start = source.index('def commit_push')
        body = source[start:source.index('\ndef ', start + 1)]
        self.assertIn('materialize_research.build(cwd)', body)
        self.assertLess(body.index('materialize_research.build(cwd)'), body.index('changed = []'))


if __name__ == '__main__':
    unittest.main()
