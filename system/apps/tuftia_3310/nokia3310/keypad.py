"""Nokia 3310 MX-switch keypad scanner & debouncer for Adafruit AW9523.

Supports two wiring topologies:
  1. Direct 1-switch-per-pin ("direct"):
     All 16 Nokia 3310 front keys map 1:1 to AW9523 pins 0..15.
     Wire each MX switch between its AW9523 pin and GND, with a 10k external
     pull-up resistor to 3.3V (set active_low=False if using pull-downs to GND).

  2. 4x4 Key Matrix ("matrix"):
     Uses only 8 AW9523 pins (4 output rows + 4 input columns with 4 external
     pull-up resistors, plus 1N4148 diodes per switch for ghost-free presses),
     leaving pins 8..15 free for keypad LED backlighting!
"""

# Default 15-switch direct wiring layout (edit to match your physical wiring!)
# Single scroll/cycle switch on pin 2 ("DOWN" cycles down & wraps to top).
# Pin 3 (P0_3) is left unmapped/free (e.g. for a backlight LED or power switch).
# Pins 0..7 = AW9523 Port 0 (P0_0..P0_7), Pins 8..15 = AW9523 Port 1 (P1_0..P1_7)
DEFAULT_DIRECT_PIN_MAP = {
    0: "NAVI",   # Big center blue Menu / Select key
    1: "C",      # Clear / Back key
    2: "DOWN",   # Single scroll/cycle switch (cycles down & wraps to top)
    # 3: free (unmapped so an unwired pin won't cause ghost presses)
    4: "1",
    5: "2",
    6: "3",
    7: "4",
    8: "5",
    9: "6",
    10: "7",
    11: "8",
    12: "9",
    13: "*",
    14: "0",
    15: "#",
}

# Default 5x3 matrix wiring layout matching user's 15-switch AW9523 hardware:
#   - Columns on pins 1, 2, 3 (P0_1..P0_3) with external 10k pull-up resistors to 3.3V
#   - Rows top-to-bottom on pins 8, 9, 10, 11, 0 (P1_0..P1_3, P0_0) with no resistors
DEFAULT_MATRIX_ROWS = (8, 9, 10, 11, 0)  # P1_0..P1_3, P0_0
DEFAULT_MATRIX_COLS = (3, 2, 1)          # P0_3, P0_2, P0_1 (left, middle, right)
DEFAULT_MATRIX_KEYS = (
    ("C", "NAVI", "DOWN"),
    ("1", "2", "3"),
    ("4", "5", "6"),
    ("7", "8", "9"),
    ("*", "0", "#"),
)

REPEATABLE_KEYS = ("UP", "DOWN", "C")


class AW9523Keypad:
    """Debounced Nokia 3310 MX switch scanner backed by an AW9523 instance."""

    def __init__(
        self,
        expander,
        mode="direct",
        active_low=True,
        pin_map=None,
        row_pins=DEFAULT_MATRIX_ROWS,
        col_pins=DEFAULT_MATRIX_COLS,
        matrix_keys=DEFAULT_MATRIX_KEYS,
        debounce_ms=25,
        repeat_delay_ms=450,
        repeat_rate_ms=130,
    ):
        self.expander = expander
        self.mode = mode
        self.active_low = active_low
        self.pin_map = pin_map if pin_map is not None else DEFAULT_DIRECT_PIN_MAP
        self.row_pins = row_pins
        self.col_pins = col_pins
        self.matrix_keys = matrix_keys
        self.debounce_ms = debounce_ms
        self.repeat_delay_ms = repeat_delay_ms
        self.repeat_rate_ms = repeat_rate_ms

        # Per-key eager-debounce & repeat tracking:
        # Fires immediately on first contact (0ms press lag!) then ignores
        # mechanical contact chatter for debounce_ms after each transition.
        self._stable_state = {}
        self._lockout_until = {}
        self._next_repeat_ms = {}
        self._cols_port0_only = (self.mode == "matrix") and all(c < 8 for c in self.col_pins)

        if self.mode == "direct":
            # Configure all mapped pins as inputs
            self.expander.set_directions(0xFFFF)
        elif self.mode == "matrix":
            # Safe Hi-Z row scanning: pre-latch row outputs to active level (LOW for active_low),
            # then during each scan drive only ONE row as output while other rows stay Hi-Z input
            # (prevents output-to-output shorts if two switches are held without diodes).
            self.expander.set_directions(0xFFFF)
            active_mask = 0x0000 if self.active_low else 0xFFFF
            self.expander.write_outputs(active_mask)
        else:
            raise ValueError("Unsupported keypad mode: %r" % mode)

    def _scan_raw(self):
        pressed = {}
        if self.mode == "direct":
            bits = self.expander.read_inputs()
            for pin, key in self.pin_map.items():
                level = (bits >> pin) & 1
                pressed[key] = (level == 0) if self.active_low else (level == 1)
        else:
            for r_idx, rp in enumerate(self.row_pins):
                # Drive ONLY this row pin as output (pre-latched LOW), keep all other rows Hi-Z
                self.expander.set_directions(0xFFFF & ~(1 << rp))
                if self._cols_port0_only:
                    bits = self.expander._read_u8(0x00)
                else:
                    bits = self.expander.read_inputs()
                for c_idx, cp in enumerate(self.col_pins):
                    key = self.matrix_keys[r_idx][c_idx]
                    if key:
                        level = (bits >> cp) & 1
                        pressed[key] = (level == 0) if self.active_low else (level == 1)
            self.expander.set_directions(0xFFFF)
        return pressed

    def poll(self, now_ms):
        """Scan MX switches with eager (0ms) debounce and return newly triggered keys."""
        events = []
        raw = self._scan_raw()

        for key, is_down in raw.items():
            prev_stable = self._stable_state.get(key, False)
            lockout = self._lockout_until.get(key, 0)

            if is_down != prev_stable:
                if now_ms >= lockout:
                    self._stable_state[key] = is_down
                    self._lockout_until[key] = now_ms + self.debounce_ms
                    if is_down:
                        events.append(key)
                        if key in REPEATABLE_KEYS:
                            self._next_repeat_ms[key] = now_ms + self.repeat_delay_ms
                    else:
                        self._next_repeat_ms.pop(key, None)
            elif is_down and key in REPEATABLE_KEYS:
                nxt = self._next_repeat_ms.get(key)
                if nxt is not None and now_ms >= nxt:
                    events.append(key)
                    self._next_repeat_ms[key] = now_ms + self.repeat_rate_ms

        return events
