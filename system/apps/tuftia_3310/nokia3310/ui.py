"""Authentic Nokia 3310 UI state machine for 84x48 monochrome LCD.

Pure Python / MicroPython compatible. Drive it by calling:
  ui.handle_key(key, now_ms)
  ui.update(now_ms)
  ui.render()  # renders into ui.fb (84x48 FrameBuffer)
"""

from .assets import (
    ICON_ANTENNA,
    ICON_BATTERY,
    ICON_BOOT_HANDS,
    ICON_CALLING,
    ICON_LOCK,
    ICON_SMS_SMALL,
    MENU_ICONS,
)
from .framebuffer import FrameBuffer
from .snake import SnakeGame

# Classic Nokia 3310 multi-tap key table
MULTITAP_MAP = {
    "1": ".,?!'\"1-()@/:_",
    "2": "abc2",
    "3": "def3",
    "4": "ghi4",
    "5": "jkl5",
    "6": "mno6",
    "7": "pqrs7",
    "8": "tuv8",
    "9": "wxyz9",
    "0": " 0",
    "*": "*+-=<>#%",
}

CARRIERS = (
    "TUFTIA 3310",
    "ORANGE",
    "VODAFONE",
    "O2 - UK",
    "BT CELLNET",
    "T-MOBILE",
)

RINGTONES = (
    "Tuftia Tune",
    "Espionage",
    "Kick",
    "Groovy blue",
    "Low",
    "Bee",
    "Ring ring",
)

MAIN_MENU_ITEMS = (
    ("Phone book", "phonebook"),
    ("Messages", "messages"),
    ("Call register", "calls"),
    ("Tones", "tones"),
    ("Settings", "settings"),
    ("Games", "games"),
    ("Clock", "clock"),
    ("Calculator", "calculator"),
)


class Nokia3310UI:
    """Complete Nokia 3310 user interface controller."""

    def __init__(self, now_ms=0, time_provider=None, on_beep=None, on_sleep=None, on_exit_app=None, on_disk_mode=None):
        self.fb = FrameBuffer()
        self.time_provider = time_provider  # callable() -> (hour, minute, second)
        self.on_beep = on_beep  # optional callable(freq_hz, duration_ms)
        self.on_sleep = on_sleep  # optional callable() to enter hardware deep sleep
        self.on_exit_app = on_exit_app  # optional callable() to exit to Tufty launcher
        self.on_disk_mode = on_disk_mode  # optional callable() to reboot into USB Disk Mode
        self._sleep_trigger_ms = None
        self._sleep_invoked = False
        self._disk_trigger_ms = None
        self._disk_invoked = False

        # Hardware / visual settings
        self.backlight_mode = "Auto"  # "Auto", "Always on", "Off"
        self.backlight_timeout_ms = 15000
        self.last_input_ms = now_ms
        self.lcd_grid = False

        # Simulated phone state
        self.carrier_idx = 0
        self.signal_bars = 4  # 0..4
        self.battery_bars = 4  # 0..4
        self.locked = False
        self.unlock_prompt_until = 0
        self.lock_combo_until = 0
        self.ringtone_idx = 0

        # Data
        self.contacts = [
            ("Home", "01234567890"),
            ("Mum", "07700900123"),
            ("Alex", "07700900456"),
            ("Pizza Place", "08005553310"),
            ("Voicemail", "901"),
        ]
        self.inbox = [
            ("Alex", "Meet at 8? Bring the 3310!", True),
            ("Mum", "Dont forget your jacket x", False),
            ("TUFTIA", "Welcome to Tuftia 3310!", False),
        ]
        self.call_log = [
            ("Dialled", "Alex"),
            ("Received", "Mum"),
            ("Missed", "Home"),
        ]

        # Navigation state
        self.state = "BOOT"
        self.boot_start_ms = now_ms
        self.menu_idx = 0
        self.sub_idx = 0
        self.sub_section = ""
        self.detail_scroll = 0
        self.selected_msg_idx = 0

        # Dialer / Call state
        self.dial_buffer = ""
        self.call_target = ""
        self.call_start_ms = 0
        self.call_connected = False

        # SMS Composer state (multi-tap)
        self.sms_text = ""
        self.sms_case = "Abc"  # "Abc", "ABC", "abc"
        self.tap_key = None
        self.tap_idx = 0
        self.tap_last_ms = 0

        # Snake II
        self.snake = SnakeGame(level=5, wrap=True)

        # Clock / Stopwatch
        self.sw_running = False
        self.sw_elapsed_ms = 0
        self.sw_start_ms = 0

        # Calculator
        self.calc_display = "0"
        self.calc_acc = None
        self.calc_op = None
        self.calc_new_entry = True
        self._calc_ops = ("+", "-", "*", "/")

        # Modal toast / info overlay
        self.toast_lines = None
        self.toast_until_ms = 0
        self.toast_next_state = None

        # Animation tick cache
        self._last_anim_phase = -1
        self._needs_render = True

    @property
    def backlight_on(self):
        if self.state == "SLEEPING" and self._sleep_invoked:
            return False
        if self.backlight_mode == "Always on":
            return True
        if self.backlight_mode == "Off":
            return False
        return (self._now_ms_cached - self.last_input_ms) < self.backlight_timeout_ms

    _now_ms_cached = 0

    def _beep(self, freq=1800, dur=25):
        if self.on_beep:
            try:
                self.on_beep(freq, dur)
            except Exception:
                pass

    def _get_hms(self, now_ms):
        if self.time_provider:
            try:
                return self.time_provider()
            except Exception:
                pass
        secs = (now_ms // 1000) + (12 * 3600 + 34 * 60)
        return (secs // 3600) % 24, (secs // 60) % 60, secs % 60

    def _has_unread_sms(self):
        for _, _, unread in self.inbox:
            if unread:
                return True
        return False

    def show_toast(self, lines, now_ms, duration_ms=1600, next_state=None):
        if isinstance(lines, str):
            lines = (lines,)
        self.toast_lines = tuple(lines)
        self.toast_until_ms = now_ms + duration_ms
        self.toast_next_state = next_state
        self._needs_render = True

    def _commit_multitap(self):
        self.tap_key = None
        self.tap_idx = 0

    def handle_key(self, key, now_ms):
        """Handle a pressed Nokia key ('0'-'9', '*', '#', 'NAVI', 'C', 'UP', 'DOWN')."""
        self._now_ms_cached = now_ms
        self.last_input_ms = now_ms
        self._needs_render = True
        self._beep(1900, 18)

        # Dismiss boot early on any key
        if self.state == "BOOT":
            self.state = "IDLE"
            return

        # In simulator (no hardware deep sleep), any key wakes from SLEEPING
        if self.state == "SLEEPING":
            if self._sleep_invoked:
                self._sleep_trigger_ms = None
                self._sleep_invoked = False
                self.state = "IDLE"
            return

        # Dismiss active toast on NAVI or C
        if self.toast_lines is not None:
            if key in ("NAVI", "C"):
                nxt = self.toast_next_state
                self.toast_lines = None
                self.toast_next_state = None
                if nxt:
                    self.state = nxt
            return

        # Keyguard handling on IDLE
        if self.state == "IDLE" and self.locked:
            if key == "NAVI":
                self.unlock_prompt_until = now_ms + 2500
            elif key == "*" and now_ms <= self.unlock_prompt_until:
                self.locked = False
                self.unlock_prompt_until = 0
                self.show_toast(("Keypad", "unlocked"), now_ms, 1200)
            else:
                self.show_toast(("Press Unlock", "then *"), now_ms, 1300)
            return

        # Dispatch by screen state
        if self.state == "IDLE":
            self._key_idle(key, now_ms)
        elif self.state == "DIALER":
            self._key_dialer(key, now_ms)
        elif self.state == "CALLING":
            self._key_calling(key, now_ms)
        elif self.state == "MAIN_MENU":
            self._key_main_menu(key, now_ms)
        elif self.state == "SUB_LIST":
            self._key_sub_list(key, now_ms)
        elif self.state == "SMS_READ":
            self._key_sms_read(key, now_ms)
        elif self.state == "SMS_WRITE":
            self._key_sms_write(key, now_ms)
        elif self.state == "SNAKE":
            if not self.snake.handle_key(key, now_ms):
                self.state = "SUB_LIST"
        elif self.state == "CLOCK":
            self._key_clock(key, now_ms)
        elif self.state == "CALC":
            self._key_calc(key, now_ms)
        elif self.state == "INFO":
            if key in ("C", "NAVI"):
                self.state = "IDLE"

    def _key_idle(self, key, now_ms):
        if key == "NAVI":
            self.state = "MAIN_MENU"
            self.lock_combo_until = now_ms + 1200
        elif key in ("UP", "DOWN"):
            self._open_sub("phonebook")
        elif key in "0123456789*#":
            self.dial_buffer = key
            self.state = "DIALER"

    def _key_dialer(self, key, now_ms):
        if key == "C":
            self.dial_buffer = self.dial_buffer[:-1]
            if not self.dial_buffer:
                self.state = "IDLE"
        elif key == "NAVI":
            if self.dial_buffer:
                self._start_call(self.dial_buffer, now_ms)
        elif key in "0123456789*#":
            if len(self.dial_buffer) < 20:
                self.dial_buffer += key
            # Classic Nokia 3310 secret service codes!
            if self.dial_buffer == "*#0000#":
                self.dial_buffer = ""
                self.info_title = "V 06.33"
                self.info_lines = ("28-11-03", "NHM-5", "(c) NMP.")
                self.state = "INFO"
            elif self.dial_buffer == "*#06#":
                self.dial_buffer = ""
                self.info_title = "Serial no."
                self.info_lines = ("35012345", "6789012", "Tuftia 3310")
                self.state = "INFO"
            elif self.dial_buffer == "*#872#":
                # *#USB# secret code -> reboot into Tufty USB Disk Mode
                self.dial_buffer = ""
                self._trigger_disk_mode(now_ms)

    def _trigger_disk_mode(self, now_ms):
        if self.on_disk_mode:
            self.show_toast(("USB Disk", "mode..."), now_ms, 2000)
            self._disk_trigger_ms = now_ms + 350
            self._disk_invoked = False
        else:
            self.show_toast(("Tufty only", ""), now_ms, 1200)

    def _start_call(self, target, now_ms):
        # Match contact name if known
        label = target
        for name, num in self.contacts:
            if num == target or name == target:
                label = name
                break
        self.call_target = label
        self.call_start_ms = now_ms
        self.call_connected = False
        self.call_log.insert(0, ("Dialled", label))
        if len(self.call_log) > 10:
            self.call_log.pop()
        self.dial_buffer = ""
        self.state = "CALLING"

    def _key_calling(self, key, now_ms):
        if key in ("C", "NAVI"):
            self.show_toast(("Call ended", self.call_target[:12]), now_ms, 1400, next_state="IDLE")
            self.state = "IDLE"

    def _key_main_menu(self, key, now_ms):
        # Classic Nokia Menu + * keypad lock combo!
        if key == "*" and now_ms <= self.lock_combo_until:
            self.locked = True
            self.state = "IDLE"
            self.show_toast(("Keypad", "locked"), now_ms, 1400)
            return

        if key == "C":
            self.state = "IDLE"
        elif key == "UP":
            self.menu_idx = (self.menu_idx - 1) % len(MAIN_MENU_ITEMS)
        elif key == "DOWN":
            self.menu_idx = (self.menu_idx + 1) % len(MAIN_MENU_ITEMS)
        elif key == "NAVI":
            self._activate_main_menu(self.menu_idx, now_ms)
        elif key in "12345678":
            idx = int(key) - 1
            if idx < len(MAIN_MENU_ITEMS):
                self.menu_idx = idx
                self._activate_main_menu(idx, now_ms)

    def _activate_main_menu(self, idx, now_ms):
        _, section = MAIN_MENU_ITEMS[idx]
        if section == "clock":
            self.state = "CLOCK"
        elif section == "calculator":
            self.state = "CALC"
        else:
            self._open_sub(section)

    def _open_sub(self, section):
        self.sub_section = section
        self.sub_idx = 0
        self.state = "SUB_LIST"

    def _get_sub_items(self):
        sec = self.sub_section
        if sec == "phonebook":
            return ["%s" % name for name, _ in self.contacts]
        if sec == "messages":
            unread_cnt = sum(1 for _, _, u in self.inbox if u)
            inbox_lbl = "Inbox (%d)" % unread_cnt if unread_cnt else "Inbox"
            return ["Write message", inbox_lbl]
        if sec == "inbox":
            return [
                ("%s%s" % ("*" if u else " ", sender))
                for sender, _, u in self.inbox
            ]
        if sec == "calls":
            return ["%s:%s" % (kind[0], who) for kind, who in self.call_log]
        if sec == "tones":
            return [
                ("%s%s" % (">" if i == self.ringtone_idx else " ", name))
                for i, name in enumerate(RINGTONES)
            ]
        if sec == "settings":
            return [
                "Light:%s" % self.backlight_mode[:6],
                "Net:%s" % CARRIERS[self.carrier_idx].split(" ")[0][:8],
                "Grid:%s" % ("On" if self.lcd_grid else "Off"),
                "Lock keypad",
                "Deep sleep",
                "Exit to Tufty",
                "USB Disk mode",
                "About 3310",
            ]
        if sec == "games":
            return [
                "Snake II",
                "Maze:%s" % ("Wrap" if self.snake.wrap else "Box"),
                "Level: %d" % self.snake.level,
                "Top: %d" % self.snake.high_score,
            ]
        return []

    def _get_sub_index_label(self):
        base = {
            "phonebook": "1",
            "messages": "2",
            "inbox": "2-2",
            "calls": "3",
            "tones": "4",
            "settings": "5",
            "games": "6",
        }.get(self.sub_section, "")
        if not base:
            return ""
        return "%s-%d" % (base, self.sub_idx + 1)

    def _key_sub_list(self, key, now_ms):
        items = self._get_sub_items()
        if key == "C":
            if self.sub_section == "inbox":
                self._open_sub("messages")
            else:
                self.state = "MAIN_MENU"
            return
        if not items:
            return
        if key == "UP":
            self.sub_idx = (self.sub_idx - 1) % len(items)
        elif key == "DOWN":
            self.sub_idx = (self.sub_idx + 1) % len(items)
        elif key == "NAVI":
            self._activate_sub_item(now_ms)
        elif key in "123456789":
            idx = int(key) - 1
            if idx < len(items):
                self.sub_idx = idx
                self._activate_sub_item(now_ms)

    def _activate_sub_item(self, now_ms):
        sec = self.sub_section
        idx = self.sub_idx

        if sec == "phonebook":
            name, num = self.contacts[idx]
            self._start_call(num, now_ms)
        elif sec == "messages":
            if idx == 0:
                self.sms_text = ""
                self._commit_multitap()
                self.state = "SMS_WRITE"
            else:
                self._open_sub("inbox")
        elif sec == "inbox":
            sender, body, _ = self.inbox[idx]
            self.inbox[idx] = (sender, body, False)
            self.selected_msg_idx = idx
            self.detail_scroll = 0
            self.state = "SMS_READ"
        elif sec == "calls":
            _, who = self.call_log[idx]
            self._start_call(who, now_ms)
        elif sec == "tones":
            self.ringtone_idx = idx
            self._beep(2637, 60)
            self.show_toast((RINGTONES[idx][:12], "selected"), now_ms, 1100)
        elif sec == "settings":
            if idx == 0:
                modes = ("Auto", "Always on", "Off")
                self.backlight_mode = modes[(modes.index(self.backlight_mode) + 1) % 3]
            elif idx == 1:
                self.carrier_idx = (self.carrier_idx + 1) % len(CARRIERS)
            elif idx == 2:
                self.lcd_grid = not self.lcd_grid
            elif idx == 3:
                self.locked = True
                self.state = "IDLE"
                self.show_toast(("Keypad", "locked"), now_ms, 1300)
            elif idx == 4:
                self.state = "SLEEPING"
                self._sleep_trigger_ms = now_ms + 700
                self._sleep_invoked = False
            elif idx == 5:
                if self.on_exit_app:
                    self.on_exit_app()
                else:
                    self.show_toast(("Tufty only", ""), now_ms, 1200)
            elif idx == 6:
                self._trigger_disk_mode(now_ms)
            elif idx == 7:
                self.info_title = "Tuftia 3310"
                self.info_lines = ("Tufty 2350", "84x48 LCD", "AW9523 MX")
                self.state = "INFO"
        elif sec == "games":
            if idx == 0:
                self.snake.reset(now_ms)
                self.state = "SNAKE"
            elif idx == 1:
                self.snake.wrap = not self.snake.wrap
            elif idx == 2:
                self.snake.level = (self.snake.level % 9) + 1
            elif idx == 3:
                self.show_toast(("High score", str(self.snake.high_score)), now_ms, 1400)

    def _key_sms_read(self, key, now_ms):
        if key == "C":
            self._open_sub("inbox")
        elif key == "UP":
            self.detail_scroll = max(0, self.detail_scroll - 1)
        elif key == "DOWN":
            _, body, _ = self.inbox[self.selected_msg_idx]
            max_scroll = max(0, len(self._wrap_text(body, 13)) - 3)
            self.detail_scroll = 0 if self.detail_scroll >= max_scroll else self.detail_scroll + 1
        elif key == "NAVI":
            self.sms_text = ""
            self._commit_multitap()
            self.state = "SMS_WRITE"

    def _key_sms_write(self, key, now_ms):
        if key == "C":
            self._commit_multitap()
            if self.sms_text:
                self.sms_text = self.sms_text[:-1]
            else:
                self._open_sub("messages")
            return

        if key == "NAVI":
            self._commit_multitap()
            if self.sms_text.strip():
                self.inbox.insert(0, ("Me (Sent)", self.sms_text, False))
                self.show_toast(("Message", "sent!"), now_ms, 1400, next_state="SUB_LIST")
                self.sub_section = "messages"
                self.sub_idx = 0
            else:
                self._open_sub("messages")
            return

        if key == "#":
            self._commit_multitap()
            cases = ("Abc", "ABC", "abc")
            self.sms_case = cases[(cases.index(self.sms_case) + 1) % 3]
            return

        if key in ("UP", "DOWN"):
            self._commit_multitap()
            return

        if key in MULTITAP_MAP:
            chars = MULTITAP_MAP[key]
            if self.tap_key == key and (now_ms - self.tap_last_ms) < 900 and self.sms_text:
                self.tap_idx = (self.tap_idx + 1) % len(chars)
                ch = self._apply_sms_case(chars[self.tap_idx], len(self.sms_text) - 1)
                self.sms_text = self.sms_text[:-1] + ch
            else:
                if len(self.sms_text) < 160:
                    self.tap_key = key
                    self.tap_idx = 0
                    ch = self._apply_sms_case(chars[0], len(self.sms_text))
                    self.sms_text += ch
            self.tap_last_ms = now_ms

    def _apply_sms_case(self, ch, pos):
        if self.sms_case == "ABC":
            return ch.upper()
        if self.sms_case == "Abc" and (pos == 0 or (pos >= 2 and self.sms_text[pos - 2:pos] == ". ")):
            return ch.upper()
        return ch.lower()

    def _key_clock(self, key, now_ms):
        if key == "C":
            if self.sw_elapsed_ms > 0 and not self.sw_running:
                self.sw_elapsed_ms = 0
            else:
                self.state = "MAIN_MENU"
        elif key == "NAVI":
            if self.sw_running:
                self.sw_elapsed_ms += now_ms - self.sw_start_ms
                self.sw_running = False
            else:
                self.sw_start_ms = now_ms
                self.sw_running = True

    def _key_calc(self, key, now_ms):
        if key == "C":
            if self.calc_display != "0" or self.calc_acc is not None:
                self.calc_display = "0"
                self.calc_acc = None
                self.calc_op = None
                self.calc_new_entry = True
            else:
                self.state = "MAIN_MENU"
            return

        if key in "0123456789":
            if self.calc_new_entry or self.calc_display == "0":
                self.calc_display = key
                self.calc_new_entry = False
            elif len(self.calc_display) < 9:
                self.calc_display += key
        elif key == "#":
            if self.calc_new_entry:
                self.calc_display = "0."
                self.calc_new_entry = False
            elif "." not in self.calc_display and len(self.calc_display) < 9:
                self.calc_display += "."
        elif key in ("*", "UP", "DOWN"):
            try:
                val = float(self.calc_display)
            except ValueError:
                val = 0.0
            if self.calc_acc is None or not self.calc_new_entry:
                if self.calc_acc is not None and self.calc_op is not None and not self.calc_new_entry:
                    val = self._eval_calc(self.calc_acc, self.calc_op, val)
                    self.calc_display = self._fmt_calc(val)
                self.calc_acc = val
                self.calc_op = "+"
                self.calc_new_entry = True
            else:
                step = -1 if key == "UP" else 1
                idx = (self._calc_ops.index(self.calc_op) + step) % 4
                self.calc_op = self._calc_ops[idx]
        elif key == "NAVI":
            if self.calc_acc is not None and self.calc_op is not None:
                try:
                    val = float(self.calc_display)
                except ValueError:
                    val = 0.0
                res = self._eval_calc(self.calc_acc, self.calc_op, val)
                self.calc_display = self._fmt_calc(res)
                self.calc_acc = None
                self.calc_op = None
                self.calc_new_entry = True

    def _eval_calc(self, a, op, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return 0.0 if b == 0 else a / b
        return b

    def _fmt_calc(self, val):
        if abs(val - int(val)) < 1e-9:
            s = str(int(val))
        else:
            s = ("%.4f" % val).rstrip("0").rstrip(".")
        return s[:9]

    def update(self, now_ms):
        """Advance timers, animations, and active games. Returns True if display needs redraw."""
        prev_bl = self.backlight_on
        self._now_ms_cached = now_ms
        if self.backlight_on != prev_bl:
            self._needs_render = True

        # Boot screen auto-finish after 1.8s
        if self.state == "BOOT" and (now_ms - self.boot_start_ms) >= 1800:
            self.state = "IDLE"
            self._needs_render = True

        # Trigger hardware deep sleep after brief "Good bye!" splash
        if self.state == "SLEEPING" and not self._sleep_invoked:
            if self._sleep_trigger_ms is not None and now_ms >= self._sleep_trigger_ms:
                self._sleep_invoked = True
                self._needs_render = True
                if self.on_sleep:
                    self.on_sleep()

        # Trigger hardware USB Disk Mode after brief toast renders
        if self._disk_trigger_ms is not None and not self._disk_invoked:
            if now_ms >= self._disk_trigger_ms:
                self._disk_invoked = True
                if self.on_disk_mode:
                    self.on_disk_mode()

        # Toast expiration
        if self.toast_lines is not None and now_ms >= self.toast_until_ms:
            nxt = self.toast_next_state
            self.toast_lines = None
            self.toast_next_state = None
            if nxt:
                self.state = nxt
            self._needs_render = True

        # Calling screen connects after 2.2s
        if self.state == "CALLING":
            if not self.call_connected and (now_ms - self.call_start_ms) >= 2200:
                self.call_connected = True
                self._needs_render = True

        # Multi-tap timeout commit
        if self.state == "SMS_WRITE" and self.tap_key is not None:
            if (now_ms - self.tap_last_ms) >= 900:
                self._commit_multitap()
                self._needs_render = True

        # Active Snake update
        if self.state == "SNAKE":
            if self.snake.update(now_ms):
                self._needs_render = True

        # Periodic animation heartbeat (500ms phase for icons, clock, blinking cursor)
        anim_phase = now_ms // 500
        if anim_phase != self._last_anim_phase:
            self._last_anim_phase = anim_phase
            if self.state in ("BOOT", "IDLE", "MAIN_MENU", "CALLING", "SMS_WRITE", "CLOCK", "SNAKE"):
                self._needs_render = True

        # Stopwatch fast refresh
        if self.state == "CLOCK" and self.sw_running:
            self._needs_render = True

        return self._needs_render

    def render(self, now_ms=None):
        """Render the current Nokia 3310 screen into self.fb."""
        if now_ms is None:
            now_ms = self._now_ms_cached
        fb = self.fb

        if self.state == "BOOT":
            self._render_boot(fb, now_ms)
        elif self.state == "IDLE":
            self._render_idle(fb, now_ms)
        elif self.state == "DIALER":
            self._render_dialer(fb)
        elif self.state == "CALLING":
            self._render_calling(fb, now_ms)
        elif self.state == "MAIN_MENU":
            self._render_main_menu(fb, now_ms)
        elif self.state == "SUB_LIST":
            self._render_sub_list(fb)
        elif self.state == "SMS_READ":
            self._render_sms_read(fb)
        elif self.state == "SMS_WRITE":
            self._render_sms_write(fb, now_ms)
        elif self.state == "SNAKE":
            self.snake.render(fb, now_ms)
        elif self.state == "CLOCK":
            self._render_clock(fb, now_ms)
        elif self.state == "CALC":
            self._render_calc(fb)
        elif self.state == "INFO":
            self._render_info(fb)
        elif self.state == "SLEEPING":
            self._render_sleeping(fb)

        if self.toast_lines is not None:
            self._render_toast(fb)

        self._needs_render = False
        return fb

    # --- Screen Renderers ---

    def _render_boot(self, fb, now_ms):
        fb.clear(0)
        frame = (now_ms // 450) & 1
        fb.draw_sprite(31, 6, ICON_BOOT_HANDS[frame], 1)
        fb.text_centered("TUFTIA", 23, 1, bold=True)
        fb.text_small_centered("CONNECTING PEOPLE", 35, 1)

    def _draw_side_bars(self, fb):
        """Authentic Nokia 3310 left signal meter and right battery meter."""
        # Left antenna + 4 tapered signal bars (wider at top)
        fb.draw_sprite(1, 1, ICON_ANTENNA, 1)
        bar_specs = ((8, 5), (15, 4), (22, 3), (29, 2))  # (y, width) from bar 4 down to bar 1
        for idx, (by, bw) in enumerate(bar_specs):
            level = 4 - idx
            if self.signal_bars >= level:
                fb.fill_rect(1, by, bw, 5, 1)

        # Right battery icon + 4 tapered battery bars (right-aligned)
        fb.draw_sprite(78, 1, ICON_BATTERY, 1)
        for idx, (by, bw) in enumerate(bar_specs):
            level = 4 - idx
            if self.battery_bars >= level:
                fb.fill_rect(83 - bw, by, bw, 5, 1)

    def _render_idle(self, fb, now_ms):
        fb.clear(0)
        self._draw_side_bars(fb)

        # Top-right digital clock just left of battery icon
        hh, mm, _ = self._get_hms(now_ms)
        fb.text_small_right("%02d:%02d" % (hh, mm), 75, 1, 1)

        # Status icons (lock / unread SMS) along top-left next to antenna
        icon_x = 9
        if self.locked:
            fb.draw_sprite(icon_x, 1, ICON_LOCK, 1)
            icon_x += 9
        if self._has_unread_sms():
            fb.draw_sprite(icon_x, 1, ICON_SMS_SMALL, 1)

        # Operator logo centered (fall back to regular weight if bold would touch side bars)
        carrier = CARRIERS[self.carrier_idx]
        use_bold = fb.measure_text(carrier, bold=True) <= 66
        fb.text_centered(carrier, 18, 1, bold=use_bold, x0=8, x1=76)

        # Soft-key prompt at bottom center
        soft_label = "Unlock" if self.locked else "Menu"
        if self.locked and now_ms <= self.unlock_prompt_until:
            fb.text_centered("Press *", 29, 1, bold=False, x0=8, x1=76)
        fb.text_centered(soft_label, 40, 1, bold=True)

    def _render_dialer(self, fb):
        fb.clear(0)
        # Top-right tiny hint
        fb.text_small_right("Dial", 82, 1, 1)
        # Render up to 2 lines of chunky big digits (right-aligned, 9 chars per line)
        num = self.dial_buffer
        if len(num) <= 9:
            fb.text_big_right(num, 82, 16, 1)
        else:
            top = num[:-9][-9:]
            bot = num[-9:]
            fb.text_big_right(top, 82, 8, 1)
            fb.text_big_right(bot, 82, 22, 1)
        fb.text_centered("Call", 40, 1, bold=True)

    def _render_calling(self, fb, now_ms):
        fb.clear(0)
        frame = (now_ms // 400) & 1
        fb.draw_sprite(34, 4, ICON_CALLING[frame], 1)
        if self.call_connected:
            elapsed = max(0, (now_ms - self.call_start_ms - 2200) // 1000)
            fb.text_centered("Connected", 16, 1, bold=False)
            fb.text_centered(self.call_target[:13], 25, 1, bold=True)
            fb.text_small("%02d:%02d" % (elapsed // 60, elapsed % 60), 33, 34, 1)
        else:
            fb.text_centered("Calling...", 18, 1, bold=False)
            fb.text_centered(self.call_target[:13], 28, 1, bold=True)
        fb.text_centered("End", 40, 1, bold=True)

    def _draw_scrollbar(self, fb, index, total):
        """Classic Nokia 3310 right-hand vertical scrollbar."""
        if total <= 1:
            return
        track_y = 8
        track_h = 30
        fb.vline(82, track_y, track_h, 1)
        thumb_h = max(4, track_h // total)
        thumb_y = track_y + ((track_h - thumb_h) * index) // (total - 1)
        fb.fill_rect(81, thumb_y, 3, thumb_h, 1)

    def _render_main_menu(self, fb, now_ms):
        fb.clear(0)
        title, icon_key = MAIN_MENU_ITEMS[self.menu_idx]

        # Menu number in top-right (classic 3310!)
        fb.text_small_right(str(self.menu_idx + 1), 83, 1, 1)

        # Bold menu title near top
        fb.text_centered(title, 3, 1, bold=True, x0=0, x1=78)

        # Animated monochrome pixel-art icon in center
        frames = MENU_ICONS[icon_key]
        frame = (now_ms // 500) % len(frames)
        fb.draw_sprite(27, 15, frames[frame], 1)

        # Right-hand scrollbar & bottom Select soft key
        self._draw_scrollbar(fb, self.menu_idx, len(MAIN_MENU_ITEMS))
        fb.text_centered("Select", 40, 1, bold=True)

    def _render_sub_list(self, fb):
        fb.clear(0)
        items = self._get_sub_items()
        fb.text_small_right(self._get_sub_index_label(), 83, 1, 1)

        # Show up to 3 visible rows (10px pitch each, y=8..37)
        visible = 3
        total = len(items)
        if total == 0:
            fb.text_centered("(Empty)", 18, 1)
        else:
            start = max(0, min(self.sub_idx - 1, total - visible))
            for row in range(min(visible, total)):
                i = start + row
                y = 8 + row * 10
                selected = (i == self.sub_idx)
                if selected:
                    fb.fill_rect(1, y, 78, 9, 1)
                    fb.text(items[i][:13], 3, y + 1, color=0, bold=False)
                else:
                    fb.text(items[i][:13], 3, y + 1, color=1, bold=False)

        self._draw_scrollbar(fb, self.sub_idx, total)
        soft = "Call" if self.sub_section == "phonebook" else "Select"
        fb.text_centered(soft, 40, 1, bold=True)

    def _wrap_text(self, text, max_chars=13):
        lines = []
        words = text.split(" ")
        cur = ""
        for word in words:
            while len(word) > max_chars:
                if cur:
                    lines.append(cur)
                    cur = ""
                lines.append(word[:max_chars])
                word = word[max_chars:]
            if not cur:
                cur = word
            elif len(cur) + 1 + len(word) <= max_chars:
                cur = cur + " " + word
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines or [""]

    def _render_sms_read(self, fb):
        fb.clear(0)
        sender, body, _ = self.inbox[self.selected_msg_idx]
        fb.fill_rect(0, 0, 84, 9, 1)
        fb.text(sender[:13], 2, 1, color=0, bold=False)

        lines = self._wrap_text(body, 13)
        max_scroll = max(0, len(lines) - 3)
        if self.detail_scroll > max_scroll:
            self.detail_scroll = max_scroll
        for row in range(3):
            li = self.detail_scroll + row
            if li < len(lines):
                fb.text(lines[li], 2, 11 + row * 9, color=1)

        fb.text_centered("Reply", 40, 1, bold=True)

    def _render_sms_write(self, fb, now_ms):
        fb.clear(0)
        # Header: case mode on left, remaining chars on right (classic 160/1!)
        fb.text_small(self.sms_case, 2, 1, 1)
        fb.text_small_right("%d/1" % (160 - len(self.sms_text)), 82, 1, 1)
        fb.hline(0, 7, 84, 1)

        lines = self._wrap_text(self.sms_text, 13)
        show = lines[-3:]
        for row, line in enumerate(show):
            fb.text(line, 2, 10 + row * 9, 1)

        # Blinking cursor
        if ((now_ms // 450) & 1) == 0:
            last_line = show[-1] if show else ""
            cx = 2 + fb.measure_text(last_line) + 1
            cy = 10 + (len(show) - 1) * 9
            if cx < 82:
                fb.vline(cx, cy, 7, 1)

        fb.text_centered("Send", 40, 1, bold=True)

    def _render_clock(self, fb, now_ms):
        fb.clear(0)
        hh, mm, ss = self._get_hms(now_ms)
        fb.text_small("Clock", 2, 1, 1)
        fb.text_small_right("7", 82, 1, 1)

        # Big HH:MM with blinking colon
        colon = ":" if ((now_ms // 500) & 1) == 0 else " "
        fb.text_big_centered("%02d%s%02d" % (hh, colon, mm), 9, 1)
        fb.text_small_right(":%02d" % ss, 80, 15, 1)

        # Stopwatch strip
        fb.hline(4, 24, 76, 1)
        total_ms = self.sw_elapsed_ms
        if self.sw_running:
            total_ms += now_ms - self.sw_start_ms
        sw_s = total_ms // 1000
        sw_d = (total_ms // 100) % 10
        fb.text_centered("SW %02d:%02d.%d" % (sw_s // 60, sw_s % 60, sw_d), 28, 1)
        fb.text_centered("Stop" if self.sw_running else "Start", 40, 1, bold=True)

    def _render_calc(self, fb):
        fb.clear(0)
        fb.text_small("Calc", 2, 1, 1)
        if self.calc_op:
            fb.text_small_right("OP:%s" % self.calc_op, 82, 1, 1)
        else:
            fb.text_small_right("8", 82, 1, 1)

        fb.rect(2, 9, 80, 17, 1)
        fb.text_big_right(self.calc_display[:9], 79, 12, 1)
        fb.text_small("*:Op #:.", 2, 30, 1)
        fb.text_centered("=", 40, 1, bold=True)

    def _render_info(self, fb):
        fb.clear(0)
        fb.text_centered(self.info_title, 4, 1, bold=True)
        fb.hline(6, 13, 72, 1)
        for idx, line in enumerate(self.info_lines[:3]):
            fb.text_centered(line, 16 + idx * 8, 1, bold=False)
        fb.text_centered("OK", 40, 1, bold=True)

    def _render_sleeping(self, fb):
        fb.clear(0)
        if self._sleep_invoked:
            fb.text_centered("Sleeping...", 16, 1, bold=True)
            fb.text_small_centered("PRESS KEY TO WAKE", 30, 1)
        else:
            fb.text_centered("TUFTIA", 12, 1, bold=True)
            fb.text_centered("Good bye!", 25, 1, bold=False)

    def _render_toast(self, fb):
        lines = self.toast_lines
        h = 10 + len(lines) * 9
        y0 = (48 - h) // 2
        fb.fill_rect(6, y0, 72, h, 0)
        fb.rect(6, y0, 72, h, 1)
        # Classic Nokia 1px drop shadow
        fb.hline(7, y0 + h, 72, 1)
        fb.vline(78, y0 + 1, h, 1)
        for i, line in enumerate(lines):
            fb.text_centered(line[:12], y0 + 5 + i * 9, 1, bold=(i == 0), x0=7, x1=77)
