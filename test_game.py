"""
Автотести логіки повної версії гри (game.py). Вікно pygame не потрібне.
Запуск:   py -m unittest test_game.py
"""
import os
import tempfile
import unittest

import game as g

DT = 1 / 60


def bot_move(game):
    """Простий «гравець»: їде під найнижчий хороший предмет."""
    targets = [i for i in game.items if i.good and i.y + g.ITEM_R <= g.RIM_Y]
    if not targets:
        return 0
    t = max(targets, key=lambda i: i.y)
    if abs(t.x - game.basket_x) < 12:
        return 0
    return 1 if t.x > game.basket_x else -1


def started(seed=1):
    game = g.Game(seed=seed)
    game.fire("start")
    return game


def drop(game, x, kind, y=None):
    item = g.Item(x, kind, game.rng)
    item.age = g.HANG_TIME
    item.y = (g.RIM_Y - g.ITEM_R - 2) if y is None else y
    game.items = [item]
    return item


class TestCatching(unittest.TestCase):
    def test_fruit_into_basket_gives_point(self):
        game = started()
        game.elapsed = 1.0
        drop(game, game.basket_x, "apple")
        for _ in range(5):
            game.update(DT, 0)
        self.assertEqual(game.score, 1)

    def test_stone_takes_life_and_resets_combo(self):
        game = started()
        game.combo = 7
        drop(game, game.basket_x, "stone")
        for _ in range(5):
            game.update(DT, 0)
        self.assertEqual(game.lives, g.START_LIVES - 1)
        self.assertEqual(game.combo, 0)

    def test_cannot_catch_from_the_side(self):
        """Предмет, що вже пролетів обідок збоку, не ловиться, навіть якщо підвезти кошик."""
        game = started()
        item = drop(game, game.basket_x + 400, "apple", y=g.RIM_Y + 5)
        game.basket_x = item.x
        for _ in range(30):
            game.update(DT, 0)
        self.assertEqual(game.score, 0)

    def test_combo_multiplier_grows(self):
        game = started()
        game.combo = g.COMBO_STEP * 2
        self.assertEqual(game.multiplier(), 3)
        game.combo = 100
        self.assertEqual(game.multiplier(), 3)        # не більше ×3

    def test_missed_fruit_counts(self):
        game = started()
        drop(game, 60, "apple", y=g.GROUND_Y)
        game.basket_x = g.WIDTH - g.BASKET_W
        for _ in range(30):
            game.update(DT, 0)
        self.assertEqual(game.missed_good, 1)


class TestFairness(unittest.TestCase):
    def test_good_items_are_within_reach(self):
        game = started(seed=7)
        game.lives = 999
        last = None
        for _ in range(int(g.ROUND_TIME / DT)):
            before = len(game.items)
            game.update(DT, 0)
            new = game.items[before:] if len(game.items) > before else []
            for it in new:
                if it.kind not in g.BAD:
                    if last is not None:
                        self.assertLessEqual(abs(it.x - last), g.MAX_JUMP + 1)
                    last = it.x

    def test_bad_item_never_lands_on_top_of_good(self):
        for seed in range(20):
            game = started(seed=seed)
            game.lives = 999
            for _ in range(int(g.ROUND_TIME / DT)):
                before = list(game.items)
                game.update(DT, 0)
                for it in game.items:
                    if it not in before and it.kind in g.BAD:
                        for other in before:
                            if other.good and abs(other.y - g.SPAWN_Y) < 170:
                                self.assertGreaterEqual(abs(other.x - it.x), g.BASKET_W / 2 + g.ITEM_R)

    def test_items_stay_on_screen(self):
        game = started(seed=3)
        game.lives = 999
        for _ in range(int(g.ROUND_TIME / DT)):
            game.update(DT, 0)
            for it in game.items:
                self.assertTrue(g.ITEM_R <= it.x <= g.WIDTH - g.ITEM_R)

    def test_bot_can_score_well(self):
        game = started(seed=11)
        while game.state != g.GAME_OVER:
            game.update(DT, bot_move(game))
        self.assertGreater(game.score, 20)


class TestStates(unittest.TestCase):
    def test_full_cycle(self):
        game = g.Game()
        self.assertFalse(game.fire("pause"))
        game.fire("start")
        game.fire("pause")
        self.assertEqual(game.state, g.PAUSE)
        game.fire("pause")
        self.assertEqual(game.state, g.PLAY)
        game.fire("end")
        self.assertEqual(game.state, g.GAME_OVER)
        game.fire("menu")
        self.assertEqual(game.state, g.MENU)

    def test_gold_slows_and_wears_off(self):
        game = started()
        normal = game.fall_speed()
        game.fire("gold")
        self.assertLess(game.fall_speed(), normal)
        game.lives = 999
        for _ in range(int(g.SLOW_TIME / DT) + 5):
            game.update(DT, 0)
        self.assertEqual(game.state, g.PLAY)

    def test_round_lasts_30_seconds(self):
        game = started()
        game.lives = 999
        steps = 0
        while game.state != g.GAME_OVER:
            game.update(DT, 0)
            steps += 1
        self.assertAlmostEqual(steps * DT, g.ROUND_TIME, delta=0.05)

    def test_record_is_kept(self):
        game = started(seed=5)
        while game.state != g.GAME_OVER:
            game.update(DT, bot_move(game))
        self.assertTrue(game.new_record)
        self.assertEqual(game.best, game.score)


class TestFiles(unittest.TestCase):
    def test_best_and_log(self):
        with tempfile.TemporaryDirectory() as d:
            best = os.path.join(d, "best.txt")
            self.assertEqual(g.load_best(best), 0)
            g.save_best(42, best)
            self.assertEqual(g.load_best(best), 42)
            log = os.path.join(d, "log.csv")
            game = started()
            g.save_log(game.log_row(), log)
            g.save_log(game.log_row(), log)
            with open(log, encoding="utf-8-sig") as f:
                self.assertEqual(len(f.read().strip().splitlines()), 3)


if __name__ == "__main__":
    unittest.main()
