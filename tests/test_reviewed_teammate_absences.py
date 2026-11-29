import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run


class ReviewedTeammateAbsencesTests(unittest.TestCase):
    def setUp(self):
        self.names = ['Matthew Bergeron', 'Jahan Dotson', 'Zachariah Branch']
        self.pick = dict(athleteId='pitts', gameIds=['game'], quotedAt='2026-11-29T16:51:49Z',
                         dossier={'reports': [dict(text=n + ' (ATL) is listed Out.',
                            numbers={'status': 'Out'}, source='https://www.espn.com/player/' + str(i))
                            for i, n in enumerate(self.names)]})
        self.ctx = SimpleNamespace(games={'game': dict(league='NFL',
            away=dict(id='1', name='Atlanta Falcons', short='Falcons', abbreviation='ATL'),
            home=dict(id='2', name='Minnesota Vikings', short='Vikings', abbreviation='MIN'))},
            player_team={'pitts': '1'}, names={'pitts': 'Kyle Pitts Sr.'}, starters={'NFL-1': 'qb'},
            injuries={'NFL-1': {str(i): dict(name=n, position='G' if i == 0 else 'WR',
                status='Out', reportedAt='2026-11-27T20:00Z') for i, n in enumerate(self.names)}})
        self.fact = dict(kind='injury', direction='neutral', verified=True, origin='codex researcher',
            source='https://www.atlantafalcons.com/news/report', entities=self.names, claim='Atlanta ruled out starting left guard Matthew Bergeron, '
            'No. 2 wide receiver Jahan Dotson, and wide receiver Zachariah Branch against Minnesota, '
            'with no Falcons listed as questionable or doubtful.')

    def test_same_reviewed_report_does_not_veto_receptions(self):
        self.assertTrue(run.reviewed_teammate_absences(self.pick, self.fact, self.ctx))
        self.assertEqual(run.relevant_facts(self.pick, [self.fact], self.ctx), [])

    def test_reviewed_shared_diagnosis_and_negative_status_tail(self):
        for key in ('1', '2'):
            self.ctx.injuries['NFL-1'][key]['injury'] = 'Hamstring'
        fact = dict(self.fact, entities=self.names[1:], claim=
            "Falcons receivers Jahan Dotson and Zachariah Branch are out with hamstring injuries; "
            "the team's game report lists no players as questionable or doubtful.")
        self.assertTrue(run.reviewed_teammate_absences(self.pick, fact, self.ctx))
        self.assertFalse(run.reviewed_teammate_absences(self.pick,
            dict(fact, claim=fact['claim'].replace('hamstring', 'knee')), self.ctx))

    def test_inactive_list_confirms_the_same_previously_out_players(self):
        fact = dict(self.fact, claim='Atlanta listed Jahan Dotson, Zachariah Branch '
                    'and starting left guard Matthew Bergeron as inactive.')
        self.assertTrue(run.reviewed_teammate_absences(self.pick, fact, self.ctx))

    def test_new_status_selected_player_and_quarterback_still_block(self):
        for change in ({'status': 'Questionable'}, {'position': 'QB'},
                       {'reportedAt': '2026-11-29T16:55:00Z'}):
            ctx = copy.deepcopy(self.ctx)
            ctx.injuries['NFL-1']['0'].update(change)
            self.assertFalse(run.reviewed_teammate_absences(self.pick, self.fact, ctx))
        pick = dict(self.pick, athleteId='0', _team='1')
        self.assertFalse(run.reviewed_teammate_absences(pick, self.fact, self.ctx))

    def test_no_review_unknown_name_or_extra_role_claim_still_block(self):
        for fact in (dict(self.fact, direction='against'), dict(self.fact, verified=False), dict(self.fact, source=''),
                     dict(self.fact, entities=self.names + ['New Absence']),
                     dict(self.fact, claim=self.fact['claim'] + ' Pitts will have limited snaps.'),
                     dict(self.fact, claim=self.fact['claim'].replace('Jahan Dotson,', 'Jahan Dotson is questionable,'))):
            self.assertFalse(run.reviewed_teammate_absences(self.pick, fact, self.ctx))
        self.assertFalse(run.reviewed_teammate_absences(dict(self.pick, dossier={}), self.fact, self.ctx))


if __name__ == '__main__':
    unittest.main()
