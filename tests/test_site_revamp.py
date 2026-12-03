"""The data behind the Dec 3 site: posted plays, recent games and straight records, never a formula beside a play."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_site  # noqa: E402
import x_post  # noqa: E402

TIP = datetime(2026, 12, 4, 1, 0, tzinfo=timezone.utc)


def box(day, *players, season=2027, kind=2):
    return {'kickoff': f'2026-11-{day:02d}T01:00:00Z', 'season': season, 'seasonType': kind,
            'players': [{'id': pid, 'dnp': dnp, 'stats': stats} for pid, dnp, stats in players]}


def line(pts, minutes=30, reb=5, ast=4, fg3m=1):
    return {'pts': pts, 'reb': reb, 'ast': ast, 'fg3m': fg3m, 'min': minutes}


class RecentGames(unittest.TestCase):
    def setUp(self):
        # Out of order on purpose; a game he sat out, one from last season and a preseason game must not count.
        self.boxes = [box(20, ('7', False, line(23))), box(10, ('7', False, line(2))), box(12, ('7', True, line(0, 0))),
                      box(15, ('7', False, line(4.0))), box(16, ('7', False, line(50)), season=2026),
                      box(17, ('7', False, line(40)), kind=1), box(22, ('8', False, line(9)))]

    def test_an_nba_plays_bars_are_his_own_games_this_season_oldest_first(self):
        pick = {'athleteId': '7', 'market': 'pts', 'line': 13.5, 'direction': 'under', 'season': 2027,
                'kickoff': '2026-12-04T01:00:00Z'}
        self.assertEqual(build_site.nba_hit_strip(pick, self.boxes), {'v': [2, 4.0, 23], 'season': [2, 3]})
        self.assertEqual(build_site.nba_hit_strip({**pick, 'direction': 'over'}, self.boxes)['season'], [1, 3])
        self.assertEqual(build_site.nba_hit_strip({**pick, 'kickoff': '2026-11-18T00:00:00Z'}, self.boxes)['v'], [2, 4.0])
        for broken in ({'line': None}, {'direction': 'home'}, {'athleteId': None}, {'athleteId': '99'}, {'kickoff': None}):
            self.assertIsNone(build_site.nba_hit_strip({**pick, **broken}, self.boxes))

    def test_a_game_page_lists_the_last_ten_games_before_tip(self):
        histories = build_site.box_histories(self.boxes, 2027)
        self.assertEqual(sorted(histories), ['7', '8'])
        self.assertEqual(build_site.recent_box_values(histories, ['7', '99'], TIP),
                         {'7': {'pts': [2, 4, 23], 'reb': [5, 5, 5], 'ast': [4, 4, 4], 'fg3m': [1, 1, 1], 'min': [30, 30, 30]}})
        self.assertEqual(build_site.recent_box_values(histories, ['7'], datetime(2026, 11, 12, tzinfo=timezone.utc))['7']['pts'], [2])
        self.assertEqual(build_site.recent_box_values(histories, ['7'], None), {})
        many = build_site.box_histories([box(d, ('7', False, line(d))) for d in range(1, 16)], 2027)
        self.assertEqual(build_site.recent_box_values(many, ['7'], TIP)['7']['pts'], list(range(6, 16)))

    def test_football_values_are_this_regular_season_before_kickoff(self):
        def row(week, rec, season=2026, kind=2):
            return {'kickoff': f'2026-10-{week:02d}T17:00:00Z', 'season': season, 'seasonType': kind, 'stats': {'rec': rec}}
        logs = {'9': [row(20, 4), row(6, 9), row(13, 0), row(1, 8, season=2025), row(2, 7, kind=1), row(27, 6)]}
        game = {'kickoff': '2026-10-27T17:00:00Z', 'season': 2026}
        self.assertEqual(build_site.recent_player_values(game, ['9', '10'], logs), {'9': {'rec': [9, 0, 4]}})


class Records(unittest.TestCase):
    def play(self, pid, result, day, league='NFL', **extra):
        return {'id': pid, 'league': league, 'result': result, 'kickoff': f'{day}T18:00:00Z', 'odds': -110, 'riskUnits': 1,
                'publishedAt': f'{day}T12:00:00Z', 'delivery': {'discordAt': f'{day}T12:00:00Z'}, **extra}

    def test_since_november_29_counts_straights_only(self):
        rows = [self.play('NFL-1', 'win', '2026-11-29'), self.play('NFL-2', 'loss', '2026-12-02'),
                self.play('NFL-3', 'win', '2026-11-28'), self.play('NFL-4', None, '2026-12-03'),
                self.play('NFL-5', 'win', '2026-12-02', parlayType='fun', legs=[{}, {}]),
                self.play('NBA-1', 'win', '2026-12-02', league='NBA')]
        records = build_site.since_records(rows)
        self.assertEqual((records['ALL']['wins'], records['ALL']['losses']), (2, 1))
        self.assertEqual((records['NFL']['wins'], records['NFL']['losses']), (1, 1))
        self.assertNotIn('CFB', records)
        self.assertEqual([p['id'] for p in build_site.straights(rows) if p['result']], ['NFL-1', 'NFL-2', 'NFL-3', 'NBA-1'])

    def test_last_night_shows_the_straights_apart_from_the_tickets(self):
        rows = [self.play('NFL-1', 'loss', '2026-12-02'), self.play('NFL-2', 'win', '2026-12-02', parlayType='fun', legs=[{}, {}])]
        slate = build_site.posted_last_slate(rows, '2026-12-03')
        self.assertEqual((slate['wins'], slate['losses']), (1, 1))
        self.assertEqual((slate['straights']['wins'], slate['straights']['losses']), (0, 1))


class PostedPlays(unittest.TestCase):
    def test_the_bet_button_uses_only_our_own_draftkings_reply(self):
        link = 'https://sportsbook.draftkings.com/?outcomes=0QA394848828%232391553767_13L42648Q11337895931Q20'
        posts = [{'id': 'NBA-1', 'slipReply': f'One tap at DraftKings 👇\n{link}'}, {'id': 'NBA-2'},
                 {'id': 'NBA-3', 'slipReply': 'https://example.com/?outcomes=1'}, {'slipReply': link}]
        self.assertEqual(build_site.slip_urls(posts), {'NBA-1': link})

    def test_a_play_chosen_by_hand_is_marked_so_no_formula_sits_beside_it(self):
        self.assertEqual(build_site.reviewed_case({'id': 'NFL-1'}), {})
        self.assertEqual(build_site.reviewed_case({'id': 'NFL-1', 'sourceReview': {'why': ''}}), {})
        self.assertTrue(build_site.reviewed_case({'id': 'NFL-1', 'sourceReview': {'why': 'He saw eight targets.'}})['reviewed'])

    def test_not_being_hurt_is_never_the_reason(self):
        for text in ('Kelce is not on the Chiefs injury list.', "He isn't on the injury report."):
            self.assertTrue(x_post.obvious_reason(text), text)
        for text in ('Harden is on the injury report as questionable.', 'Kelce has led the team in targets three weeks running.'):
            self.assertFalse(x_post.obvious_reason(text), text)


if __name__ == '__main__':
    unittest.main()
