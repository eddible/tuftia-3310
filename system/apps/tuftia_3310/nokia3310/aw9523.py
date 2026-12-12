"""MicroPython I2C driver for the Adafruit AW9523 16-Channel GPIO Expander / LED Driver.

Datasheet highlights (AW9523B):
  - Default I2C address: 0x58 (configurable 0x58..0x5B via AD0/AD1 jumpers)
  - Chip ID register 0x10 returns 0x23
  - Port 0 = pins 0..7 (P0_0..P0_7), Port 1 = pins 8..15 (P1_0..P1_7)
  - IMPORTANT: AW9523 has NO internal pull-up or pull-down resistors!
    Mechanical MX switches wired to AW9523 input pins require external
    pull-up (e.g. 10k to 3V3, switch to GND) or pull-down resistors.
  - Register 0x12/0x13 (LED Mode): 1 = GPIO mode, 0 = Constant-current LED mode.
  - Register 0x04/0x05 (Config):   1 = Input,     0 = Output.
  - Register 0x11 (GCR) bit 4:     1 = Port 0 Push-Pull, 0 = Port 0 Open-Drain.
"""

DEFAULT_ADDR = 0x58
EXPECTED_CHIP_ID = 0x23

REG_INPUT0 = 0x00
REG_INPUT1 = 0x01
REG_OUTPUT0 = 0x02
REG_OUTPUT1 = 0x03
REG_CONFIG0 = 0x04
REG_CONFIG1 = 0x05
REG_INT0 = 0x06
REG_INT1 = 0x07
REG_CHIPID = 0x10
REG_GCR = 0x11
REG_LEDMODE0 = 0x12
REG_LEDMODE1 = 0x13
REG_SOFTRESET = 0x7F

# Non-linear constant-current LED dimming register lookup for pins 0..15
_DIM_REGS = (
    0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B,  # P0_0 .. P0_7 (pins 0..7)
    0x20, 0x21, 0x22, 0x23, 0x2C, 0x2D, 0x2E, 0x2F,  # P1_0 .. P1_7 (pins 8..15)
)


class AW9523:
    """Minimal, fast MicroPython driver for AW9523B over machine.I2C."""

    def __init__(self, i2c, address=DEFAULT_ADDR, reset=True, push_pull_p0=True):
        self.i2c = i2c
        self.address = address

        chip_id = self._read_u8(REG_CHIPID)
        if chip_id != EXPECTED_CHIP_ID:
            raise OSError("AW9523 not found at 0x%02X (got chip ID 0x%02X)" % (address, chip_id))

        if reset:
            self._write_u8(REG_SOFTRESET, 0x00)

        # Configure Port 0 push-pull (bit 4 = 1) and full Imax scale (bits 1:0 = 00)
        self._write_u8(REG_GCR, 0x10 if push_pull_p0 else 0x00)

        # Default all 16 pins to GPIO mode (1 = GPIO, 0 = LED)
        self._led_mode = 0xFFFF
        self._write_u16_ports(REG_LEDMODE0, self._led_mode)

        # Default all 16 pins to Input (1 = Input, 0 = Output)
        self._direction = 0xFFFF
        self._write_u16_ports(REG_CONFIG0, self._direction)

        # Output latch shadow (default all HIGH)
        self._output = 0xFFFF
        self._write_u16_ports(REG_OUTPUT0, self._output)

        # Disable interrupts by default (polling is simpler over Qw/ST 4-wire I2C)
        self._write_u16_ports(REG_INT0, 0xFFFF)

    def _read_u8(self, reg):
        return self.i2c.readfrom_mem(self.address, reg, 1)[0]

    def _write_u8(self, reg, val):
        self.i2c.writeto_mem(self.address, reg, bytes((val & 0xFF,)))

    def _write_u16_ports(self, base_reg, mask16):
        self.i2c.writeto_mem(
            self.address,
            base_reg,
            bytes((mask16 & 0xFF, (mask16 >> 8) & 0xFF)),
        )

    def set_directions(self, input_mask):
        """Set all 16 pin directions at once (bit=1 -> Input, bit=0 -> Output)."""
        self._direction = input_mask & 0xFFFF
        self._write_u16_ports(REG_CONFIG0, self._direction)

    def set_pin_direction(self, pin, is_input):
        if is_input:
            self._direction |= (1 << pin)
        else:
            self._direction &= ~(1 << pin)
        self._write_u16_ports(REG_CONFIG0, self._direction)

    def write_outputs(self, output_mask):
        """Write all 16 output latches in a single I2C transaction."""
        self._output = output_mask & 0xFFFF
        self._write_u16_ports(REG_OUTPUT0, self._output)

    def set_pin_output(self, pin, high):
        if high:
            self._output |= (1 << pin)
        else:
            self._output &= ~(1 << pin)
        self._write_u16_ports(REG_OUTPUT0, self._output)

    def read_inputs(self):
        """Read all 16 GPIO inputs as a 16-bit integer (bit 0 = P0_0 .. bit 15 = P1_7)."""
        p0 = self._read_u8(REG_INPUT0)
        p1 = self._read_u8(REG_INPUT1)
        return p0 | (p1 << 8)

    def set_led_mode(self, pin, enable_led=True):
        """Switch a pin between constant-current LED drive mode and normal GPIO."""
        if enable_led:
            self._led_mode &= ~(1 << pin)
        else:
            self._led_mode |= (1 << pin)
        self._write_u16_ports(REG_LEDMODE0, self._led_mode)

    def set_led_brightness(self, pin, level):
        """Set constant-current LED brightness (0..255) for a pin in LED mode."""
        self._write_u8(_DIM_REGS[pin], max(0, min(255, int(level))))
