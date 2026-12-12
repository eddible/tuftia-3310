# System startup for Pimoroni Tufty 2350 with Nokia 3310 AW9523 MX keypad bridge.
# Installs the AW9523 -> Tufty button bridge so the official launcher menu and
# all built-in apps respond to the 3310 keypad:
#   Top row (C, NAVI, DOWN) -> BUTTON_A, BUTTON_B, BUTTON_C
#   Keys '2' and '8'        -> BUTTON_UP, BUTTON_DOWN
#   '*' + '#' OR hold '#'   -> Return to official launcher menu from any app

try:
    import sys
    if "/system" not in sys.path:
        sys.path.insert(0, "/system")
    import tufty_keypad_bridge
    tufty_keypad_bridge.install(
        badge,
        BUTTON_A,
        BUTTON_B,
        BUTTON_C,
        BUTTON_UP,
        BUTTON_DOWN,
        BUTTON_HOME,
        on_home=reset,
    )
except Exception:
    pass

# Eat the wakeup button press to prevent it leaking into the menu
badge.poll()

# Launch the official Badgeware menu
if hasattr(badge, "_aw9523_bridge"):
    badge._aw9523_bridge.in_launcher = True
app_to_launch = launch("/system/apps/menu")

# Stopping in Thonny can cause launch("/system/apps/menu") to return None
if app_to_launch is not None:

    # Don't pass menu button presses into the newly launched app
    while badge.pressed() or badge.held() or badge.released():
        badge.poll()

    if hasattr(badge, "_aw9523_bridge"):
        badge._aw9523_bridge.in_launcher = False
    launch(app_to_launch)

# Catch any exit and reset back to the launcher
reset()
