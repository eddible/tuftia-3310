"""System-wide AW9523 5x3 MX keypad bridge for Pimoroni Tufty 2350 (Badgeware).

Installed from /system/main.py before launching the Badgeware menu so your
Nokia 3310 MX keypad works across the official Tufty launcher and all apps:
  - Top row (C, NAVI, DOWN)  -> BUTTON_A, BUTTON_B, BUTTON_C (3 buttons below screen)
  - D-pad (2, 4, 6, 8)       -> BUTTON_UP, BUTTON_A (left), BUTTON_C (right), BUTTON_DOWN
  - Center ('5')             -> BUTTON_B (center button)
  - Outer corners ('1', '3') -> BUTTON_A (left), BUTTON_C (right)
  - '*' + '#' OR hold '#'    -> Return to launcher menu

When the Nokia 3310 app itself runs, it sets `badge._nokia_app_active = True`
so this bridge yields the I2C bus and lets the 3310 app read all 15 MX keys
directly without double-triggering.
"""

import time

AW9523_ADDR = 0x58
REG_INPUT0 = 0x00
REG_INPUT1 = 0x01
REG_OUTPUT0 = 0x02
REG_CONFIG0 = 0x04
REG_CHIPID = 0x10
REG_GCR = 0x11
REG_LEDMODE0 = 0x12

# Scan all 5 rows of the 5x3 matrix:
#   row 8  (P1_0): col 3 = C -> A,  col 2 = NAVI -> B,  col 1 = DOWN -> C
#   row 9  (P1_1): col 3 = 1 -> A,  col 2 = 2 -> UP,    col 1 = 3 -> C
#   row 10 (P1_2): col 3 = 4 -> A,  col 2 = 5 -> B,     col 1 = 6 -> C
#   row 11 (P1_3): col 2 = 8 -> DOWN
#   row 0  (P0_0): col 3 = '*', col 1 = '#' (combo or hold '#' -> HOME)
_SCAN_ROWS = (8, 9, 10, 11, 0)
_DEBOUNCE_MS = 20
_HOME_HOLD_MS = 800  # Hold '#' for 0.8s (or press '*' + '#' together) to return to launcher


class _AW9523SystemBridge:
    """Fast, self-contained AW9523 Hi-Z matrix scanner for Badgeware button injection."""

    def __init__(self, i2c, btn_map, home_btn=None, on_home=None, address=AW9523_ADDR):
        self.i2c = i2c
        self.address = address
        self.btn_map = btn_map  # {(row_pin, col_pin): Pin}
        self.home_btn = home_btn
        self.on_home = on_home  # callable() to force-exit back to launcher menu
        self.in_launcher = True
        self._hash_down_since = None

        # Verify chip ID (0x23)
        if self.i2c.readfrom_mem(self.address, REG_CHIPID, 1)[0] != 0x23:
            raise OSError("Unexpected AW9523 chip ID")

        # GPIO mode on all pins, Port 0 push-pull, all Hi-Z inputs, outputs pre-latched LOW
        self.i2c.writeto_mem(self.address, REG_GCR, b"\x10")
        self.i2c.writeto_mem(self.address, REG_LEDMODE0, b"\xff\xff")
        self.i2c.writeto_mem(self.address, REG_CONFIG0, b"\xff\xff")
        self.i2c.writeto_mem(self.address, REG_OUTPUT0, b"\x00\x00")

        self._lockout_until = {}
        self._stable = {}

        self.pressed = set()
        self.held = set()
        self.released = set()
        self.changed = set()

    def _set_dir(self, mask16):
        self.i2c.writeto_mem(
            self.address,
            REG_CONFIG0,
            bytes((mask16 & 0xFF, (mask16 >> 8) & 0xFF)),
        )

    def _read_p0(self):
        return self.i2c.readfrom_mem(self.address, REG_INPUT0, 1)[0]

    def clear_state(self):
        self.pressed.clear()
        self.held.clear()
        self.released.clear()
        self.changed.clear()
        self._lockout_until.clear()
        self._stable.clear()

    def poll(self, now_ms):
        self.pressed.clear()
        self.released.clear()
        self.changed.clear()

        star_down = False
        hash_down = False
        # OR-combine across aliases so multiple MX keys mapping to the same Tufty
        # button (e.g. C / 1 / 4 -> BUTTON_A) never overwrite each other.
        btn_down = {}
        for btn in self.btn_map.values():
            btn_down[btn] = False

        for rp in _SCAN_ROWS:
            self._set_dir(0xFFFF & ~(1 << rp))
            p0 = self._read_p0()

            if rp == 0:
                star_down = ((p0 >> 3) & 1) == 0
                hash_down = ((p0 >> 1) & 1) == 0
                continue

            for (mr, mc), btn in self.btn_map.items():
                if mr == rp and (((p0 >> mc) & 1) == 0):
                    btn_down[btn] = True

        self._set_dir(0xFFFF)

        for btn, down in btn_down.items():
            self._update_btn(btn, down, now_ms)

        # Track long-press on '#' (one-handed HOME shortcut) as well as '*' + '#' combo
        if hash_down:
            if self._hash_down_since is None:
                self._hash_down_since = now_ms
        else:
            self._hash_down_since = None

        hash_long = (
            self._hash_down_since is not None
            and (now_ms - self._hash_down_since) >= _HOME_HOLD_MS
        )
        home_triggered = (star_down and hash_down) or hash_long

        if self.home_btn is not None:
            self._update_btn(self.home_btn, home_triggered, now_ms)

        # Badgeware's run() loop checks hardware HOME directly instead of badge.pressed(),
        # so when inside an app, invoke on_home() (reset back to launcher) directly!
        if (
            not self.in_launcher
            and self.on_home is not None
            and ((self.home_btn in self.pressed) or hash_long)
        ):
            self._hash_down_since = None
            self.on_home()

    def _update_btn(self, btn, down, now_ms):
        """Eager 0ms debounce: fires immediately on edge, then locks out chatter."""
        prev_stable = self._stable.get(btn, False)
        lockout = self._lockout_until.get(btn, 0)

        if down != prev_stable:
            if now_ms >= lockout:
                self._stable[btn] = down
                self._lockout_until[btn] = now_ms + _DEBOUNCE_MS
                self.changed.add(btn)
                if down:
                    self.pressed.add(btn)
                    self.held.add(btn)
                else:
                    self.released.add(btn)
                    self.held.discard(btn)
        elif down:
            self.held.add(btn)


def install(badge_obj, btn_a, btn_b, btn_c, btn_up, btn_down, btn_home=None, on_home=None):
    """Patch Badge methods in-place so all Badgeware apps receive AW9523 keys."""
    cls = badge_obj.__class__
    if getattr(cls, "_aw9523_installed", False):
        return True

    try:
        from machine import I2C, Pin

        try:
            i2c = I2C()
        except Exception:
            i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)

        if AW9523_ADDR not in i2c.scan():
            return False

        btn_map = {
            # Top row -> 3 bottom buttons below Tufty screen
            (8, 3): btn_a,     # C    -> BUTTON_A (bottom-left)
            (8, 2): btn_b,     # NAVI -> BUTTON_B (bottom-center)
            (8, 1): btn_c,     # DOWN -> BUTTON_C (bottom-right)
            # Outer corners 1 & 3 -> bottom-left & bottom-right
            (9, 3): btn_a,     # 1    -> BUTTON_A
            (9, 1): btn_c,     # 3    -> BUTTON_C
            # D-pad 2/4/6/8 + 5 center
            (9, 2): btn_up,    # 2    -> BUTTON_UP (up)
            (10, 3): btn_a,    # 4    -> BUTTON_A (left)
            (10, 2): btn_b,    # 5    -> BUTTON_B (center)
            (10, 1): btn_c,    # 6    -> BUTTON_C (right)
            (11, 2): btn_down, # 8    -> BUTTON_DOWN (down)
        }
        bridge = _AW9523SystemBridge(i2c, btn_map, home_btn=btn_home, on_home=on_home)
    except Exception:
        return False

    orig_poll = cls.poll
    orig_pressed = cls.pressed
    orig_held = cls.held
    orig_released = cls.released
    orig_changed = cls.changed

    def _merge(orig_res, extra_set, button):
        if button is not None:
            return bool(orig_res) or (button in extra_set)
        if not extra_set:
            return orig_res
        merged = list(orig_res)
        for b in extra_set:
            if b not in merged:
                merged.append(b)
        return tuple(merged)

    def _poll(self):
        orig_poll(self)
        if getattr(self, "_nokia_app_active", False):
            if bridge.held or bridge.pressed or bridge.released:
                bridge.clear_state()
            return
        try:
            now = getattr(self, "ticks", None)
            if now is None:
                now = time.ticks_ms()
            bridge.poll(now)
        except Exception:
            pass

    def _pressed(self, button=None):
        res = orig_pressed(self) if button is None else orig_pressed(self, button)
        if getattr(self, "_nokia_app_active", False):
            return res
        return _merge(res, bridge.pressed, button)

    def _held(self, button=None):
        res = orig_held(self) if button is None else orig_held(self, button)
        if getattr(self, "_nokia_app_active", False):
            return res
        return _merge(res, bridge.held, button)

    def _released(self, button=None):
        res = orig_released(self) if button is None else orig_released(self, button)
        if getattr(self, "_nokia_app_active", False):
            return res
        return _merge(res, bridge.released, button)

    def _changed(self, button=None):
        res = orig_changed(self) if button is None else orig_changed(self, button)
        if getattr(self, "_nokia_app_active", False):
            return res
        return _merge(res, bridge.changed, button)

    cls.poll = _poll
    cls.pressed = _pressed
    cls.held = _held
    cls.released = _released
    cls.changed = _changed
    cls._aw9523_installed = True
    badge_obj._aw9523_bridge = bridge
    badge_obj._nokia_app_active = False
    return True
