import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run


class ReviewedPropNews(unittest.TestCase):
    def setUp(self):
        self.ctx = SimpleNamespace(names={'7': 'Test Player', '9': 'Test Quarterback'})
        self.pick = {'athleteId': '7', 'selectionMethod': 'sourced-football-prop-v1'}

    def test_only_the_players_own_news_counts(self):
        own = {'id': 'injury-1-7', 'entities': ['Test Player']}
        quarterback = {'id': 'injury-1-9', 'position': 'QB', 'entities': ['Test Quarterback']}
        named = {'id': 'web-3', 'entities': ['Test Player', 'Coach']}
        self.assertTrue(run.own_fact(self.pick, own, self.ctx))
        self.assertFalse(run.own_fact(self.pick, quarterback, self.ctx))
        self.assertTrue(run.own_fact(self.pick, named, self.ctx))

    def test_release_path_filters_reviewed_props_to_their_own_news(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'run.py').read_text(encoding='utf-8')
        self.assertIn("material_facts = [fact for fact in material_facts if own_fact(case, fact, ctx)]", source)
        self.assertIn("if needs_research(case) and not lineup_confirmed(kept) and not reviewed_prop:", source)


if __name__ == '__main__':
    unittest.main()
