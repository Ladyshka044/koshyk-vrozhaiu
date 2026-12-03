"""
Кошик врожаю — повна версія 1.0

Казуальна 2D-аркада: лови фрукти кошиком, оминай гнилі фрукти й каміння,
лови золоте яблуко, щоб на 3 секунди сповільнити час.

Керування:
  ← → або A D   — рух кошика
  Пробіл        — старт / ще раз
  P             — пауза
  Esc           — у меню (з меню — вихід)

Запуск:  py -m pip install pygame-ce   потім   py game.py
"""
import array
import csv
import math
import os
import random
from datetime import datetime

# ─────────────────────────── Налаштування ───────────────────────────
WIDTH, HEIGHT = 1280, 720
FPS = 60

GROUND_Y = 640                 # де починається трава
BASKET_W = 170                 # ширина кошика
RIM_Y = GROUND_Y - 58          # лінія обідка: предмет ловиться, коли перетинає її згори
BASKET_MAX_SPEED = 760
BASKET_ACCEL = 5200            # плавний розгін і гальмування кошика

ROUND_TIME = 30.0
START_LIVES = 3
ITEM_R = 22                    # радіус предмета
SPAWN_Y = 150                  # предмети з'являються в кронах дерев
HANG_TIME = 0.35               # скільки предмет «висить» перед падінням (підказка гравцю)

START_SPEED, SPEED_GROWTH = 170, 8        # пікселів/с і приріст за секунду
SPAWN_START, SPAWN_END = 0.95, 0.5        # пауза між предметами на початку і в кінці раунду
BAD_START, BAD_END = 0.14, 0.30           # частка поганих предметів на початку і в кінці
GOLD_CHANCE = 0.04
MAX_JUMP = 320                 # наступний хороший предмет не далі за цю відстань від попереднього

SLOW_TIME, SLOW_FACTOR = 3.0, 0.5
COMBO_STEP = 5                 # кожні 5 уловів поспіль множник +1 (максимум ×3)

GOOD = ("apple", "pear", "plum")
BAD = ("rotten", "stone")
BEST_FILE = "best_score.txt"
LOG_FILE = "game_log.csv"

# Палітра з мудборду
C = {
    "sky_top": (252, 226, 178), "sky_bottom": (253, 244, 224),
    "sun": (246, 196, 82), "hill_far": (178, 205, 120), "hill_near": (150, 188, 92),
    "grass": (124, 170, 70), "grass_dark": (96, 140, 52), "crown": (92, 140, 56),
    "crown_light": (120, 166, 72), "crown_dark": (70, 112, 44), "trunk": (110, 72, 40),
    "apple": (214, 64, 44), "apple_hi": (240, 110, 80), "pear": (190, 200, 70),
    "pear_hi": (222, 228, 120), "plum": (110, 62, 128), "plum_hi": (150, 100, 168),
    "rotten": (128, 98, 58), "rotten_spot": (82, 60, 34), "stone": (138, 132, 124),
    "stone_hi": (172, 166, 158), "stone_dark": (100, 95, 88), "gold": (246, 186, 50),
    "gold_hi": (255, 226, 130), "stem": (90, 58, 30), "leaf": (88, 150, 60),
    "basket": (186, 124, 62), "basket_dark": (140, 88, 40), "basket_light": (214, 160, 98),
    "ink": (59, 42, 30), "cream": (251, 245, 233), "panel": (59, 42, 30),
    "red": (214, 64, 44), "green": (88, 150, 60),
}

# ─────────────────────────── Стани гри ───────────────────────────
MENU, PLAY, SLOW, PAUSE, GAME_OVER = "MENU", "PLAY", "SLOW", "PAUSE", "GAME_OVER"
TRANSITIONS = {
    (MENU, "start"): PLAY, (GAME_OVER, "start"): PLAY,
    (PLAY, "pause"): PAUSE, (SLOW, "pause"): PAUSE, (PAUSE, "pause"): "RESUME",
    (PLAY, "gold"): SLOW, (SLOW, "gold"): SLOW, (SLOW, "slow_end"): PLAY,
    (PLAY, "end"): GAME_OVER, (SLOW, "end"): GAME_OVER,
    (PLAY, "menu"): MENU, (SLOW, "menu"): MENU, (PAUSE, "menu"): MENU, (GAME_OVER, "menu"): MENU,
}


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Item:
    def __init__(self, x, kind, rng):
        self.x = x
        self.y = SPAWN_Y
        self.kind = kind
        self.age = 0.0
        self.angle = rng.uniform(-20, 20)
        self.spin = rng.uniform(-60, 60)

    @property
    def good(self):
        return self.kind in GOOD or self.kind == "gold"


# ─────────────────────────── Логіка гри (без pygame) ───────────────────────────
class Game:
    def __init__(self, seed=None, best=0):
        self.rng = random.Random(seed)
        self.state = MENU
        self.prev_state = None
        self.best = best
        self.new_round()

    def new_round(self):
        self.basket_x = WIDTH / 2
        self.basket_v = 0.0
        self.items = []
        self.score = 0
        self.lives = START_LIVES
        self.elapsed = 0.0
        self.spawn_timer = 0.0
        self.slow_left = 0.0
        self.last_good_x = WIDTH / 2
        self.combo = 0
        self.best_combo = 0
        self.caught = 0
        self.missed_good = 0
        self.hits_bad = 0
        self.first_mistake_at = None
        self.new_record = False
        self.events = []

    # ----- переходи між станами -----
    def fire(self, event):
        target = TRANSITIONS.get((self.state, event))
        if target is None:
            return False
        if target == "RESUME":
            target = self.prev_state
        if target == PAUSE:
            self.prev_state = self.state
        if event == "start":
            self.new_round()
        if event == "gold":
            self.slow_left = SLOW_TIME
        if target == GAME_OVER:
            self.new_record = self.score > self.best
            self.best = max(self.best, self.score)
        self.state = target
        return True

    # ----- складність -----
    @property
    def progress(self):
        return clamp(self.elapsed / ROUND_TIME, 0.0, 1.0)

    def fall_speed(self):
        speed = START_SPEED + SPEED_GROWTH * self.elapsed
        return speed * SLOW_FACTOR if self.state == SLOW else speed

    def spawn_interval(self):
        return lerp(SPAWN_START, SPAWN_END, self.progress)

    def multiplier(self):
        return 1 + min(self.combo // COMBO_STEP, 2)

    # ----- поява предметів: чесно, щоб кожен хороший можна було встигнути зловити -----
    def pick_kind(self):
        r = self.rng.random()
        if r < GOLD_CHANCE:
            return "gold"
        if r < GOLD_CHANCE + lerp(BAD_START, BAD_END, self.progress):
            return self.rng.choice(BAD)
        return self.rng.choice(GOOD)

    def spawn(self):
        kind = self.pick_kind()
        lo, hi = ITEM_R + 40, WIDTH - ITEM_R - 40
        if kind in BAD:
            for _ in range(12):
                x = self.rng.uniform(lo, hi)
                # поганий предмет не падає впритул до хорошого на тій самій висоті
                blocked = any(i.good and abs(i.y - SPAWN_Y) < 170
                              and abs(i.x - x) < BASKET_W / 2 + ITEM_R for i in self.items)
                if not blocked:
                    break
            else:
                kind = self.rng.choice(GOOD)
        if kind not in BAD:
            x = clamp(self.last_good_x + self.rng.uniform(-MAX_JUMP, MAX_JUMP), lo, hi)
            self.last_good_x = x
        self.items.append(Item(x, kind, self.rng))

    def mistake(self):
        self.combo = 0
        if self.first_mistake_at is None:
            self.first_mistake_at = round(self.elapsed, 1)

    # ----- один кадр -----
    def update(self, dt, move):
        self.events = []
        if self.state not in (PLAY, SLOW):
            return
        self.elapsed += dt

        # плавний рух кошика
        target_v = move * BASKET_MAX_SPEED
        dv = clamp(target_v - self.basket_v, -BASKET_ACCEL * dt, BASKET_ACCEL * dt)
        self.basket_v += dv
        self.basket_x += self.basket_v * dt
        half = BASKET_W / 2
        if self.basket_x < half or self.basket_x > WIDTH - half:
            self.basket_x = clamp(self.basket_x, half, WIDTH - half)
            self.basket_v = 0.0

        # поява
        if self.elapsed > 0.6:                       # коротка пауза на «Поїхали!»
            self.spawn_timer += dt
            if self.spawn_timer >= self.spawn_interval():
                self.spawn_timer = 0.0
                self.spawn()

        # падіння й зіткнення
        speed = self.fall_speed()
        opening = BASKET_W / 2 - 8
        for item in self.items[:]:
            item.age += dt
            if item.age < HANG_TIME:
                continue
            item.angle += item.spin * dt * (SLOW_FACTOR if self.state == SLOW else 1)
            prev_bottom = item.y + ITEM_R
            item.y += speed * dt
            bottom = item.y + ITEM_R
            # ловиться лише той предмет, що саме цього кадру перетнув обідок згори
            crossed_rim = prev_bottom <= RIM_Y + 4 and bottom >= RIM_Y
            if crossed_rim and abs(item.x - self.basket_x) <= opening:
                self.items.remove(item)
                self.catch(item)
            elif item.y - ITEM_R > GROUND_Y + 10:
                self.items.remove(item)
                if item.good:
                    self.missed_good += 1
                    self.mistake()
                self.events.append(("land", item.x, GROUND_Y, item.kind))

        if self.state == SLOW:
            self.slow_left -= dt
            if self.slow_left <= 0:
                self.fire("slow_end")

        if self.elapsed >= ROUND_TIME or self.lives <= 0:
            self.fire("end")
            self.events.append(("end", 0, 0, ""))

    def catch(self, item):
        if item.kind in BAD:
            self.lives -= 1
            self.hits_bad += 1
            self.mistake()
            self.events.append(("hit", item.x, RIM_Y, item.kind))
            return
        self.combo += 1
        self.best_combo = max(self.best_combo, self.combo)
        gained = self.multiplier()
        self.score += gained
        self.caught += 1
        self.events.append(("catch", item.x, RIM_Y, item.kind, gained))
        if item.kind == "gold":
            self.fire("gold")
            self.events.append(("gold", item.x, RIM_Y, item.kind))

    def stars(self):
        return 3 if self.score >= 30 else 2 if self.score >= 18 else 1 if self.score >= 8 else 0

    def log_row(self):
        return {
            "час": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "версія": "1.0",
            "очки": self.score,
            "спіймано": self.caught,
            "пропущено_хороших": self.missed_good,
            "влучань_поганих": self.hits_bad,
            "найкраще_комбо": self.best_combo,
            "протримався_сек": round(min(self.elapsed, ROUND_TIME), 1),
            "перша_помилка_сек": self.first_mistake_at if self.first_mistake_at is not None else "",
        }


def load_best(path=BEST_FILE):
    try:
        with open(path, encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def save_best(value, path=BEST_FILE):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(value))
    except OSError:
        pass


def save_log(row, path=LOG_FILE):
    new_file = not os.path.exists(path)
    try:
        with open(path, "a", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(row.keys()))
            if new_file:
                writer.writeheader()
            writer.writerow(row)
    except OSError:
        pass


# ─────────────────────────── Звуки (синтезуються в коді, без файлів) ───────────────────────────
def make_sounds(pygame):
    try:
        pygame.mixer.init(44100, -16, 1, 512)
        freq, size, channels = pygame.mixer.get_init()
    except Exception:
        return {}

    def tone(parts, volume=0.35):
        """parts: список (частота_початок, частота_кінець, тривалість, шум 0..1)."""
        samples = array.array("h")
        rnd = random.Random(1)
        for f0, f1, dur, noise in parts:
            n = int(freq * dur)
            phase = 0.0
            for i in range(n):
                t = i / n
                f = lerp(f0, f1, t)
                phase += 2 * math.pi * f / freq
                env = min(1.0, i / (freq * 0.005)) * (1 - t) ** 2
                v = (1 - noise) * math.sin(phase) + noise * rnd.uniform(-1, 1)
                s = int(clamp(v * env * volume, -1, 1) * 32767)
                for _ in range(channels):
                    samples.append(s)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    try:
        return {
            "catch": tone([(520, 880, 0.09, 0.0)]),
            "combo": tone([(660, 990, 0.07, 0.0), (990, 1320, 0.09, 0.0)], 0.3),
            "hit": tone([(160, 60, 0.22, 0.55)], 0.5),
            "gold": tone([(784, 784, 0.08, 0), (988, 988, 0.08, 0), (1175, 1175, 0.08, 0),
                          (1568, 1568, 0.18, 0)], 0.3),
            "land": tone([(220, 120, 0.06, 0.4)], 0.15),
            "end": tone([(523, 523, 0.12, 0), (392, 392, 0.12, 0), (330, 330, 0.3, 0)], 0.3),
        }
    except Exception:
        return {}


# ─────────────────────────── Графіка ───────────────────────────
class Renderer:
    def __init__(self, pygame, screen):
        self.pg = pygame
        self.screen = screen
        family = "segoeui,arial,dejavusans"
        self.f_small = pygame.font.SysFont(family, 22)
        self.f_mid = pygame.font.SysFont(family, 30, bold=True)
        self.f_big = pygame.font.SysFont(family, 52, bold=True)
        self.f_huge = pygame.font.SysFont(family, 92, bold=True)
        self.sprites = {k: self.make_item_sprite(k) for k in GOOD + BAD + ("gold",)}
        self.rot_cache = {}
        self.background = self.make_background()
        self.vignette = self.make_vignette()
        self.particles = []
        self.popups = []
        self.leaves = [self.new_leaf(random.uniform(0, HEIGHT)) for _ in range(10)]
        self.shake = 0.0
        self.flash = 0.0
        self.squash = 0.0
        self.banner = 0.0
        self.basket_fruits = []
        self.time = 0.0
        self.menu_items = [[random.uniform(80, WIDTH - 80), random.uniform(-700, 0),
                            random.choice(GOOD + ("gold",)), random.uniform(0, 360)] for _ in range(9)]

    # ----- допоміжне -----
    def surf(self, w, h):
        return self.pg.Surface((int(w), int(h)), self.pg.SRCALPHA)

    def text(self, target, font, msg, color, center=None, topleft=None, shadow=True, alpha=255):
        img = font.render(msg, True, color)
        if alpha < 255:
            img.set_alpha(alpha)
        rect = img.get_rect(center=center) if center else img.get_rect(topleft=topleft)
        if shadow:
            sh = font.render(msg, True, (40, 26, 16))
            sh.set_alpha(int(110 * alpha / 255))
            target.blit(sh, (rect.x + 2, rect.y + 3))
        target.blit(img, rect)
        return rect

    # ----- спрайти предметів -----
    def make_item_sprite(self, kind):
        pg, R = self.pg, ITEM_R
        S = R * 3
        s = self.surf(S, S)
        c = S // 2
        d = pg.draw

        def apple(body, hi, leaf=True):
            d.circle(s, body, (c - 7, c + 2), R - 3)
            d.circle(s, body, (c + 7, c + 2), R - 3)
            d.circle(s, body, (c, c + 5), R - 2)
            d.circle(s, hi, (c - 7, c - 1), R - 10)
            d.ellipse(s, (255, 255, 255, 140), (c - 12, c - 8, 7, 11))
            d.line(s, C["stem"], (c, c - R + 6), (c + 4, c - R - 5), 4)
            if leaf:
                d.polygon(s, C["leaf"], [(c + 4, c - R - 2), (c + 13, c - R - 9),
                                         (c + 20, c - R - 5), (c + 12, c - R + 1)])

        if kind == "apple":
            apple(C["apple"], C["apple_hi"])
        elif kind == "gold":
            d.circle(s, (255, 214, 90, 70), (c, c + 2), R + 10)
            apple(C["gold"], C["gold_hi"])
            for (x, y, r) in ((c + 20, c - 14, 6), (c - 22, c + 10, 4)):
                d.polygon(s, (255, 250, 220), [(x, y - r), (x + r / 3, y - r / 3), (x + r, y),
                                               (x + r / 3, y + r / 3), (x, y + r), (x - r / 3, y + r / 3),
                                               (x - r, y), (x - r / 3, y - r / 3)])
        elif kind == "rotten":
            apple(C["rotten"], (150, 118, 72), leaf=False)
            for (x, y, r) in ((c - 7, c + 4, 6), (c + 8, c + 9, 5), (c + 3, c - 6, 3)):
                d.circle(s, C["rotten_spot"], (x, y), r)
        elif kind == "pear":
            d.circle(s, C["pear"], (c, c + 7), R - 2)
            d.circle(s, C["pear"], (c, c - 9), R - 9)
            d.polygon(s, C["pear"], [(c - 12, c - 6), (c + 12, c - 6), (c + R - 3, c + 6), (c - R + 3, c + 6)])
            d.circle(s, C["pear_hi"], (c - 6, c + 5), R - 11)
            d.ellipse(s, (255, 255, 255, 130), (c - 11, c - 2, 6, 10))
            d.line(s, C["stem"], (c, c - R + 3), (c + 3, c - R - 7), 4)
            d.polygon(s, C["leaf"], [(c + 3, c - R - 3), (c + 12, c - R - 10),
                                     (c + 18, c - R - 6), (c + 10, c - R)])
        elif kind == "plum":
            d.ellipse(s, C["plum"], (c - R + 3, c - R + 4, 2 * R - 6, 2 * R))
            d.ellipse(s, C["plum_hi"], (c - R + 8, c - R + 8, R - 4, R))
            d.arc(s, (80, 40, 96), (c - 6, c - R + 4, 16, 2 * R), 1.8, 4.4, 3)
            d.ellipse(s, (255, 255, 255, 110), (c - 11, c - 9, 6, 10))
            d.line(s, C["stem"], (c, c - R + 5), (c + 3, c - R - 4), 4)
        elif kind == "stone":
            pts = [(c - R, c + 8), (c - R + 6, c - 10), (c - 4, c - R + 2), (c + 14, c - R + 6),
                   (c + R, c - 2), (c + R - 4, c + 14), (c + 2, c + R - 2), (c - 14, c + R - 4)]
            d.polygon(s, C["stone_dark"], [(x + 2, y + 3) for x, y in pts])
            d.polygon(s, C["stone"], pts)
            d.polygon(s, C["stone_hi"], [(c - R + 6, c - 10), (c - 4, c - R + 2), (c + 14, c - R + 6),
                                         (c + 4, c - 4)])
            d.line(s, C["stone_dark"], (c + 4, c - 4), (c + 2, c + R - 4), 2)
        return s

    def item_image(self, kind, angle):
        key = (kind, int(angle // 6) % 60)
        if key not in self.rot_cache:
            self.rot_cache[key] = self.pg.transform.rotate(self.sprites[kind], key[1] * 6)
        return self.rot_cache[key]

    # ----- фон -----
    def make_background(self):
        pg = self.pg
        bg = pg.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            t = y / HEIGHT
            col = tuple(int(lerp(a, b, t)) for a, b in zip(C["sky_top"], C["sky_bottom"]))
            pg.draw.line(bg, col, (0, y), (WIDTH, y))
        glow = self.surf(360, 360)
        for r, a in ((180, 30), (130, 45), (95, 70)):
            pg.draw.circle(glow, (255, 220, 120, a), (180, 180), r)
        bg.blit(glow, (WIDTH - 360, 30))
        pg.draw.circle(bg, C["sun"], (WIDTH - 180, 210), 64)
        # пагорби
        far = [(0, 520)] + [(x, 500 - 40 * math.sin(x / 210) - 18 * math.sin(x / 77)) for x in range(0, WIDTH + 40, 40)] + [(WIDTH, HEIGHT), (0, HEIGHT)]
        pg.draw.polygon(bg, C["hill_far"], far)
        near = [(0, 580)] + [(x, 575 - 28 * math.sin(x / 160 + 1) - 10 * math.sin(x / 53)) for x in range(0, WIDTH + 40, 40)] + [(WIDTH, HEIGHT), (0, HEIGHT)]
        pg.draw.polygon(bg, C["hill_near"], near)
        # паркан
        for x in range(30, WIDTH, 70):
            pg.draw.rect(bg, (198, 150, 96), (x, 588, 12, 56), border_radius=4)
        pg.draw.rect(bg, (186, 138, 86), (0, 600, WIDTH, 9))
        pg.draw.rect(bg, (186, 138, 86), (0, 622, WIDTH, 9))
        # трава
        pg.draw.rect(bg, C["grass"], (0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y))
        rnd = random.Random(4)
        for _ in range(140):
            x = rnd.uniform(0, WIDTH)
            y = rnd.uniform(GROUND_Y + 6, HEIGHT)
            pg.draw.line(bg, C["grass_dark"], (x, y), (x + rnd.uniform(-4, 4), y - rnd.uniform(6, 12)), 2)
        pg.draw.rect(bg, C["grass_dark"], (0, GROUND_Y, WIDTH, 5))
        # крони дерев угорі
        for i, x in enumerate(range(-40, WIDTH + 120, 190)):
            cy = 60 + (i % 2) * 22
            pg.draw.circle(bg, C["crown_dark"], (x + 8, cy + 14), 118)
            pg.draw.circle(bg, C["crown"], (x, cy), 112)
            pg.draw.circle(bg, C["crown_light"], (x - 30, cy - 26), 58)
            for j in range(5):
                ax = x + rnd.uniform(-80, 80)
                ay = cy + rnd.uniform(-30, 80)
                pg.draw.circle(bg, rnd.choice((C["apple"], C["pear"], C["plum"])), (int(ax), int(ay)), 8)
        return bg

    def make_vignette(self):
        v = self.surf(WIDTH, HEIGHT)
        steps = 24
        for i in range(steps):                     # м'яке золоте світіння від країв до центру
            a = int(90 * (1 - i / steps) ** 2)
            pad = i * 6
            self.pg.draw.rect(v, (230, 160, 30, a), (pad, pad, WIDTH - 2 * pad, HEIGHT - 2 * pad), 6)
        return v

    def new_leaf(self, y=None):
        return [random.uniform(0, WIDTH), -20 if y is None else y, random.uniform(-20, 20),
                random.uniform(30, 60), random.uniform(0, 6.28)]

    # ----- кошик -----
    def draw_basket(self, s, x, tilt):
        pg = self.pg
        sq = self.squash
        h = 74 * (1 - 0.18 * sq)
        w_top = BASKET_W * (1 + 0.08 * sq)
        w_bot = BASKET_W * 0.76
        bottom = GROUND_Y + 14
        top = bottom - h
        lean = tilt * 10
        shadow = self.surf(w_top + 40, 26)
        pg.draw.ellipse(shadow, (40, 60, 20, 90), (0, 0, w_top + 40, 26))
        s.blit(shadow, (x - w_top / 2 - 20, bottom - 12))
        # фрукти всередині кошика
        for i, kind in enumerate(self.basket_fruits[-7:]):
            fx = x + lean + (i - 3) * 20
            fy = top - 4 - (i % 2) * 6
            pg.draw.circle(s, C[kind] if kind in C else C["apple"], (int(fx), int(fy)), 14)
            pg.draw.circle(s, (255, 255, 255), (int(fx) - 5, int(fy) - 5), 3)
        body = [(x - w_top / 2 + lean, top), (x + w_top / 2 + lean, top),
                (x + w_bot / 2, bottom), (x - w_bot / 2, bottom)]
        pg.draw.polygon(s, C["basket"], body)
        # плетіння
        rows = 5
        for r in range(rows):
            t0, t1 = r / rows, (r + 1) / rows
            y0, y1 = lerp(top, bottom, t0), lerp(top, bottom, t1)
            wl0 = lerp(w_top, w_bot, t0) / 2
            wl1 = lerp(w_top, w_bot, t1) / 2
            l0 = lerp(lean, 0, t0)
            l1 = lerp(lean, 0, t1)
            if r % 2 == 0:
                pg.draw.polygon(s, C["basket_light"], [(x - wl0 + l0, y0 + 2), (x + wl0 + l0, y0 + 2),
                                                       (x + wl1 + l1, y1 - 2), (x - wl1 + l1, y1 - 2)])
            pg.draw.line(s, C["basket_dark"], (x - wl1 + l1, y1), (x + wl1 + l1, y1), 2)
        for k in range(-3, 4):
            xt = x + lean + k * w_top / 7.5
            xb = x + k * w_bot / 7.5
            pg.draw.line(s, C["basket_dark"], (xt, top), (xb, bottom), 3)
        pg.draw.polygon(s, C["basket_dark"], body, 3)
        pg.draw.rect(s, C["basket_dark"], (x - w_top / 2 - 8 + lean, top - 8, w_top + 16, 16), border_radius=8)
        pg.draw.rect(s, C["basket_light"], (x - w_top / 2 - 4 + lean, top - 6, w_top + 8, 5), border_radius=3)

    # ----- ефекти -----
    def burst(self, x, y, color, n=14, speed=260, gravity=700, size=(3, 7)):
        for _ in range(n):
            a = random.uniform(math.pi * 1.05, math.pi * 1.95)
            v = random.uniform(speed * 0.4, speed)
            self.particles.append([x, y, math.cos(a) * v, math.sin(a) * v, 0.0,
                                   random.uniform(0.4, 0.8), color, random.uniform(*size), gravity])

    def popup(self, x, y, msg, color):
        self.popups.append([x, y, msg, color, 0.0])

    def handle_events(self, game, sounds):
        for ev in game.events:
            kind = ev[0]
            if kind == "catch":
                x, y, item_kind, gained = ev[1], ev[2], ev[3], ev[4]
                color = C["gold"] if item_kind == "gold" else C[item_kind]
                self.burst(x, y, color)
                self.burst(x, y, (255, 250, 230), n=6, size=(2, 4))
                self.popup(x, y - 30, f"+{gained}", C["cream"] if gained == 1 else C["gold_hi"])
                self.squash = 1.0
                self.basket_fruits.append("gold" if item_kind == "gold" else item_kind)
                snd = sounds.get("combo" if gained > 1 else "catch")
                if snd:
                    snd.play()
            elif kind == "hit":
                self.burst(ev[1], ev[2], C["stone"], n=18, speed=320)
                self.popup(ev[1], ev[2] - 30, "−1", (255, 120, 100))
                self.shake = 0.35
                self.flash = 0.25
                if sounds.get("hit"):
                    sounds["hit"].play()
            elif kind == "gold":
                self.banner = 1.0
                if sounds.get("gold"):
                    sounds["gold"].play()
            elif kind == "land":
                color = C["gold"] if ev[3] == "gold" else C[ev[3]]
                self.burst(ev[1], ev[2], color, n=8, speed=160, size=(2, 5))
                if sounds.get("land"):
                    sounds["land"].play()
            elif kind == "end":
                if sounds.get("end"):
                    sounds["end"].play()

    def update_fx(self, dt, slow):
        self.time += dt
        k = SLOW_FACTOR if slow else 1.0
        for p in self.particles[:]:
            p[4] += dt
            if p[4] >= p[5]:
                self.particles.remove(p)
                continue
            p[3] += p[8] * dt * k
            p[0] += p[2] * dt * k
            p[1] += p[3] * dt * k
        for p in self.popups[:]:
            p[4] += dt
            p[1] -= 50 * dt
            if p[4] > 0.9:
                self.popups.remove(p)
        for lf in self.leaves:
            lf[1] += lf[3] * dt
            lf[0] += math.sin(self.time * 1.3 + lf[4]) * 30 * dt + lf[2] * dt
            lf[4] += dt
            if lf[1] > GROUND_Y:
                lf[:] = self.new_leaf()
        self.shake = max(0.0, self.shake - dt)
        self.flash = max(0.0, self.flash - dt)
        self.squash = max(0.0, self.squash - dt * 5)
        self.banner = max(0.0, self.banner - dt * 0.6)

    # ----- малювання світу -----
    def draw_world(self, game):
        pg = self.pg
        world = self.screen
        world.blit(self.background, (0, 0))
        for lf in self.leaves:
            leaf = self.surf(18, 10)
            pg.draw.ellipse(leaf, (*C["leaf"], 170), (0, 0, 18, 10))
            world.blit(pg.transform.rotate(leaf, math.degrees(lf[4])), (lf[0], lf[1]))

        # тіні-підказки: куди впаде предмет
        for item in game.items:
            height = clamp((GROUND_Y - item.y) / (GROUND_Y - SPAWN_Y), 0, 1)
            w = int(lerp(46, 16, height))
            sh = self.surf(w, 10)
            pg.draw.ellipse(sh, (40, 60, 20, int(lerp(120, 40, height))), (0, 0, w, 10))
            world.blit(sh, (item.x - w / 2, GROUND_Y + 6))

        tilt = clamp(game.basket_v / BASKET_MAX_SPEED, -1, 1)
        self.draw_basket(world, game.basket_x, tilt)

        for item in game.items:
            img = self.item_image(item.kind, item.angle)
            if item.age < HANG_TIME:                     # предмет «визріває» в кроні
                scale = 0.4 + 0.6 * item.age / HANG_TIME
                w = max(1, int(img.get_width() * scale))
                img = pg.transform.smoothscale(img, (w, w))
            world.blit(img, img.get_rect(center=(item.x, item.y)))

        for p in self.particles:
            alpha = int(255 * (1 - p[4] / p[5]))
            dot = self.surf(p[7] * 2 + 2, p[7] * 2 + 2)
            pg.draw.circle(dot, (*p[6][:3], alpha), (p[7] + 1, p[7] + 1), p[7])
            world.blit(dot, (p[0] - p[7], p[1] - p[7]))
        for p in self.popups:
            alpha = int(255 * clamp(1.2 - p[4] / 0.9, 0, 1))
            self.text(world, self.f_mid, p[2], p[3], center=(p[0], p[1]), alpha=alpha)

        if game.state == SLOW or self.banner > 0:
            tint = self.surf(WIDTH, HEIGHT)
            tint.fill((255, 200, 80, 34))
            world.blit(tint, (0, 0))
            world.blit(self.vignette, (0, 0))
        if self.flash > 0:
            red = self.surf(WIDTH, HEIGHT)
            red.fill((200, 40, 30, int(120 * self.flash / 0.25)))
            world.blit(red, (0, 0))

    # ----- інтерфейс -----
    def panel(self, rect, alpha=215, radius=18):
        p = self.surf(rect[2], rect[3])
        self.pg.draw.rect(p, (*C["panel"], alpha), (0, 0, rect[2], rect[3]), border_radius=radius)
        self.screen.blit(p, (rect[0], rect[1]))

    def heart(self, x, y, full):
        pg, s = self.pg, self.screen
        col = C["red"] if full else (120, 100, 86)
        pts = [(x - 13, y - 2), (x, y + 13), (x + 13, y - 2)]
        if full:
            pg.draw.circle(s, col, (x - 7, y - 4), 8)
            pg.draw.circle(s, col, (x + 7, y - 4), 8)
            pg.draw.polygon(s, col, pts)
            pg.draw.circle(s, (255, 170, 150), (x - 9, y - 7), 3)
        else:
            pg.draw.circle(s, col, (x - 7, y - 4), 8, 3)
            pg.draw.circle(s, col, (x + 7, y - 4), 8, 3)
            pg.draw.lines(s, col, False, pts, 3)

    def draw_hud(self, game):
        pg, s = self.pg, self.screen
        # очки
        self.panel((20, 18, 250, 66))
        s.blit(self.sprites["apple"], (24, 18))
        self.text(s, self.f_big, str(game.score), C["cream"], topleft=(92, 18), shadow=False)
        if game.multiplier() > 1:
            self.panel((280, 30, 150, 44), radius=14)
            self.text(s, self.f_mid, f"Комбо ×{game.multiplier()}", C["gold_hi"], center=(355, 52), shadow=False)
        # таймер
        left = max(0.0, ROUND_TIME - game.elapsed)
        self.panel((WIDTH / 2 - 200, 22, 400, 58))
        pg.draw.rect(s, (90, 68, 50), (WIDTH / 2 - 130, 42, 300, 18), border_radius=9)
        fill_col = C["gold"] if left > 5 else C["red"]
        pg.draw.rect(s, fill_col, (WIDTH / 2 - 130, 42, int(300 * left / ROUND_TIME), 18), border_radius=9)
        self.text(s, self.f_mid, f"{int(left // 60)}:{int(left % 60):02d}", C["cream"],
                  center=(WIDTH / 2 - 160, 51), shadow=False)
        # життя
        self.panel((WIDTH - 180, 18, 160, 66))
        for i in range(START_LIVES):
            self.heart(WIDTH - 140 + i * 44, 52, i < game.lives)
        # сповільнення
        if game.state == SLOW:
            self.panel((WIDTH / 2 - 170, 96, 340, 56), alpha=200)
            self.text(s, self.f_mid, "Сповільнення ×0,5", C["gold_hi"], center=(WIDTH / 2, 116), shadow=False)
            pg.draw.rect(s, C["gold"], (WIDTH / 2 - 120, 134, int(240 * game.slow_left / SLOW_TIME), 8),
                         border_radius=4)
        if game.elapsed < 1.2 and game.state in (PLAY, SLOW):
            a = int(255 * clamp(1.6 - game.elapsed * 1.3, 0, 1))
            self.text(s, self.f_huge, "Поїхали!", C["cream"], center=(WIDTH / 2, HEIGHT / 2 - 40), alpha=a)

    def dim(self, alpha=140):
        d = self.surf(WIDTH, HEIGHT)
        d.fill((40, 26, 16, alpha))
        self.screen.blit(d, (0, 0))

    def card(self, rect):
        pg, s = self.pg, self.screen
        sh = self.surf(rect[2], rect[3])
        pg.draw.rect(sh, (30, 20, 10, 90), (0, 0, rect[2], rect[3]), border_radius=28)
        s.blit(sh, (rect[0] + 6, rect[1] + 10))
        pg.draw.rect(s, C["cream"], rect, border_radius=28)
        pg.draw.rect(s, C["basket_light"], rect, 4, border_radius=28)

    def draw_menu(self, game, dt):
        pg, s = self.pg, self.screen
        s.blit(self.background, (0, 0))
        for m in self.menu_items:
            m[1] += 90 * dt
            m[3] += 40 * dt
            if m[1] > GROUND_Y:
                m[0], m[1] = random.uniform(80, WIDTH - 80), random.uniform(-200, 0)
            img = self.item_image(m[2], m[3])
            s.blit(img, img.get_rect(center=(m[0], m[1])))
        self.dim(70)
        self.text(s, self.f_huge, "Кошик врожаю", C["cream"], center=(WIDTH / 2, 150))
        self.text(s, self.f_mid, "Лови врожай, оминай каміння, побий свій рекорд", C["cream"], center=(WIDTH / 2, 222))
        self.card((WIDTH / 2 - 430, 270, 860, 250))
        cols = [("Лови", ("apple", "pear", "plum"), "+1 очко, комбо ×2 і ×3"),
                ("Оминай", ("rotten", "stone"), "мінус одне життя"),
                ("Бонус", ("gold",), "сповільнення на 3 с")]
        for i, (title, kinds, desc) in enumerate(cols):
            cx = WIDTH / 2 - 285 + i * 285
            self.text(s, self.f_mid, title, C["ink"], center=(cx, 305), shadow=False)
            for j, k in enumerate(kinds):
                img = self.sprites[k]
                s.blit(img, img.get_rect(center=(cx + (j - (len(kinds) - 1) / 2) * 70, 385)))
            self.text(s, self.f_small, desc, (107, 85, 70), center=(cx, 465), shadow=False)
        pulse = int(180 + 75 * math.sin(self.time * 4))
        self.text(s, self.f_big, "Натисни ПРОБІЛ, щоб почати", C["cream"], center=(WIDTH / 2, 580), alpha=pulse)
        self.text(s, self.f_small, "← → або A D — рух   ·   P — пауза   ·   Esc — вихід", C["cream"],
                  center=(WIDTH / 2, 640))
        if game.best:
            self.text(s, self.f_mid, f"Рекорд: {game.best}", C["gold_hi"], center=(WIDTH / 2, 682))

    def star(self, cx, cy, r, filled):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        if filled:
            self.pg.draw.polygon(self.screen, C["gold"], pts)
        self.pg.draw.polygon(self.screen, C["basket_dark"], pts, 3)

    def draw_pause(self):
        self.dim(150)
        self.card((WIDTH / 2 - 260, HEIGHT / 2 - 110, 520, 220))
        self.text(self.screen, self.f_big, "Пауза", C["ink"], center=(WIDTH / 2, HEIGHT / 2 - 40), shadow=False)
        self.text(self.screen, self.f_small, "P — продовжити   ·   Esc — у меню", (107, 85, 70),
                  center=(WIDTH / 2, HEIGHT / 2 + 30), shadow=False)

    def draw_game_over(self, game):
        s = self.screen
        self.dim(150)
        x0, y0, w, h = WIDTH / 2 - 300, 110, 600, 500
        self.card((x0, y0, w, h))
        title = "Життя скінчились" if game.lives <= 0 else "Раунд завершено"
        self.text(s, self.f_big, title, C["ink"], center=(WIDTH / 2, y0 + 60), shadow=False)
        for i in range(3):
            self.star(WIDTH / 2 + (i - 1) * 90, y0 + 140, 34, i < game.stars())
        self.text(s, self.f_huge, str(game.score), C["ink"], center=(WIDTH / 2, y0 + 235), shadow=False)
        if game.new_record:
            self.text(s, self.f_mid, "Новий рекорд!", C["red"], center=(WIDTH / 2, y0 + 300), shadow=False)
        else:
            self.text(s, self.f_mid, f"Рекорд: {game.best}", (107, 85, 70), center=(WIDTH / 2, y0 + 300), shadow=False)
        stats = [("Спіймано", game.caught), ("Пропущено", game.missed_good), ("Найкраще комбо", game.best_combo)]
        for i, (label, value) in enumerate(stats):
            cx = x0 + 110 + i * 190
            self.text(s, self.f_mid, str(value), C["ink"], center=(cx, y0 + 360), shadow=False)
            self.text(s, self.f_small, label, (107, 85, 70), center=(cx, y0 + 395), shadow=False)
        pulse = int(180 + 75 * math.sin(self.time * 4))
        self.text(s, self.f_mid, "Пробіл — ще раз   ·   Esc — у меню", C["basket_dark"],
                  center=(WIDTH / 2, y0 + 455), shadow=False, alpha=pulse)

    def draw(self, game, dt):
        if game.state == MENU:
            self.draw_menu(game, dt)
            return
        self.draw_world(game)
        if self.shake > 0:                               # тряска екрана після удару
            amp = 14 * self.shake / 0.35
            frame = self.screen.copy()
            self.screen.blit(frame, (random.uniform(-amp, amp), random.uniform(-amp, amp)))
        self.draw_hud(game)
        if game.state == PAUSE:
            self.draw_pause()
        elif game.state == GAME_OVER:
            self.draw_game_over(game)


# ─────────────────────────── Головний цикл ───────────────────────────
def main():
    import pygame

    pygame.init()
    flags = pygame.SCALED if hasattr(pygame, "SCALED") else 0
    screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
    pygame.display.set_caption("Кошик врожаю")
    clock = pygame.time.Clock()
    sounds = make_sounds(pygame)
    game = Game(best=load_best())
    view = Renderer(pygame, screen)

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000, 1 / 30)     # захист від стрибків часу
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    if game.fire("start"):
                        view.basket_fruits.clear()
                        view.particles.clear()
                        view.popups.clear()
                elif event.key == pygame.K_p:
                    game.fire("pause")
                elif event.key == pygame.K_ESCAPE:
                    if game.state == MENU:
                        running = False
                    else:
                        game.fire("menu")

        keys = pygame.key.get_pressed()
        move = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        was_over = game.state == GAME_OVER
        game.update(dt, move)
        view.handle_events(game, sounds)
        if game.state == GAME_OVER and not was_over:
            save_best(game.best)
            save_log(game.log_row())
        if game.state != PAUSE:
            view.update_fx(dt, game.state == SLOW)
        view.draw(game, dt)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
