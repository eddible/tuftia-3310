# Tuftia 3310

A 3D printed homage to the iconic Nokia 3310, built around a
[Pimoroni Tufty 2350](https://shop.pimoroni.com/) badge with a real mechanical
keypad.

**3D model, print files and build photos:**
[Tuftia 3310 on Printables](https://www.printables.com/model/1944643-tuftia-3310-a-3d-printed-homage-to-the-iconic-noki)

This repo holds the software that runs on the device:

- **The Tuftia 3310 app**: a recreation of the classic 3310 interface on the
  Tufty's screen, with a green backlit LCD look, a menu, contacts, messages, a
  call log, ringtones, a clock with a stopwatch, a calculator, Snake II with
  saved high scores, keypad lock, and the old `*#06#` / `*#0000#` service codes.
- **A system-wide keypad bridge**: the 3310 keypad also drives the stock
  Badgeware launcher and every other Tufty app, not just the 3310 app.

## Hardware

- Pimoroni Tufty 2350 (running the stock Badgeware firmware)
- Adafruit AW9523 GPIO expander, connected to the Tufty's Qw/ST (I2C) port at the
  default address `0x58`
- 15 MX-style key switches
- 3 × 10k resistors (column pull-ups to 3.3V; the AW9523 has no internal pull-ups)
- The printed case from the Printables page

### Keypad wiring (5 × 3 matrix)

| Row (AW9523 pin) | Col pin 3 | Col pin 2 | Col pin 1 |
|------------------|-----------|-----------|-----------|
| P1_0 (pin 8)     | C         | NAVI      | DOWN      |
| P1_1 (pin 9)     | 1         | 2         | 3         |
| P1_2 (pin 10)    | 4         | 5         | 6         |
| P1_3 (pin 11)    | 7         | 8         | 9         |
| P0_0 (pin 0)     | *         | 0         | #         |

- Columns are on P0_3, P0_2 and P0_1, each with a 10k pull-up to 3.3V.
- Rows are on P1_0 to P1_3 and P0_0, with no resistors.

If your wiring is different, edit `DEFAULT_MATRIX_ROWS`, `DEFAULT_MATRIX_COLS`
and `DEFAULT_MATRIX_KEYS` in `system/apps/tuftia_3310/nokia3310/keypad.py`.
That file also supports a "direct" mode with one switch per pin; set
`KEYPAD_MODE = "direct"` in `system/apps/tuftia_3310/__init__.py` to use it.
If you change the matrix layout, update `_SCAN_ROWS` and `btn_map` in
`system/tufty_keypad_bridge.py` to match.

No keypad yet? The 3310 app still runs on the Tufty's own buttons:

| Tufty button | 3310 key |
|--------------|----------|
| UP / DOWN    | UP / DOWN (turns in Snake II) |
| A            | C (Clear / Back) |
| B            | NAVI (Menu / Select / OK) |
| C            | `*` |

## Installing

1. Put the Tufty into USB disk mode: double-tap the reset button on the back,
   or open the mass storage app from the launcher. It appears as a USB drive on your
   computer. That drive is the badge's `/system` folder.
2. **Back up the drive's `main.py`** (copy it to something like `main.py.orig`)
   so you can go back to stock later.
3. Copy everything inside this repo's `system/` folder onto the root of the
   drive, replacing `main.py` when asked:

   ```
   main.py                     -> replaces the stock boot script
   tufty_keypad_bridge.py      -> new
   apps/tuftia_3310/           -> new app folder
   ```

4. Eject the drive and reset the Tufty. **Tuftia 3310** appears in the launcher.

The app is written for Badgeware's `/system/apps/` layout. Keep the folder name
`tuftia_3310` or update `APP_DIR` at the top of its `__init__.py`.

### What `main.py` changes

The new `main.py` is the stock Badgeware boot script plus a call that installs
the keypad bridge before the launcher starts. If no AW9523 is found it does
nothing extra, so the badge boots normally. To uninstall, restore your backed-up
`main.py` and delete `tufty_keypad_bridge.py` and `apps/tuftia_3310/`.

You can install only the app and keep the stock `main.py`. The 3310 app will
still read the keypad itself; the keypad just won't work in the launcher or in
other apps.

## Controls

**In the launcher and other Tufty apps** (handled by the bridge):

| 3310 key          | Acts as |
|-------------------|---------|
| C / 1 / 4         | Button A |
| NAVI / 5          | Button B |
| DOWN / 3 / 6      | Button C |
| 2                 | Up |
| 8                 | Down |
| Hold `#`, or press `*` + `#` | Back to the launcher |

**Inside the 3310 app** all 15 keys work as they did on the real phone. A few
hidden codes to dial:

- `*#06#`: serial number
- `*#0000#`: software version
- `*#872#` (`*#USB#`): reboot into USB disk mode

Settings such as the high score, carrier logo, backlight mode and LCD grid are
saved between sessions.

## License

The code is released under the [MIT License](LICENSE): use it, change it,
remix it or build it into your own projects, commercial or not. Just keep the
license notice with the code.

If you build your own Tuftia or use this code in something, a link back to
this repo or the
[Printables page](https://www.printables.com/model/1944643-tuftia-3310-a-3d-printed-homage-to-the-iconic-noki)
would be much appreciated. I'd love to see what you make!

The 3D model is published separately on Printables under the license shown
there.
