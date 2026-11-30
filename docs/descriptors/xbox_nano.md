<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# HID Descriptor for the XBOX Nano Controller

Measured on an XBOX Nano Controller (released 2026-11-04), over Bluetooth LE
and over USB:

| transport | VID:PID | version | report descriptor |
|---|---|---|---|
| Bluetooth LE, firmware 6.09 | `045E:0B4F` | firmware 6.09 | 285 bytes, crc16 `0xa56e` |
| Bluetooth LE, firmware 6.19 | `045E:0B4F` | firmware 6.19 | 281 bytes, crc16 `0x4cba` |
| USB | `045E:0B4E` | `bcdDevice` 6.10 | 281 bytes, crc16 `0x4cba` |

Over Bluetooth, the controller exposes HID plus a vendor GATT service (usage
page `0xFF45`, usage `0x63`); over USB it exposes a single interface of class 3
(HID), with no vendor or GIP interface, unlike the `045E:0B12`/`0B13` pads.

Firmware 6.19 was installed with the Xbox Accessories app. It reports the same
281-byte descriptor over Bluetooth as the wired transport; the 285-byte
descriptor below is what firmware 6.09 reported, and is kept because the driver
patches both shapes. The Bluetooth transport uses a static random BLE address,
so the bytes that xpadneo logs as OUI are part of the address and not a vendor
OUI.

The 285-byte and 281-byte descriptors differ in exactly one item: the
Consumer-page usage `05 0C 09 B2 95 01 81 02` at byte 107 of the 285-byte dump
is a 4-byte constant padding item `95 01 81 03` in the 281-byte one, and
everything after it shifts by three bytes. Everything else is byte-identical.
The USB descriptor has to be read over usbfs with `GET_DESCRIPTOR(REPORT)` on
interface 0 when no HID driver is bound, because there is no `hidraw` node for
it then.

Report `0x01` carries the sticks, both triggers and the buttons in 16 bytes,
report `0x05` is the keyboard application, report `0x0E` is a mouse application
(five buttons and relative X/Y), and one vendor collection (usage page `0xFF45`,
usage `0x63`, report ID `0x0C`) declares 63 bytes of input and 63 bytes of
output data. The single usage of its input item is ignored by the driver, so
hid-input does not create an input device for it, while hidraw still carries
report `0x0C`.

## Shared Simulation Controls page for both triggers

The descriptor declares the Simulation Controls page **once** and then describes
both triggers under it, instead of repeating the page declaration for each
trigger as the older Xbox Wireless Controller (`045E:0B13`) descriptor does.
The fixed-offset fixups in `device.c` look for one page declaration per usage,
so only the generic `Rx`/`Ry` fixups at offsets 34/36 apply: `Brake` and
`Accelerator` stay on the Simulation page and are reported as `ABS_BRAKE` and
`ABS_GAS`, which leaves the `ABS_Z`/`ABS_RZ` axes that xpadneo always advertises
without data.

The shape is guarded on the bytes that identify it: the shared page declaration
starts at byte 41 (`05 02`), `Brake` sits at byte 43 (`09 C5`) and `Accelerator`
at byte 58 (`09 C4`). No other usage lies between them, so remapping the page
declaration to Generic Desktop and renaming the two usages affects only the two
triggers.

Verified with `evtest` on real hardware after the fixup: `ABS_X`/`ABS_Y` and
`ABS_RX`/`ABS_RY` span the full ±32768 range, `ABS_Z` and `ABS_RZ` span 0..1023
for both triggers, and neither `ABS_GAS` nor `ABS_BRAKE` is advertised any more.

## Buttons

Report `0x01` is 16 bytes, including the report ID. The buttons sit in the last
two bytes as a sparse 16-bit word, in the same Linux-mode layout other Xbox
controllers use: A is bit 0, B bit 1, X bit 3, Y bit 4, LB bit 6, RB bit 7,
View bit 10, Menu bit 11, Guide bit 12, LS bit 13, RS bit 14. Bits 2, 5, 8 and 9
are never set by any button on this model. Bit 15 is constant padding on USB and
on firmware 6.19, and the Consumer Record usage on firmware 6.09; no button ever
sets it.

Because the layout is the known sparse one, it needs no per-device mapping
table: the descriptor is patched from 15 sparse buttons to 12 consecutive ones,
and the driver repacks report `0x01` with its own layout for the 16-byte shape.
The layout covers the 11 buttons this model has, so a stray bit in the trailing
position is dropped and logged once instead of pressing a key.
The patch is guarded on the bytes around the item: the usage maximum and the
report count become 12, and over Bluetooth the trailing Consumer Record input
becomes a constant so it is not published as a key. It keeps its 1-bit width
because the first output item of report 3 inherits the report count, so widening
it to 4 bits would grow the rumble report from 8 to 11 bytes. The button field
is 13 bits wide then, which still pads to the same 15-byte report. Over USB the
trailing item is constant padding already and is left alone.

Verified with `evtest` by pressing every button by position, over Bluetooth and
over USB: A 304, B 305, X 307, Y 308, LB 310, RB 311, View 314, Menu 315,
Guide 316, LS 317, RS 318. No button sends the Share/Record bit on this model.

## Action button

The configurable button below the logo has no usage, report ID or bit of its
own. The Xbox Accessories app lists it as **Action**, with short, long and
double press types plus an `Enable Multipress` toggle. All three defaults are
console-only actions, which is why it reports nothing on a PC out of the box.

Three captures show it is absent at every layer while unassigned: the input
report never changes, there is no undeclared report ID (checked in the HID
debugfs event stream), and `btmon` sees no ATT notification on any handle other
than the HID input characteristic.

Assigned to View in the Accessories app, it emits `BTN_SELECT`, the code the
real View button sends, and nothing in the report distinguishes the two. Long
and double press, left at their console defaults, fall back to that same
assignment on a PC. The controller gives no LED feedback when it is pressed, and
the logo stays solid white. Since the assignment only replays another button's
usage, there is nothing for the driver to map, so the button stays unmapped.

## Rumble

The model has no vibration motors ("The XBOX Nano Controller does not include
haptics", Xbox Support). Both device IDs carry `XPADNEO_DEVFLAG_NO_RUMBLE`, so
the driver resolves the rumble capabilities as absent, logs `no rumble motors
announced`, and skips the welcome rumble. The force feedback device is still
published for games that expect one.

## Vendor collection

The vendor collection declares 63 bytes of input and 63 bytes of output data on
usage page `0xFF45`, usage `0x63`, report ID `0x0C`, with no HID usages beyond
that collection usage. Over Bluetooth the GATT table has four report
characteristics (`0x2A4D`): input report 1, input report 5, input report `0x0E`
and output report 3, so report `0x0C` does not exist on that transport. Over USB
report `0x0C` is the HID transport of the collection. In every Bluetooth capture
taken here, all frames were report `0x01`; report `0x0C` never appeared,
including while pressing the Action button and during Accessories app sessions.
What the channel is for is not established.

## Unpatched descriptor
```
00000000: 05 01 09 05 a1 01 85 01 09 01 a1 00 09 30 09 31 15 00 27 ff ff 00 00 95 02 75 10 81 02 c0 09 01
00000020: a1 00 09 32 09 35 81 02 c0 05 02 09 c5 26 ff 03 95 01 75 0a 81 02 75 06 81 03 09 c4 75 0a 81 02
00000040: 75 06 81 03 05 01 09 39 46 3b 01 65 14 15 01 25 08 75 04 81 02 81 03 05 09 19 01 29 0f 45 00 65
00000060: 00 15 00 25 01 95 0f 75 01 81 02 05 0c 09 b2 95 01 81 02 85 03 05 0f 09 21 a1 02 09 97 75 04 91
00000080: 02 91 03 09 70 25 64 95 04 75 08 91 02 09 50 55 0e 26 ff 00 95 01 91 02 09 a7 09 7c 55 00 95 02
000000a0: 91 02 c0 c0 05 01 09 06 a1 01 85 05 05 07 19 e0 29 e7 25 01 95 08 75 01 81 02 95 01 75 08 81 03
000000c0: 19 01 29 a4 15 01 26 a4 00 95 06 81 00 c0 05 01 09 02 a1 01 85 0e 09 01 a1 00 05 09 19 01 29 03
000000e0: 15 00 25 01 95 03 75 01 81 02 95 01 75 05 81 03 05 01 09 30 09 31 15 80 25 7f 95 02 75 08 81 06
00000100: c0 c0 06 45 ff 09 63 a1 01 85 0c 09 63 15 00 26 ff 00 95 3f 82 02 01 09 63 92 02 01 c0
```
