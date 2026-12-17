import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import panel_check as p  # noqa: E402

LEGS = ['Towns over 8.5 rebounds', 'Siakam over 17.5 points']


class PanelCheckTest(unittest.TestCase):
    def test_parse_reads_markdown_and_ignores_strays(self):
        text = '**LEG 1: OK** - 10+ in each of last 10\nnoise\nLEG 2 - CUT: ruled out at 5:30 PM\nLEG 9: OK - nope'
        got = p.parse(text, 2)
        self.assertEqual(got[1][0], 'OK')
        self.assertEqual(got[2], ('CUT', 'ruled out at 5:30 PM'))
        self.assertNotIn(9, got)

    def test_clear_only_when_two_checkers_agree_ok(self):
        ok = {1: ('OK', 'a'), 2: ('OK', 'b')}
        self.assertTrue(p.summarize(LEGS, {'codex': ok, 'local': ok, 'gemini': None})[0])
        clear, _, flags = p.summarize(LEGS, {'codex': ok, 'local': None, 'gemini': None})
        self.assertFalse(clear)
        self.assertIn('only 1 checker', flags[-1])

    def test_any_cut_unsure_or_gap_needs_verifying(self):
        ok = {1: ('OK', 'a'), 2: ('OK', 'b')}
        cut = {1: ('OK', 'a'), 2: ('CUT', 'questionable, ankle')}
        clear, _, flags = p.summarize(LEGS, {'codex': ok, 'local': cut})
        self.assertFalse(clear)
        self.assertEqual(flags, ['LEG 2: local says CUT - questionable, ankle'])
        clear, _, flags = p.summarize(LEGS, {'codex': ok, 'local': {1: ('OK', 'a')}})
        self.assertEqual(flags, ['LEG 2: local gave no answer'])

    def test_local_answer_becomes_lines(self):
        fake = lambda *a, **k: {'legs': [{'leg': 1, 'verdict': 'OK', 'note': 'x'}]}  # noqa: E731
        self.assertEqual(p.parse(p.run_local('q', LEGS, choose=fake), 2), {1: ('OK', 'x')})

    def test_web_and_facts_prompts_differ(self):
        self.assertIn('web sources', p.prompt(LEGS, '', True))
        self.assertIn('ONLY the facts', p.prompt(LEGS, 'facts', False))
        self.assertIn('LEG 2: Siakam', p.prompt(LEGS, '', True))


if __name__ == '__main__':
    unittest.main()
