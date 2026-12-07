import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run


class KnownTeammateAbsencesTests(unittest.TestCase):
    """Dec 7: a Dallas out-list published Dec 5 cancelled Pickens' X post and held Lamb."""

    def setUp(self):
        self.pick = dict(athleteId='pickens', gameIds=['game'], quotedAt='2026-12-07T11:46:10Z',
                         title='George Pickens OVER 5.5 receptions')
        self.ctx = SimpleNamespace(
            games={'game': dict(league='NFL', away=dict(id='6', name='Dallas Cowboys'),
                                home=dict(id='26', name='Seattle Seahawks'))},
            player_team={'pickens': '6'}, names={'pickens': 'George Pickens', 'dak': 'Dak Prescott'},
            starters={'NFL-6': 'dak'}, injuries={'NFL-6': {'dak': dict(name='Dak Prescott', position='QB')}})
        self.fact = dict(kind='injury', direction='neutral', verified=True, origin='codex researcher',
                         source='https://www.seahawks.com/news/week-13-injury-report-seahawks-vs-cowboys',
                         publishedAt='2026-12-05',
                         entities=['Jake Ferguson', 'Jonathan Mingo', 'KaVontae Turpin', 'Tyler Booker'],
                         claim='Dallas ruled out Jake Ferguson with knee and ankle injuries, Jonathan Mingo with '
                               'an ankle injury, and KaVontae Turpin with a toe injury.')

    def test_teammates_out_before_the_price_do_not_pull_the_play(self):
        self.assertTrue(run.hard(self.fact))
        self.assertEqual(run.relevant_facts(self.pick, [self.fact], self.ctx), [])
        self.assertIsNone(run.release_pull_reason(self.pick, run.relevant_facts(self.pick, [self.fact], self.ctx)))
        self.assertIsNone(run.unresolved_availability(run.relevant_facts(self.pick, [self.fact], self.ctx)))

    def test_real_news_still_holds(self):
        cases = (
            dict(self.fact, entities=self.fact['entities'] + ['George Pickens']),
            dict(self.fact, claim=self.fact['claim'] + ' George Pickens is doubtful.'),
            dict(self.fact, entities=['Dak Prescott'], claim='Dallas ruled out Dak Prescott.'),
            dict(self.fact, claim=self.fact['claim'].replace('Jake Ferguson', 'backup quarterback Joe Milton')),
            dict(self.fact, publishedAt='2026-12-07'),
            dict(self.fact, publishedAt=''),
            dict(self.fact, direction='against'),
            dict(self.fact, entities=[]),
            dict(self.fact, kind='role'),
        )
        for fact in cases:
            with self.subTest(fact=fact):
                self.assertFalse(run.known_teammate_absences(self.pick, fact, self.ctx))
                self.assertEqual(run.relevant_facts(self.pick, [fact], self.ctx), [fact])
        self.assertFalse(run.known_teammate_absences(dict(self.pick, quotedAt=None), self.fact, self.ctx))

    def test_totals_are_unchanged(self):
        total = dict(gameIds=['game'], quotedAt='2026-12-07T11:46:10Z', marketType='total')
        self.assertFalse(run.known_teammate_absences(total, self.fact, self.ctx))


if __name__ == '__main__':
    unittest.main()
