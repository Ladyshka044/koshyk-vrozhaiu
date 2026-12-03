"""
Автотести логіки прототипів (без вікна pygame).
Запуск:   python -m unittest test_logic.py
"""
import os
import tempfile
import unittest

import p1_core
import p2_difficulty
import p3_states

DT = 1 / 60


def simple_bot(game, width, basket_w):
    """Простий «гравець»: їде до найнижчого хорошого предмета."""
    targets = [i for i in game.items if i.kind in ("good", "gold")]
    if not targets:
        return 0
    target = max(targets, key=lambda i: i.y)
    center = game.basket_x + basket_w / 2
    goal = target.x + 14
    if abs(goal - center) < 8:
        return 0
    return 1 if goal > center else -1


class TestCore(unittest.TestCase):
    def test_round_ends_after_30_seconds_without_mistakes(self):
        game = p1_core.Game(seed=1)
        game.lives = 999                      # щоб раунд закінчився саме за часом
        steps = 0
        while not game.over:
            game.update(DT, 0)
            steps += 1
        self.assertAlmostEqual(steps * DT, p1_core.ROUND_TIME, delta=0.05)

    def test_catching_good_item_adds_point(self):
        game = p1_core.Game(seed=1)
        game.items = [p1_core.Item(game.basket_x + 10, "good")]
        game.items[0].y = p1_core.HEIGHT - 40 - p1_core.ITEM_SIZE + 1
        game.update(DT, 0)
        self.assertEqual(game.score, 1)
        self.assertIn("catch", game.events)

    def test_catching_bad_item_takes_life(self):
        game = p1_core.Game(seed=1)
        game.items = [p1_core.Item(game.basket_x + 10, "bad")]
        game.items[0].y = p1_core.HEIGHT - 40 - p1_core.ITEM_SIZE + 1
        game.update(DT, 0)
        self.assertEqual(game.lives, p1_core.START_LIVES - 1)

    def test_basket_stays_on_screen(self):
        game = p1_core.Game(seed=1)
        for _ in range(600):
            game.update(DT, 1)
        self.assertLessEqual(game.basket_x, p1_core.WIDTH - p1_core.BASKET_W)

    def test_bot_scores_points(self):
        game = p1_core.Game(seed=3)
        while not game.over:
            game.update(DT, simple_bot(game, p1_core.WIDTH, p1_core.BASKET_W))
        self.assertGreater(game.score, 10)


class TestDifficulty(unittest.TestCase):
    def test_speed_grows_with_time(self):
        game = p2_difficulty.Game("середній", seed=1)
        start = game.fall_speed()
        game.lives = 999
        for _ in range(600):
            game.update(DT, 0)
        self.assertGreater(game.fall_speed(), start)

    def test_presets_are_ordered_by_difficulty(self):
        speeds = []
        for name in p2_difficulty.PRESETS:
            game = p2_difficulty.Game(name)
            game.elapsed = p2_difficulty.ROUND_TIME
            speeds.append(game.fall_speed())
        self.assertEqual(speeds, sorted(speeds))

    def test_log_file_is_written(self):
        game = p2_difficulty.Game("швидкий", seed=2)
        while not game.over:
            game.update(DT, simple_bot(game, p2_difficulty.WIDTH, p2_difficulty.BASKET_W))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.csv")
            p2_difficulty.save_log(game.log_row(), path)
            p2_difficulty.save_log(game.log_row(), path)
            with open(path, encoding="utf-8-sig") as f:
                lines = f.read().strip().splitlines()
        self.assertEqual(len(lines), 3)        # заголовок + 2 раунди


class TestStates(unittest.TestCase):
    def test_full_cycle_of_states(self):
        game = p3_states.Game(seed=1)
        self.assertEqual(game.state, p3_states.MENU)
        game.fire("start")
        self.assertEqual(game.state, p3_states.PLAY)
        game.fire("pause")
        self.assertEqual(game.state, p3_states.PAUSE)
        game.fire("pause")
        self.assertEqual(game.state, p3_states.PLAY)
        game.fire("end")
        self.assertEqual(game.state, p3_states.GAME_OVER)
        game.fire("menu")
        self.assertEqual(game.state, p3_states.MENU)

    def test_forbidden_transition_is_ignored(self):
        game = p3_states.Game()
        self.assertFalse(game.fire("pause"))   # з меню на паузу не можна
        self.assertEqual(game.state, p3_states.MENU)

    def test_time_stops_on_pause(self):
        game = p3_states.Game(seed=1)
        game.fire("start")
        game.update(DT, 0)
        game.fire("pause")
        before = game.elapsed
        for _ in range(120):
            game.update(DT, 0)
        self.assertEqual(game.elapsed, before)

    def test_gold_slows_down_and_wears_off(self):
        game = p3_states.Game(seed=1)
        game.fire("start")
        normal = game.fall_speed()
        game.fire("gold")
        self.assertEqual(game.state, p3_states.SLOW)
        self.assertLess(game.fall_speed(), normal)
        game.lives = 999
        for _ in range(int(p3_states.SLOW_TIME / DT) + 5):
            game.update(DT, 0)
        self.assertEqual(game.state, p3_states.PLAY)

    def test_pause_during_slow_keeps_slow(self):
        game = p3_states.Game(seed=1)
        game.fire("start")
        game.fire("gold")
        game.fire("pause")
        game.fire("pause")
        self.assertEqual(game.state, p3_states.SLOW)

    def test_best_score_is_kept(self):
        game = p3_states.Game(seed=5)
        game.fire("start")
        while game.state != p3_states.GAME_OVER:
            game.update(DT, simple_bot(game, p3_states.WIDTH, p3_states.BASKET_W))
        first = game.score
        self.assertEqual(game.best, first)
        game.fire("start")
        self.assertEqual(game.score, 0)
        self.assertEqual(game.best, first)


if __name__ == "__main__":
    unittest.main()
