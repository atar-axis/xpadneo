<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

## Configuration

**Alternatively** to using the config-script, you can also do it by hand:

The driver can be reconfigured at runtime by accessing the following sysfs
files in `/sys/module/hid_xpadneo/parameters`:

- `disable_deadzones` (default `0`)
  - `0` enables standard behavior to be compatible with `joydev` expectations
  - `1` enables raw passthrough of axis values without dead zones for high-precision use with modern Wine/Proton or other games implementing circular deadzones
- `trigger_rumble_mode` (default `0`)
  - `0` rumbles triggers by pressure and current rumble effect
  - `1` reserved/unsupported since v0.10, identical to `0`
  - `2` disables trigger rumble
- `rumble_attenuation` (default `0,0`)
  - Attenuation the strength of the force feedback
  - `0` (none, full rumble) to `100` (max, no rumble)
  - If one or two values are given, the first value is the overall attenuation
  - If two values are given, the second value applies an extra attenuation to the triggers
  - Example 1: `0,100` turns trigger rumble off, `100,0` or `100` turn all rumble off
  - Example 2: `50,50` makes 50% rumble overall, and 25% for the triggers (50% of 50% = 25%)
  - Example 3: `50` makes 50% rumble overall (main and triggers)
  - Trigger-only rumble is not possible
- `quirks` (default empty)
  - Let's you adjust the quirk mode of your controller
  - Comma separated list of `address:flags` pairs (use `+flags` or `-flags` to change flags instead)
  - Specify your controller MAC address in the format `11:22:33:44:55:66`
  - Controllers that are not connected via Bluetooth have no MAC address: use the unique ID that xpadneo logs as
    `report descriptor: unique ID` instead (a controller without a unique ID cannot be addressed)
  - Specify the flags as sum of the following:
    - `1` if your controller does not support pulse parameters (i.e., 8BitDo controllers)
    - `2` if your controller does not support trigger rumble (most clones in compatibility mode)
    - `4` if your controller does not support individual motor programming (i.e., 8BitDo controllers)
    - `8` reserved, ignored (previously used for auto-detected hardware profiles)
    - `16` if your controller boots in Linux mode (auto-detected, do not change manually)
    - `32` if you prefer to use Nintendo button mappings (i.e., 8BitDo controllers, defaults to off)
    - `64` reserved, ignored (previously used for auto-detected Share button mappings)
    - `128` if your controller uses motor-enable bits in reverse
    - `256` if your controller uses motor-enable bits with trigger and main motors swapped
    - `512` to avoid having your controller misdetected by heuristics (please report a bug)
    - `1024` if your controller has no main rumble motors (combine with `2` if it has no motors
      at all, use `-1026` to re-enable the motors of a controller wrongly detected without them)
    - `2048` if the X and Y buttons of your controller are swapped (set automatically for the 8BitDo M30)
- `disable_shift_mode` (default 1)
  - Let's you disable Xbox logo button shift behavior
  - '0' Xbox logo button will be used as shift
  - '1' will pass through the Xbox logo button (default: shift mode breaks the Steam quick access menu shortcuts)
  - The contact of this button chatters, so xpadneo debounces it in both modes: its release is sent about 60 ms
    late (in shift mode, this is the click that is sent on release)
- `disable_mouse` (default 0)
  - Let's you disable initialization of a mouse device through xpadneo, thus disabling mouse mode.
  - '0' mouse device will be available
  - '1' mouse device will be absent
- `enable_pid_spoof` (default 0)
  - Pretend to be an Xbox 360 controller (045E:028E), as xpadneo did before
  - '0' exposes the real controller IDs, which SDL2 2.28+ and Steam Input need to tell the models apart
  - '1' spoofs all controllers, only needed for games with SDL2 older than 2.28
- `debug_descriptor` (default 0)
  - Enable debug logging for HID descriptor parsing

Some settings may need to be changed at loading time of the module, take a look at the following example to see how
that works:


### Example

To disable trigger rumbling temporarily, run
`echo 2 | sudo tee /sys/module/hid_xpadneo/parameters/trigger_rumble_mode`

To make the setting permanent and applied at loading time, try
`echo "options hid_xpadneo trigger_rumble_mode=2" | sudo tee /etc/modprobe.d/99-xpadneo-bluetooth.conf`
