"""
Прототип 1. Ядро механіки: ловити й уникати.

Гіпотеза: ловити «хороші» предмети й уникати «поганих» цікаво
навіть тоді, коли замість фруктів просто кольорові квадрати.

Керування: стрілки ←/→ або A/D, R — новий раунд, Esc — вихід.
Запуск:   pip install pygame   потім   python p1_core.py
"""
import random

WIDTH, HEIGHT = 800, 600
ROUND_TIME = 30.0          # тривалість раунду, секунди
START_LIVES = 3
BASKET_W, BASKET_H = 120, 20
BASKET_SPEED = 450         # пікселів за секунду
ITEM_SIZE = 28
FALL_SPEED = 220           # пікселів за секунду (у прототипі 1 стала)
SPAWN_EVERY = 0.8          # секунд між появою предметів
BAD_CHANCE = 0.3           # частка «поганих» предметів


class Item:
    def __init__(self, x, kind):
        self.x = x
        self.y = -ITEM_SIZE
        self.kind = kind   # "good" або "bad"


class Game:
    """Уся логіка гри без pygame, щоб її можна було перевірити окремо."""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.basket_x = (WIDTH - BASKET_W) / 2
        self.items = []
        self.score = 0
        self.lives = START_LIVES
        self.time_left = ROUND_TIME
        self.spawn_timer = 0.0
        self.over = False
        self.events = []   # що сталося за кадр: "catch", "hit", "miss"

    def spawn(self):
        kind = "bad" if self.rng.random() < BAD_CHANCE else "good"
        x = self.rng.uniform(0, WIDTH - ITEM_SIZE)
        self.items.append(Item(x, kind))

    def update(self, dt, move):
        """dt — час кадру в секундах, move — -1 (вліво), 0 або 1 (вправо)."""
        self.events = []
        if self.over:
            return

        # 1. Рух кошика
        self.basket_x += move * BASKET_SPEED * dt
        self.basket_x = max(0, min(WIDTH - BASKET_W, self.basket_x))

        # 2. Поява нових предметів
        self.spawn_timer += dt
        while self.spawn_timer >= SPAWN_EVERY:
            self.spawn_timer -= SPAWN_EVERY
            self.spawn()

        # 3. Падіння та зіткнення
        basket_top = HEIGHT - 40
        for item in self.items[:]:
            item.y += FALL_SPEED * dt
            caught = (item.y + ITEM_SIZE >= basket_top and item.y <= basket_top + BASKET_H
                      and item.x + ITEM_SIZE >= self.basket_x
                      and item.x <= self.basket_x + BASKET_W)
            if caught:
                self.items.remove(item)
                if item.kind == "good":
                    self.score += 1
                    self.events.append("catch")
                else:
                    self.lives -= 1
                    self.events.append("hit")
            elif item.y > HEIGHT:
                self.items.remove(item)
                if item.kind == "good":
                    self.events.append("miss")

        # 4. Таймер і кінець раунду
        self.time_left -= dt
        if self.time_left <= 0 or self.lives <= 0:
            self.time_left = max(0.0, self.time_left)
            self.over = True


def main():
    import pygame

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Кошик врожаю — прототип 1")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial,segoeui,dejavusans", 28)
    big = pygame.font.SysFont("arial,segoeui,dejavusans", 48, bold=True)

    game = Game()
    flash = 0.0   # короткий спалах після події

    running = True
    while running:
        dt = clock.tick(60) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    game.reset()

        keys = pygame.key.get_pressed()
        move = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        game.update(dt, move)

        if "hit" in game.events:
            flash = 0.15
        flash = max(0.0, flash - dt)

        # Малювання
        screen.fill((120, 40, 40) if flash > 0 else (252, 239, 214))
        for item in game.items:
            color = (217, 69, 43) if item.kind == "good" else (140, 131, 120)
            pygame.draw.rect(screen, color, (item.x, item.y, ITEM_SIZE, ITEM_SIZE))
        pygame.draw.rect(screen, (183, 121, 63), (game.basket_x, HEIGHT - 40, BASKET_W, BASKET_H))

        hud = f"Очки: {game.score}    Життя: {game.lives}    Час: {game.time_left:4.1f}"
        screen.blit(font.render(hud, True, (59, 42, 30)), (16, 12))
        if game.over:
            text = big.render(f"Кінець раунду! Очки: {game.score}", True, (59, 42, 30))
            screen.blit(text, text.get_rect(center=(WIDTH / 2, HEIGHT / 2)))
            hint = font.render("R — ще раз, Esc — вихід", True, (59, 42, 30))
            screen.blit(hint, hint.get_rect(center=(WIDTH / 2, HEIGHT / 2 + 50)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
