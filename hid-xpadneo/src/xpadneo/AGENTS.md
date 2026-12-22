<!-- SPDX-License-Identifier: GPL-2.0-only -->

# DOX Framework

## Purpose

This subtree owns the xpadneo driver implementation.


## Ownership

- Core probe, disconnect, report fixup, and raw event paths.
- Device tables, flags, quirks, and controller identification.
- Input mapping, report handling, power behavior, and rumble support.
- Local headers and compile-time configuration.


## Local Contracts

- Keep device IDs, flags, descriptors, and heuristics traceable to issue
  reports, hardware data, or existing driver behavior.
- Do not broaden a quirk beyond the hardware evidence that supports it.
- Descriptor patches must guard on the minimal bytes needed to identify the
  broken descriptor shape and the patched field, with size checks that prevent
  out-of-bounds access.
- Avoid product, vendor, or transport guards in descriptor fixups unless the
  descriptor bytes alone cannot identify the faulty descriptor safely.
- Descriptor patches change only the items that are wrong. Do not replace a
  whole descriptor or rebuild it from a template.
- Do not select usage mappings or report handling by product ID. Detect the
  descriptor or report shape instead, and keep the device table to flags that
  cannot be detected.
- Prefer explicit device flags for known hardware capabilities and narrow skip
  paths for known false-positive heuristics.
- Preserve existing controller behavior unless the change is explicitly scoped
  as a behavior change.
- The connect rumble test in `rumble_welcome()` and `rumble_test()` is a
  diagnostic for missing rumble quirks. It gives every motor a magnitude and
  selects the motor under test only by the enable mask, and it stops the
  motors only by the pulse timing parameters. A controller that ignores the
  mask or the timing keeps rumbling after connect, so a missing quirk shows
  up immediately. Stop packets and zeroed magnitudes are sent only when
  `XPADNEO_QUIRK_NO_PULSE` or `XPADNEO_QUIRK_NO_MOTOR_MASK` is set. Fix such
  reports by detecting the controller and setting these quirks, not by
  changing the test so that it stops every controller.
- xpadneo is a HID driver and stays independent of the bus. Code that relies
  on the transport, like the HOGP protocol, Bluetooth firmware versions, or
  MAC addresses, must check the bus of the device first.
- Describe what a controller offers in `xdata->capabilities`, named positively
  per feature. Capabilities are meant to be exported to user space, so code
  reads capabilities instead of quirk bits, whose meaning may change over time.
- Resolve each capability once from device flags, quirks, and module
  parameters. Device flags seed quirks so the `quirks` parameter can override
  them, and a feature the user disabled is not announced as a capability.


## Work Guidance

- Review nearby probe, raw-event, and report-fixup flow before adding a new
  table entry or flag.
- Keep feature additions and infrastructure refactors in separate commits when
  both are needed.
- When adding hardware support, update the relevant descriptor or heuristic
  documentation if the evidence is not already covered.


## Verification

- Run `make -C hid-xpadneo modules` for code changes when possible.
- For logic that cannot be exercised locally, document the missing hardware or
  runtime coverage in the closeout.


## Child DOX Index

No child guides are currently needed.
