"""
Прототип 3. Стани гри та золоте яблуко.

Гіпотези:
  1) Скінченний автомат станів (меню → гра ⇄ пауза → кінець раунду)
     робить переходи передбачуваними й без багів.
  2) Рідкісне золоте яблуко, яке на 3 секунди сповільнює падіння,
     дає гравцю відчуття «перепочинку» і бажання його зловити.

Керування: Пробіл — старт / ще раз, ←/→ або A/D — рух, P — пауза,
Esc — у меню (з меню — вихід).
Запуск:   pip install pygame   потім   python p3_states.py
"""
import random

WIDTH, HEIGHT = 800, 600
ROUND_TIME = 30.0
START_LIVES = 3
BASKET_W, BASKET_H = 120, 20
BASKET_SPEED = 450
ITEM_SIZE = 28
START_SPEED, SPEED_GROWTH = 200, 8
SPAWN_EVERY = 0.7
BAD_CHANCE = 0.28
GOLD_CHANCE = 0.05         # 5% предметів — золоті
SLOW_TIME = 3.0            # скільки триває сповільнення
SLOW_FACTOR = 0.5          # у скільки разів повільніше

# Стани гри
MENU, PLAY, SLOW, PAUSE, GAME_OVER = "MENU", "PLAY", "SLOW", "PAUSE", "GAME_OVER"

# Дозволені переходи: (стан, подія) -> новий стан
TRANSITIONS = {
    (MENU, "start"): PLAY,
    (PLAY, "pause"): PAUSE,
    (SLOW, "pause"): PAUSE,
    (PAUSE, "pause"): "RESUME",      # повертаємось у той стан, з якого прийшли
    (PLAY, "gold"): SLOW,
    (SLOW, "gold"): SLOW,            # ще одне золоте яблуко подовжує ефект
    (SLOW, "slow_end"): PLAY,
    (PLAY, "end"): GAME_OVER,
    (SLOW, "end"): GAME_OVER,
    (GAME_OVER, "start"): PLAY,
    (PLAY, "menu"): MENU,
    (SLOW, "menu"): MENU,
    (PAUSE, "menu"): MENU,
    (GAME_OVER, "menu"): MENU,
}


class Item:
    def __init__(self, x, kind):
        self.x = x
        self.y = -ITEM_SIZE
        self.kind = kind   # "good", "bad" або "gold"


class Game:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.state = MENU
        self.prev_state = None
        self.best = 0
        self.new_round()

    def new_round(self):
        self.basket_x = (WIDTH - BASKET_W) / 2
        self.items = []
        self.score = 0
        self.lives = START_LIVES
        self.elapsed = 0.0
        self.spawn_timer = 0.0
        self.slow_left = 0.0
        self.events = []

    def fire(self, event):
        """Переводить гру в новий стан, якщо такий перехід дозволено."""
        target = TRANSITIONS.get((self.state, event))
        if target is None:
            return False                       # недозволена подія просто ігнорується
        if target == "RESUME":
            target = self.prev_state
        if target == PAUSE:
            self.prev_state = self.state
        if event == "start":
            self.new_round()
        if event == "gold":
            self.slow_left = SLOW_TIME         # кожне золоте яблуко перезапускає таймер
        if target == GAME_OVER:
            self.best = max(self.best, self.score)
        self.state = target
        return True

    def fall_speed(self):
        speed = START_SPEED + SPEED_GROWTH * self.elapsed
        return speed * SLOW_FACTOR if self.state == SLOW else speed

    def spawn(self):
        r = self.rng.random()
        kind = "gold" if r < GOLD_CHANCE else "bad" if r < GOLD_CHANCE + BAD_CHANCE else "good"
        self.items.append(Item(self.rng.uniform(0, WIDTH - ITEM_SIZE), kind))

    def update(self, dt, move):
        self.events = []
        if self.state not in (PLAY, SLOW):
            return                             # у меню, паузі й кінці раунду час стоїть
        self.elapsed += dt

        self.basket_x += move * BASKET_SPEED * dt
        self.basket_x = max(0, min(WIDTH - BASKET_W, self.basket_x))

        self.spawn_timer += dt
        while self.spawn_timer >= SPAWN_EVERY:
            self.spawn_timer -= SPAWN_EVERY
            self.spawn()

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
                    self.events.append("catch")
                elif item.kind == "gold":
                    self.score += 1
                    self.events.append("gold")
                    self.fire("gold")
                else:
                    self.lives -= 1
                    self.events.append("hit")
            elif item.y > HEIGHT:
                self.items.remove(item)

        if self.state == SLOW:
            self.slow_left -= dt
            if self.slow_left <= 0:
                self.fire("slow_end")

        if self.elapsed >= ROUND_TIME or self.lives <= 0:
            self.fire("end")


def main():
    import pygame

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Кошик врожаю — прототип 3")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial,segoeui,dejavusans", 28)
    big = pygame.font.SysFont("arial,segoeui,dejavusans", 48, bold=True)
    dark = (59, 42, 30)

    def center(text, y, f=font):
        surf = f.render(text, True, dark)
        screen.blit(surf, surf.get_rect(center=(WIDTH / 2, y)))

    game = Game()
    running = True
    while running:
        dt = clock.tick(60) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    game.fire("start")
                elif event.key == pygame.K_p:
                    game.fire("pause")
                elif event.key == pygame.K_ESCAPE:
                    if game.state == MENU:
                        running = False
                    else:
                        game.fire("menu")

        keys = pygame.key.get_pressed()
        move = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        game.update(dt, move)

        bg = (250, 228, 170) if game.state == SLOW else (252, 239, 214)
        screen.fill(bg)

        if game.state == MENU:
            center("Кошик врожаю", 220, big)
            center("Пробіл — почати, Esc — вихід", 300)
            if game.best:
                center(f"Рекорд: {game.best}", 350)
        else:
            colors = {"good": (217, 69, 43), "bad": (140, 131, 120), "gold": (242, 179, 61)}
            for item in game.items:
                pygame.draw.rect(screen, colors[item.kind], (item.x, item.y, ITEM_SIZE, ITEM_SIZE))
            pygame.draw.rect(screen, (183, 121, 63), (game.basket_x, HEIGHT - 40, BASKET_W, BASKET_H))
            hud = f"Очки: {game.score}   Життя: {game.lives}   Час: {max(0, ROUND_TIME - game.elapsed):4.1f}"
            screen.blit(font.render(hud, True, dark), (16, 10))
            screen.blit(font.render(f"Стан: {game.state}", True, (107, 85, 70)), (16, 44))
            if game.state == SLOW:
                center(f"×0,5  ще {game.slow_left:.1f} с", 100)
            if game.state == PAUSE:
                center("Пауза. P — продовжити, Esc — меню", HEIGHT / 2)
            if game.state == GAME_OVER:
                center(f"Кінець раунду! Очки: {game.score}", HEIGHT / 2 - 20, big)
                center(f"Рекорд: {game.best}.  Пробіл — ще раз, Esc — меню", HEIGHT / 2 + 40)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
