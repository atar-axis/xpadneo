<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# DOX Framework

## Purpose

This subtree owns auxiliary examples, old reference material, generated patch
helpers, and kernel patch notes.


## Ownership

- Example programs and sample udev rules.
- Kernel patch helper scripts and patch outputs.
- `generate-kernel-patch/`: the generator for the in-tree kernel patch, with
  its Kconfig entry and commit message template. Its output directory `out/`
  is not tracked.
- Archived or legacy reference files.


## Local Contracts

- Keep examples small, standalone, and clearly tied to the behavior they
  demonstrate.
- Do not update generated patch outputs without also checking the generator or
  source patch context.
- Treat old reference material as historical input unless the task explicitly
  revives it.
- The kernel patch generator reads the driver package from a commit. What it
  expects from that tree is listed in `hid-xpadneo/AGENTS.md`, keep both in
  step.
- Keep the Kconfig help and the commit message template of the generator in
  line with what the driver supports.


## Work Guidance

- Avoid mixing example cleanups with production driver changes.
- Prefer documenting why a patch helper changes over silently replacing output.


## Verification

- Run the smallest available syntax or build check for touched examples or
  helper scripts.
- For the kernel patch generator, run `generate-kernel-patch/generate-patch.py`
  against a kernel git repository, a bare or shared clone is enough. Then
  build the generated driver directory as an external module, from an empty
  directory:

  ```bash
  git apply --include='drivers/hid/xpadneo/*' <patch>
  make -C /lib/modules/$(uname -r)/build M=$PWD/drivers/hid/xpadneo \
    CONFIG_HID_XPADNEO=m modules
  ```

- When the Kconfig entry or what the driver needs from the kernel changes, also
  link a kernel with the patch applied, configured by `allnoconfig` with
  `KCONFIG_ALLCONFIG` set to a file which enables `CONFIG_INPUT`,
  `CONFIG_HID_SUPPORT`, `CONFIG_HID` and `CONFIG_HID_XPADNEO`. A missing
  `select` only shows up there. The kernel tree must not be on a file system
  mounted `noexec`.


## Child DOX Index

No child guides are currently needed.
