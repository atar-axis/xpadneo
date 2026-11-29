<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# HID Descriptor for the XBOX Nano Controller

Measured on an XBOX Nano Controller (released 2026-11-04), over Bluetooth LE
and over USB:

| transport | VID:PID | `bcdDevice` | interfaces | report descriptor |
|---|---|---|---|---|
| Bluetooth LE | `045E:0B4F` | 6.09 | HID plus vendor `0xFF45/0x63` | 285 bytes, crc16 `0xa56e` |
| USB | `045E:0B4E` | 6.10 | HID only | 281 bytes, crc16 `0x4cba` |

The Bluetooth device announces BLE firmware 6.09 and reports the OUI field
`CC:C1:09` (globally-assigned, unicast). The USB device presents a single
interface of class 3 (HID), with no vendor or GIP interface, unlike the
`045E:0B12`/`0B13` pads.

The two descriptors differ in exactly one item: the Consumer-page usage
`05 0C 09 B2 95 01 81 02` at byte 107 of the Bluetooth dump is a 4-byte
constant padding item `95 01 81 03` over USB, and everything after it shifts by
three bytes. Everything else is byte-identical. The USB descriptor has to be
read over usbfs with `GET_DESCRIPTOR(REPORT)` on interface 0 when no HID driver
is bound, because there is no `hidraw` node for it then.

Report `0x01` carries the sticks, both triggers and the buttons in 16 bytes,
report `0x05` is the keyboard application, report `0x0E` is a mouse application
(three buttons and relative X/Y), and one vendor collection (usage page `0xFF45`,
usage `0x63`, report ID `0x0C`) declares 63 bytes of input and 63 bytes of
output data on that single usage. xpadneo leaves the vendor collection
unhandled.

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

Unpatched Bluetooth descriptor as dumped by xpadneo with `debug_descriptor=1`:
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
