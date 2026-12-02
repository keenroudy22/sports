import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import every_game as e
import receipts
from x_post import LIMIT, tweet_length

NOW = datetime(2026, 12, 2, 16, 45, tzinfo=timezone.utc)      # 11:45 AM Eastern


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def row(event, name, stat='reb', line=5.5, last10=(3, 4, 5, 4, 3, 6, 4, 5, 3, 4), season=None, under=-150,
        over=120, minutes=32, hold=None, book='DraftKings'):
    return {'eventId': event, 'athleteId': name.replace(' ', ''), 'name': name, 'stat': stat, 'line': line,
            'book': book, 'over': over, 'under': under, 'hold': hold, 'kickoff': stamp(NOW + timedelta(hours=8)),
            'sourceAt': stamp(NOW - timedelta(minutes=30)),
            'currentRole': {'games': 3, 'medianMinutes': minutes},
            'last10': {'values': list(last10)}, 'seasonHistory': {'values': list(season or last10 * 2)}}


def games(count):
    return {f'NBA-{i}': {'id': f'NBA-{i}', 'league': 'NBA', 'kickoff': stamp(NOW + timedelta(hours=8))}
            for i in range(1, count + 1)}


class EveryGame(unittest.TestCase):
    def test_one_side_per_game_from_the_last_ten(self):
        rows = [row('1', 'Ann Able'), row('2', 'Ben Bell', stat='ast', line=2.5, last10=(3, 4, 3, 3, 5, 4, 3, 2, 4, 3),
                                           over=-160, under=130),
                row('3', 'Cal Cole', stat='pts', line=20.5, last10=(25, 22, 30, 24, 18, 26, 21, 23, 28, 19),
                    over=-120, under=-105)]
        post = e.post({'posts': []}, NOW, rows=rows, games=games(3))
        self.assertIn('🍳 One prop for every NBA game tonight', post['text'])
        self.assertIn('Ann Able u5.5 reb · 9/10', post['text'])
        self.assertIn('Ben Bell o2.5 ast · 9/10', post['text'])
        self.assertIn('Cal Cole o20.5 pts · 8/10', post['text'])
        self.assertIn('21+ only', post['text'])
        self.assertEqual((post['kind'], post['key'], post['card']), ('list', 'list:NBA:2026-12-02', None))
        self.assertEqual(receipts.guard(post), [])
        self.assertLessEqual(tweet_length(post['text']), LIMIT)

    def test_weak_rows_are_left_out_and_a_short_list_says_so(self):
        rows = [row('1', 'Ann Able'), row('2', 'Ben Bell'), row('3', 'Cal Cole'),
                row('4', 'Dee Dunn', last10=(5, 6, 5, 6, 5, 6, 5, 6, 5, 6)),                # 5/10 either way
                row('5', 'Eve Egan', minutes=18),                                       # bench role
                row('6', 'Flo Fox', hold='Availability: Questionable'),
                row('7', 'Gus Gray', under=-300)]                                       # outside the price band
        post = e.post({'posts': []}, NOW, rows=rows, games=games(7))
        self.assertIn("Tonight's best NBA hit rates", post['text'])
        for name in ('Dee Dunn', 'Eve Egan', 'Flo Fox', 'Gus Gray'):
            self.assertNotIn(name, post['text'])

    def test_needs_three_games_and_an_open_window(self):
        rows = [row('1', 'Ann Able'), row('2', 'Ben Bell')]
        self.assertIsNone(e.post({'posts': []}, NOW, rows=rows, games=games(2)))
        rows.append(row('3', 'Cal Cole'))
        self.assertIsNone(e.post({'posts': []}, NOW.replace(hour=13), rows=rows, games=games(3)))   # 8 AM Eastern
        posted = {'posts': [{'id': 'list:NBA:2026-12-02', 'sentAt': stamp(NOW)}]}
        self.assertIsNone(e.post(posted, NOW, rows=rows, games=games(3)))

    def test_a_long_slate_trims_to_fit(self):
        rows = [row(str(i), f'Player Number{i} Longname') for i in range(1, 15)]
        post = e.post({'posts': []}, NOW, rows=rows, games=games(14))
        self.assertLessEqual(tweet_length(post['text']), LIMIT)
        self.assertIn("Tonight's best NBA hit rates", post['text'])
        self.assertGreaterEqual(len(post['entries']), 3)


if __name__ == '__main__':
    unittest.main()


class ResearchRetired(unittest.TestCase):
    def test_generic_research_is_retired_and_the_growth_posts_remain(self):
        from unittest import mock
        import daily_straight_card
        import nba_editorial
        import research_posts
        import sheet
        import todays_menu
        import tonights_card
        import x_story
        item = lambda key: {'key': key, 'kind': 'research', 'stale': NOW + timedelta(hours=5)}
        with mock.patch.object(receipts, 'ready', return_value=[]), \
                mock.patch.object(receipts, 'released_first', return_value={}), \
                mock.patch.object(daily_straight_card, 'proposal', return_value=None), \
                mock.patch.object(receipts, 'book', return_value=None), \
                mock.patch.object(receipts, 'cashed', return_value=[]), \
                mock.patch.object(sheet, 'post', return_value=item('sheet:x')) as sheet_post, \
                mock.patch.object(research_posts, 'post', return_value=item('research:x')) as research_post, \
                mock.patch.object(nba_editorial, 'posts', return_value=[item('nba-trends-x')]) as editorial, \
                mock.patch.object(todays_menu, 'post', return_value=item('menu:x')), \
                mock.patch.object(e, 'post', return_value=item('list:NBA:x')), \
                mock.patch.object(x_story, 'posts', return_value=[]), \
                mock.patch.object(tonights_card, 'post', return_value=None), \
                mock.patch('prep_list.post', return_value=item('prep:NBA:x')):
            keys = [p['key'] for p in receipts.house_posts({}, {}, {}, {'posts': []}, NOW)]
        # From Dec 2 the Prep List (role changes) takes the hit-rate list's place (owner, Dec 1).
        import prep_list
        expected = 'prep:NBA:x' if receipts.eastern_date(NOW) >= prep_list.FROM else 'list:NBA:x'
        self.assertEqual(keys, ['menu:x', expected])
        for retired in (sheet_post, research_post, editorial):
            retired.assert_not_called()
