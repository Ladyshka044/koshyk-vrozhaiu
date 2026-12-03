"""
Прототип 2. Крива складності.

Гіпотеза: грати найцікавіше, коли швидкість зростає так, що перша
помилка трапляється приблизно на 10–15 секунді раунду, а не на старті
і не в самому кінці.

Перед раундом обери темп: 1 — повільний, 2 — середній, 3 — швидкий.
Після кожного раунду результат дописується в файл playtest_log.csv,
щоб потім порівняти темпи на цифрах.

Керування: ←/→ або A/D, 1/2/3 — вибір темпу й старт, R — у меню вибору,
Esc — вихід.
Запуск:   pip install pygame   потім   python p2_difficulty.py
"""
import csv
import os
import random
from datetime import datetime

WIDTH, HEIGHT = 800, 600
ROUND_TIME = 30.0
START_LIVES = 3
BASKET_W, BASKET_H = 120, 20
BASKET_SPEED = 450
ITEM_SIZE = 28
BAD_CHANCE = 0.3
LOG_FILE = "playtest_log.csv"

# Три варіанти кривої складності. Ці числа і є тим, що ми перевіряємо.
PRESETS = {
    "повільний": {"start_speed": 180, "speed_growth": 4,  "start_spawn": 1.0, "min_spawn": 0.6},
    "середній":  {"start_speed": 200, "speed_growth": 8,  "start_spawn": 0.9, "min_spawn": 0.45},
    "швидкий":   {"start_speed": 240, "speed_growth": 14, "start_spawn": 0.8, "min_spawn": 0.3},
}


class Item:
    def __init__(self, x, kind):
        self.x = x
        self.y = -ITEM_SIZE
        self.kind = kind


class Game:
    def __init__(self, preset_name="середній", seed=None):
        self.rng = random.Random(seed)
        self.preset_name = preset_name
        self.p = PRESETS[preset_name]
        self.reset()

    def reset(self):
        self.basket_x = (WIDTH - BASKET_W) / 2
        self.items = []
        self.score = 0
        self.lives = START_LIVES
        self.elapsed = 0.0
        self.spawn_timer = 0.0
        self.over = False
        self.events = []
        # статистика для логу
        self.caught = 0
        self.missed_good = 0
        self.hits_bad = 0
        self.first_mistake_at = None

    # Складність як функція часу — головне, що налаштовуємо
    def fall_speed(self):
        return self.p["start_speed"] + self.p["speed_growth"] * self.elapsed

    def spawn_interval(self):
        t = min(1.0, self.elapsed / ROUND_TIME)
        return self.p["start_spawn"] - (self.p["start_spawn"] - self.p["min_spawn"]) * t

    def mistake(self):
        if self.first_mistake_at is None:
            self.first_mistake_at = round(self.elapsed, 1)

    def update(self, dt, move):
        self.events = []
        if self.over:
            return
        self.elapsed += dt

        self.basket_x += move * BASKET_SPEED * dt
        self.basket_x = max(0, min(WIDTH - BASKET_W, self.basket_x))

        self.spawn_timer += dt
        if self.spawn_timer >= self.spawn_interval():
            self.spawn_timer = 0.0
            kind = "bad" if self.rng.random() < BAD_CHANCE else "good"
            self.items.append(Item(self.rng.uniform(0, WIDTH - ITEM_SIZE), kind))

        basket_top = HEIGHT - 40
        speed = self.fall_speed()
        for item in self.items[:]:
            item.y += speed * dt
            caught = (item.y + ITEM_SIZE >= basket_top and item.y <= basket_top + BASKET_H
                      and item.x + ITEM_SIZE >= self.basket_x
                      and item.x <= self.basket_x + BASKET_W)
            if caught:
                self.items.remove(item)
                if item.kind == "good":
                    self.score += 1
                    self.caught += 1
                    self.events.append("catch")
                else:
                    self.lives -= 1
                    self.hits_bad += 1
                    self.mistake()
                    self.events.append("hit")
            elif item.y > HEIGHT:
                self.items.remove(item)
                if item.kind == "good":
                    self.missed_good += 1
                    self.mistake()
                    self.events.append("miss")

        if self.elapsed >= ROUND_TIME or self.lives <= 0:
            self.over = True

    def log_row(self):
        return {
            "час": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "темп": self.preset_name,
            "очки": self.score,
            "спіймано": self.caught,
            "пропущено_хороших": self.missed_good,
            "влучань_поганих": self.hits_bad,
            "протримався_сек": round(min(self.elapsed, ROUND_TIME), 1),
            "перша_помилка_сек": self.first_mistake_at if self.first_mistake_at is not None else "",
        }


def save_log(row, path=LOG_FILE):
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def main():
    import pygame

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Кошик врожаю — прототип 2")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial,segoeui,dejavusans", 28)
    big = pygame.font.SysFont("arial,segoeui,dejavusans", 44, bold=True)
    names = list(PRESETS.keys())

    game = None
    logged = False
    running = True
    while running:
        dt = clock.tick(60) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3) and (game is None or game.over):
                    game = Game(names[event.key - pygame.K_1])
                    logged = False
                elif event.key == pygame.K_r:
                    game = None

        screen.fill((252, 239, 214))
        if game is None:
            title = big.render("Обери темп", True, (59, 42, 30))
            screen.blit(title, title.get_rect(center=(WIDTH / 2, 200)))
            for i, name in enumerate(names):
                line = font.render(f"{i + 1} — {name}", True, (59, 42, 30))
                screen.blit(line, line.get_rect(center=(WIDTH / 2, 280 + i * 44)))
        else:
            keys = pygame.key.get_pressed()
            move = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
            game.update(dt, move)
            if game.over and not logged:
                save_log(game.log_row())
                logged = True

            for item in game.items:
                color = (217, 69, 43) if item.kind == "good" else (140, 131, 120)
                pygame.draw.rect(screen, color, (item.x, item.y, ITEM_SIZE, ITEM_SIZE))
            pygame.draw.rect(screen, (183, 121, 63), (game.basket_x, HEIGHT - 40, BASKET_W, BASKET_H))
            hud1 = f"Очки: {game.score}   Життя: {game.lives}   Час: {max(0, ROUND_TIME - game.elapsed):4.1f}"
            hud2 = f"Темп: {game.preset_name}   Швидкість падіння: {game.fall_speed():.0f}"
            screen.blit(font.render(hud1, True, (59, 42, 30)), (16, 10))
            screen.blit(font.render(hud2, True, (107, 85, 70)), (16, 44))
            if game.over:
                text = big.render(f"Кінець! Очки: {game.score}", True, (59, 42, 30))
                screen.blit(text, text.get_rect(center=(WIDTH / 2, HEIGHT / 2)))
                hint = font.render("Результат записано. 1/2/3 — ще раунд, R — меню", True, (59, 42, 30))
                screen.blit(hint, hint.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 50)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
