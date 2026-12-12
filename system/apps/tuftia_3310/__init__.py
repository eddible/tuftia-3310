"""Pimoroni Tufty 2350 (Badgeware) app for the Replica Nokia 3310 UI.

Hardware setup:
  - Display: Pimoroni Tufty 2350 320x240 IPS LCD (HIRES mode, 3x4 integer scale = 252x192)
  - Keypad:  Adafruit AW9523 GPIO Expander on Tufty's Qw/ST I2C port (0x58 default)
  - Standalone fallback using Tufty's 5 onboard front buttons:
      UP / DOWN -> Nokia UP / DOWN (and Snake II counter-clockwise / clockwise turns)
      A         -> Nokia C (Clear / Back / Exit)
      B         -> Nokia NAVI (Menu / Select / Call / OK / Pause Snake)
      C         -> Nokia * (Menu + * keyguard lock/unlock, Calc operator)
"""

APP_DIR = "/system/apps/tuftia_3310"

import os
import sys
import time

os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

import badgeware
from badgeware import State
from nokia3310.aw9523 import AW9523, DEFAULT_ADDR
from nokia3310.framebuffer import HEIGHT as LCD_H, WIDTH as LCD_W
from nokia3310.keypad import AW9523Keypad
from nokia3310.ui import Nokia3310UI

# --- Hardware Configuration --------------------------------------------------

# AW9523 wiring mode:
#   - "matrix": 5x3 keypad matrix — cols on pins 3,2,1 (10k pull-ups), rows on 8,9,10,11,0
#   - "direct": 15 switches wired 1:1 to pins 0..15 (each needing an external 10k pull-up)
KEYPAD_MODE = "matrix"
KEYPAD_ACTIVE_LOW = True       # True = column pull-up to 3.3V, active row pulled LOW
AW9523_I2C_ADDR = DEFAULT_ADDR  # 0x58 (or 0x59..0x5B if AD0/AD1 jumpers soldered)

# Authentic Nokia 3310 LCD palettes (R, G, B)
PALETTE_BACKLIT = {
    "bezel": (108, 146, 34),
    "frame": (32, 50, 18),
    "bg": (146, 192, 48),       # Classic Nokia 3310 EL lime-green glow
    "fg": (22, 38, 16),         # Crisp dark STN liquid-crystal ink
}

PALETTE_DIM = {
    "bezel": (96, 114, 86),
    "frame": (42, 54, 38),
    "bg": (124, 144, 112),      # Reflective olive LCD when backlight times out
    "fg": (36, 48, 32),
}

# Pause the system-wide AW9523 -> Tufty button bridge while Nokia 3310 owns the keypad
badge._nokia_app_active = True

# Switch Tufty 2350 into native 320x240 high-resolution mode
badge.mode(HIRES)

# Load persisted user settings (high score, carrier logo, backlight, LCD grid)
_saved_state = {
    "high_score": 0,
    "carrier_idx": 0,
    "backlight_mode": "Auto",
    "lcd_grid": False,
    "snake_level": 5,
    "snake_wrap": True,
}
try:
    State.load("tuftia_3310", _saved_state)
except Exception:
    pass


def _rtc_hms():
    """Read real time from Tufty's built-in RTC (year, month, day, h, m, s, dow)."""
    try:
        dt = rtc.datetime()
        return dt[3], dt[4], dt[5]
    except Exception:
        try:
            lt = time.localtime()
            return lt[3], lt[4], lt[5]
        except Exception:
            s = badge.ticks // 1000
            return (s // 3600) % 24, (s // 60) % 60, s % 60


def _read_battery_bars():
    """Convert Tufty battery percentage (0..100) into authentic 1..4 Nokia bars."""
    try:
        pct = badge.battery_level()
        if pct >= 75:
            return 4
        if pct >= 50:
            return 3
        if pct >= 25:
            return 2
        return 1
    except Exception:
        return 4


def _init_aw9523_keypad():
    """Initialize Adafruit AW9523 on Tufty's Qw/ST I2C bus if connected."""
    try:
        from machine import I2C, Pin

        try:
            i2c = I2C()
        except Exception:
            i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)

        devices = i2c.scan()
        if AW9523_I2C_ADDR not in devices:
            return None

        expander = AW9523(i2c, address=AW9523_I2C_ADDR)
        return AW9523Keypad(
            expander,
            mode=KEYPAD_MODE,
            active_low=KEYPAD_ACTIVE_LOW,
        )
    except Exception:
        return None


_exit_requested = False


def _enter_deep_sleep():
    """Save state, power down display/LEDs, and enter RP2350 deep sleep."""
    on_exit()

    # Put AW9523 pins back to high-impedance input state to minimize leakage
    if _keypad is not None:
        try:
            _keypad.expander.set_directions(0xFFFF)
        except Exception:
            pass

    # Turn off screen backlight and case LEDs cleanly
    try:
        badgeware.set_brightness(0)
    except Exception:
        pass
    try:
        badge.caselights(0)
    except Exception:
        pass

    time.sleep(0.05)

    # Enter RP2350 powman deep sleep (wakes on Tufty physical buttons / reset / USB)
    try:
        import powman
        powman.sleep()
    except Exception:
        try:
            badge.sleep()
        except Exception:
            pass


def _request_exit_to_tufty():
    global _exit_requested
    _exit_requested = True


def _enter_disk_mode():
    """Save state and reboot Tufty 2350 straight into USB Mass Storage (Disk Mode)."""
    on_exit()
    time.sleep(0.1)
    try:
        import powman
        powman.reset_into_msc()
    except Exception:
        pass


# Initialize Nokia 3310 UI + optional AW9523 keypad
_keypad = _init_aw9523_keypad()
_ui = Nokia3310UI(
    now_ms=badge.ticks,
    time_provider=_rtc_hms,
    on_sleep=_enter_deep_sleep,
    on_exit_app=_request_exit_to_tufty,
    on_disk_mode=_enter_disk_mode,
)
_ui.snake.high_score = _saved_state["high_score"]
_ui.carrier_idx = _saved_state["carrier_idx"]
_ui.backlight_mode = _saved_state["backlight_mode"]
_ui.lcd_grid = _saved_state["lcd_grid"]
_ui.snake.level = _saved_state["snake_level"]
_ui.snake.wrap = _saved_state["snake_wrap"]
_ui.battery_bars = _read_battery_bars()

# Pre-create pens & offscreen 320x240 LCD image cache (zero flicker, fast blits!)
_PENS = {
    True: {k: color.rgb(*v) for k, v in PALETTE_BACKLIT.items()},
    False: {k: color.rgb(*v) for k, v in PALETTE_DIM.items()},
}

_SW = screen.width
_SH = screen.height
_SX = 3 if _SW >= LCD_W * 3 else 1
_SY = 4 if _SH >= LCD_H * 4 else (3 if _SH >= LCD_H * 3 else 2)
_OX = (_SW - LCD_W * _SX) // 2
_OY = (_SH - LCD_H * _SY) // 2
_LCD_W_PX = LCD_W * _SX
_LCD_H_PX = LCD_H * _SY

_canvas = image(_SW, _SH)
_last_backlight = None
_rendered_once = False
_last_batt_check_ms = badge.ticks


def _paint_canvas():
    fb = _ui.fb
    pens = _PENS[_ui.backlight_on]

    # Outer reflective glass bezel
    _canvas.pen = pens["bezel"]
    _canvas.clear()

    # Inset dark frame around the 84x48 active pixel matrix
    pad = 5
    _canvas.pen = pens["frame"]
    _canvas.rectangle(rect(_OX - pad - 2, _OY - pad - 2, _LCD_W_PX + (pad + 2) * 2, _LCD_H_PX + (pad + 2) * 2))

    # Active LCD background
    _canvas.pen = pens["bg"]
    _canvas.rectangle(rect(_OX - pad, _OY - pad, _LCD_W_PX + pad * 2, _LCD_H_PX + pad * 2))

    # Dark liquid-crystal pixels
    _canvas.pen = pens["fg"]
    if _ui.lcd_grid and _SX >= 3 and _SY >= 3:
        buf = fb.buf
        cw = _SX - 1
        ch = _SY - 1
        for y in range(LCD_H):
            row_off = y * LCD_W
            py = _OY + y * _SY
            for x in range(LCD_W):
                if buf[row_off + x]:
                    _canvas.rectangle(rect(_OX + x * _SX, py, cw, ch))
    else:
        for x, y, run_w in fb.iter_h_runs():
            _canvas.rectangle(rect(_OX + x * _SX, _OY + y * _SY, run_w * _SX, _SY))


def _poll_tufty_buttons():
    keys = []
    if badge.pressed(BUTTON_UP):
        keys.append("UP")
    if badge.pressed(BUTTON_DOWN):
        keys.append("DOWN")
    if badge.pressed(BUTTON_A):
        keys.append("C")
    if badge.pressed(BUTTON_B):
        keys.append("NAVI")
    if badge.pressed(BUTTON_C):
        keys.append("*")
    return keys


def update():
    global _last_backlight, _rendered_once, _last_batt_check_ms
    now = badge.ticks

    if _exit_requested:
        on_exit()
        return "EXIT"

    # Refresh real battery bars every 10 seconds
    if now - _last_batt_check_ms >= 10000:
        _last_batt_check_ms = now
        new_bars = _read_battery_bars()
        if new_bars != _ui.battery_bars:
            _ui.battery_bars = new_bars
            _ui._needs_render = True

    # Poll Tufty onboard buttons
    for k in _poll_tufty_buttons():
        _ui.handle_key(k, now)

    # Poll external Adafruit AW9523 MX switches (when connected)
    if _keypad is not None:
        try:
            for k in _keypad.poll(now):
                _ui.handle_key(k, now)
        except Exception:
            pass

    dirty = _ui.update(now)
    if (not _rendered_once) or dirty or _last_backlight != _ui.backlight_on or _ui.fb.dirty:
        _ui.render(now)
        _paint_canvas()
        _ui.fb.dirty = False
        _last_backlight = _ui.backlight_on
        _rendered_once = True

    screen.blit(_canvas, vec2(0, 0))
    return None


def on_exit():
    badge._nokia_app_active = False
    try:
        _saved_state["high_score"] = _ui.snake.high_score
        _saved_state["carrier_idx"] = _ui.carrier_idx
        _saved_state["backlight_mode"] = _ui.backlight_mode
        _saved_state["lcd_grid"] = _ui.lcd_grid
        _saved_state["snake_level"] = _ui.snake.level
        _saved_state["snake_wrap"] = _ui.snake.wrap
        State.save("tuftia_3310", _saved_state)
    except Exception:
        pass


run(update)
