"""Classic Nokia 3310 Snake II game rendered on the 84x48 monochrome LCD."""

# Grid dimensions inside the 84x48 playfield:
# Top HUD takes y=0..7, border is x=1..82, y=9..46 -> inner x=3..80 (78px), y=11..43 (33px).
CELL = 3
GRID_W = 26
GRID_H = 11
ORIGIN_X = 3
ORIGIN_Y = 11

# Directions: (dx, dy)
DIR_UP = (0, -1)
DIR_DOWN = (0, 1)
DIR_LEFT = (-1, 0)
DIR_RIGHT = (1, 0)

# Clockwise direction cycle for 2-button (UP/DOWN) turning support on Tufty onboard buttons
_CW_DIRS = (DIR_UP, DIR_RIGHT, DIR_DOWN, DIR_LEFT)


class _PRNG:
    """Tiny deterministic LCG so Snake works identically on MicroPython & CPython."""

    def __init__(self, seed=3310):
        self.state = seed & 0xFFFFFFFF

    def next_int(self, bound):
        self.state = (1664525 * self.state + 1013904223) & 0xFFFFFFFF
        return (self.state >> 16) % bound


class SnakeGame:
    """Authentic Nokia 3310 Snake II engine."""

    def __init__(self, level=5, wrap=True):
        self.level = level  # 1 (slow) .. 9 (fast)
        self.wrap = wrap
        self.high_score = 0
        self.rng = _PRNG(3310)
        self.reset(0)

    def reset(self, now_ms=0):
        self.rng = _PRNG((now_ms ^ 0x3310) or 3310)
        mid_y = GRID_H // 2
        self.body = [(10, mid_y), (9, mid_y), (8, mid_y), (7, mid_y), (6, mid_y)]
        self.direction = DIR_RIGHT
        self.dir_queue = []  # up to 2 buffered turns so rapid corner taps never drop
        self.grow = 0
        self.score = 0
        self.paused = False
        self.game_over = False
        self.last_step_ms = now_ms
        self.bonus = None  # (x, y, expire_ms)
        self.food_eaten = 0
        self.food = self._spawn_food()

    @property
    def step_interval_ms(self):
        # Level 1 = 260ms, Level 5 = 140ms, Level 9 = 65ms
        table = (260, 225, 195, 165, 140, 120, 100, 82, 65)
        idx = max(0, min(len(table) - 1, self.level - 1))
        return table[idx]

    def _spawn_food(self):
        occupied = set(self.body)
        if self.bonus:
            occupied.add((self.bonus[0], self.bonus[1]))
        for _ in range(200):
            x = self.rng.next_int(GRID_W)
            y = self.rng.next_int(GRID_H)
            if (x, y) not in occupied:
                return (x, y)
        # Fallback deterministic scan
        for y in range(GRID_H):
            for x in range(GRID_W):
                if (x, y) not in occupied:
                    return (x, y)
        return (0, 0)

    def _set_dir(self, new_dir):
        # Validate against the last queued direction (or current direction if empty)
        ref = self.dir_queue[-1] if self.dir_queue else self.direction
        if new_dir == ref:
            return
        # Disallow immediate 180-degree reversal
        if (new_dir[0] + ref[0] == 0) and (new_dir[1] + ref[1] == 0):
            return
        if len(self.dir_queue) < 2:
            self.dir_queue.append(new_dir)
        else:
            self.dir_queue[-1] = new_dir

    def _turn(self, delta):
        ref = self.dir_queue[-1] if self.dir_queue else self.direction
        idx = _CW_DIRS.index(ref)
        self._set_dir(_CW_DIRS[(idx + delta) % 4])

    def handle_key(self, key, now_ms):
        """Process a Nokia key. Returns False if the user wants to exit Snake."""
        if key == "C":
            return False

        if self.game_over:
            if key == "NAVI":
                self.reset(now_ms)
            return True

        if key == "NAVI":
            self.paused = not self.paused
            self.last_step_ms = now_ms
            return True

        if self.paused:
            return True

        # Classic Nokia 3310 keypad controls: 2=Up, 8=Down, 4=Left, 6=Right
        if key == "2":
            self._set_dir(DIR_UP)
        elif key == "8":
            self._set_dir(DIR_DOWN)
        elif key == "4" or key == "LEFT":
            self._set_dir(DIR_LEFT)
        elif key == "6" or key == "RIGHT":
            self._set_dir(DIR_RIGHT)
        elif key == "1" or key == "UP":
            # Turn counter-clockwise (super handy on Tufty's 5 onboard buttons!)
            self._turn(-1)
        elif key == "3" or key == "DOWN":
            # Turn clockwise
            self._turn(1)
        return True

    def update(self, now_ms):
        """Advance snake physics if enough time has elapsed. Returns True if redrawn."""
        if self.paused or self.game_over:
            return False

        if self.bonus and now_ms >= self.bonus[2]:
            self.bonus = None

        if now_ms - self.last_step_ms < self.step_interval_ms:
            return False
        self.last_step_ms = now_ms

        if self.dir_queue:
            self.direction = self.dir_queue.pop(0)
        hx, hy = self.body[0]
        nx = hx + self.direction[0]
        ny = hy + self.direction[1]

        if self.wrap:
            nx %= GRID_W
            ny %= GRID_H
        else:
            if nx < 0 or nx >= GRID_W or ny < 0 or ny >= GRID_H:
                self.game_over = True
                return True

        # Tail vacates unless growing
        check_body = self.body if self.grow > 0 else self.body[:-1]
        if (nx, ny) in check_body:
            self.game_over = True
            return True

        self.body.insert(0, (nx, ny))
        if self.grow > 0:
            self.grow -= 1
        else:
            self.body.pop()

        if (nx, ny) == self.food:
            self.grow += 1
            self.score += self.level
            self.food_eaten += 1
            if self.score > self.high_score:
                self.high_score = self.score
            self.food = self._spawn_food()
            # Every 5 apples, spawn a classic flashing bonus critter
            if self.food_eaten % 5 == 0 and self.bonus is None:
                bx, by = self._spawn_food()
                self.bonus = (bx, by, now_ms + 5000)

        if self.bonus and (nx, ny) == (self.bonus[0], self.bonus[1]):
            self.score += self.level * 5
            if self.score > self.high_score:
                self.high_score = self.score
            self.bonus = None

        return True

    def render(self, fb, now_ms):
        fb.clear(0)

        # Top HUD: 4-digit score on left, bonus timer or level on right
        score_str = "%04d" % (self.score % 10000)
        fb.text_small(score_str, 2, 1, 1)

        if self.bonus:
            rem = max(0, (self.bonus[2] - now_ms) // 100)
            fb.text_small_right("*%02d" % min(99, rem), 82, 1, 1)
        else:
            fb.text_small_right("L%d" % self.level, 82, 1, 1)

        # Divider & arena frame (dashed if wrap mode, solid if boxed)
        fb.hline(0, 7, 84, 1)
        if self.wrap:
            for x in range(1, 83, 2):
                fb.pixel(x, 9, 1)
                fb.pixel(x, 46, 1)
            for y in range(9, 47, 2):
                fb.pixel(1, y, 1)
                fb.pixel(82, y, 1)
        else:
            fb.rect(1, 9, 82, 38, 1)

        # Draw classic Nokia diamond/cross food
        fx, fy = self.food
        px = ORIGIN_X + fx * CELL
        py = ORIGIN_Y + fy * CELL
        fb.pixel(px + 1, py, 1)
        fb.pixel(px, py + 1, 1)
        fb.pixel(px + 2, py + 1, 1)
        fb.pixel(px + 1, py + 2, 1)

        # Draw flashing bonus critter
        if self.bonus and ((now_ms // 160) & 1) == 0:
            bx, by, _ = self.bonus
            bpx = ORIGIN_X + bx * CELL
            bpy = ORIGIN_Y + by * CELL
            fb.fill_rect(bpx, bpy, 3, 3, 1)
            fb.pixel(bpx + 1, bpy + 1, 0)

        # Draw segmented Nokia snake
        for i, (sx, sy) in enumerate(self.body):
            spx = ORIGIN_X + sx * CELL
            spy = ORIGIN_Y + sy * CELL
            if i == 0:
                # Head: solid 3x3 with tiny eye notch
                fb.fill_rect(spx, spy, 3, 3, 1)
                if self.direction == DIR_RIGHT:
                    fb.pixel(spx + 2, spy, 0)
                elif self.direction == DIR_LEFT:
                    fb.pixel(spx, spy, 0)
                elif self.direction == DIR_UP:
                    fb.pixel(spx, spy, 0)
                else:
                    fb.pixel(spx, spy + 2, 0)
            elif i == len(self.body) - 1:
                # Tapered tail
                fb.fill_rect(spx + 1, spy + 1, 2, 2, 1)
            else:
                # Classic thick body with subtle pixel notch for segment look
                fb.fill_rect(spx, spy, 3, 3, 1)
                if (i & 1) == 0:
                    fb.pixel(spx + 1, spy + 1, 0)

        # Overlays for Pause / Game Over
        if self.paused:
            self._draw_box(fb, "Paused", "NAVI:Go C:Exit")
        elif self.game_over:
            self._draw_box(fb, "Game over!", "Score: %d" % self.score)

    def _draw_box(self, fb, title, sub):
        fb.fill_rect(7, 15, 70, 22, 0)
        fb.rect(7, 15, 70, 22, 1)
        fb.hline(8, 37, 70, 1)
        fb.vline(77, 16, 22, 1)
        fb.text_centered(title, 18, 1, bold=True, x0=8, x1=76)
        fb.text_centered(sub, 27, 1, bold=False, x0=8, x1=76)
