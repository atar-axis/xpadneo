<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# DOX Framework

## Purpose

This subtree owns the installable xpadneo kernel module package and its DKMS,
udev, and modprobe integration.


## Ownership

- Module package makefiles and DKMS metadata.
- DKMS hook scripts.
- udev and modprobe configuration installed with the driver.
- Kernel module source under `src/`.


## Local Contracts

- Preserve DKMS install semantics unless the task explicitly changes packaging
  behavior.
- Treat udev, modprobe, and module dependency changes as system integration
  changes with user-visible side effects.
- Keep module loading assumptions aligned with the in-module soft dependency
  and documented system-start behavior.
- Follow each file's existing SPDX license. Driver source linked into the kernel
  follows its kernel-facing license conventions.
- `misc/generate-kernel-patch/generate-patch.py` builds an in-tree kernel patch
  from this subtree and depends on its layout:
  - the object list in `src/Makefile`, as flat `xpadneo/<name>.o` entries, one
    for every `.c` file below `src/xpadneo/`,
  - the `.c` and `.h` files directly below `src/xpadneo/`, subdirectories are
    not copied,
  - the device table of the driver, with entries written as
    `HID_<BUS>_DEVICE(<vendor macro>, <hex product ID>)`,
  - the file names `etc-udev-rules.d/60-xpadneo.rules` and
    `70-xpadneo-disable-hidraw.rules`, the `ID_XPADNEO_SUPPORTED` marker rules,
    and the rebind rule, which it removes by its `ATTR{driver/unbind}`
    assignment.
  Adapt the generator in the same commit when one of these changes.
- A device ID that is also claimed by a special HID driver of the kernel has to
  be removed there by the generated patch. The generator finds these entries by
  device ID, currently only in `hid-microsoft.c`.


## Work Guidance

- Do not run privileged install, uninstall, reload, or DKMS commands unless the
  user explicitly asks for that action.
- Keep packaging changes separate from driver logic changes when possible.
- Read the child guide before changing driver source files.


## Verification

- For module builds, prefer `make -C hid-xpadneo modules` when the local kernel
  build tree is available.
- For DKMS metadata changes, run `make -C hid-xpadneo dkms.conf` or the smallest
  equivalent generation check.
- For shell hook changes, run `bash -n` on the touched hook scripts.
- For changes to the source file layout, `src/Makefile`, the udev rules, or
  the device ID table, run the kernel patch generator as described in
  `misc/AGENTS.md`.


## Child DOX Index

- `src/` - Linux HID module source and build wrapper.
