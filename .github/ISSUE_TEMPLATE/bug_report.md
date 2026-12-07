---
name: Bug report
about: Report a bug

---

## Version of xpadneo
<!-- Please let us know the version number of xpadneo, either the one shown
     during install (preferred) or the one you downloaded (releases).

     Some of the following checklists help us understand common usage patterns
     and user environments. Not all items are required for technical analysis. -->

## Controller Model
<!-- Please identify your controller model. -->

- [ ] Xbox One S controller
- [ ] Xbox Elite 2 controller
- [ ] Xbox Series X|S controller
- [ ] Other:

### Connection mode

- [ ] Bluetooth connection
- [ ] USB cable (not yet supported by xpadneo)
- [ ] Xbox Dongle connection (not yet supported by xpadneo)

## Installed Software
<!-- Some software may interfere with functionality or detection, or may
     introduce unwanted side-effects. Please check which software you're
     running. -->

- [ ] Anti-Micro (may affect button mappings)
- [ ] OpenRGB (may mess up mappings and rumble stability)
- [ ] Steam Input (enabled by default via Steam Desktop client)
- [ ] Steam Link (usually via Raspberry Pi or other micro computers)
- [ ] devices with QMK firmware (may affect udev rules, similar to OpenRGB)
- [ ] netstick (shares input devices via network similar to Steam Link)
- [ ] xboxdrv (user-space gamepad driver, not used for Bluetooth)
- [ ] xone (kernel-space gamepad driver for using USB or the Xbox Dongle)
- [ ] xow (obsolete user-space driver for using the wireless Xbox Dongle)
- [ ] Nobara Linux (you will most likely have to report your bug there because it uses a custom version of xpadneo)

## Protocol Information
<!-- This helps us identifying the problematic software layer and running
     the tools may improve your bug report. If you don't have some of the
     tools, simply skip those tests. -->

Please help us identify at which layer the problem can be found if you want
to report mapping errors or if the controller fails to be detected:

- [ ] Steam Proton games are having issues
- [ ] Steam Linux-native games are having issues
  - [ ] I don't use Steam or did not try
- [ ] games running through Lutris, wine and/or Bottles are having issues
  - [ ] I don't use Lutris, Bottles, wine or did not try
- [ ] Linux-native games are having issues
  - [ ] I don't use native games or did not try
- [ ] Other software is having issues (describe software and issues below)
- [ ] Running `evtest` is showing issues (describe the issues below)
  - Keep in mind that `BTN_NORTH` and `BTN_WEST` are intentionally swapped
- [ ] Running `jstest` is showing issues (describe the issues below)
  - [ ] I don't have this tool or don't know how to use it
- [ ] Running `gamepad-tool` is showing issues (post console output below)
  - [ ] I don't have this tool

Please describe how it is failing below in the next sections.

## Severity / Impact
<!-- Give us some impression of the importance of this bug report. You can
     easily check these after submitting the bug report. -->

- [ ] I've read the docs and the bug reporting instructions
- [ ] I've applied the latest firmware update to the controller
- [ ] I've tried disabling or running without above mentioned software
- [ ] It does not work at all
- [ ] It used to work in a previous version
- [ ] It mostly works but sometimes it doesn't
- [ ] I found a work-around
- [ ] I probably didn't figure it all out but it's too early to give up
- [ ] I don't know how to ... <!-- describe below -->
- [ ] It's too complicated
- [ ] Fantastic work but ... <!-- describe below -->
- [ ] I can code and I want to help

## Describe the Bug
<!-- A clear and concise description of what the bug is. -->


## Steps to Reproduce
<!-- Steps to reproduce the behavior: -->


## Expected Behavior
<!-- A clear and concise description of what you expected to happen. -->


## Screenshots / GIFs / Videos
<!-- If applicable, add screenshots or screen recordings to help explain
     your problem. -->


## System Information
<!-- Please add at least the following outputs: -->

<!-- Paste the output below the line prepended with # -->
```console
# uname -a

```

<!-- Paste the output below the line prepended with # -->
```console
# dmesg -H | egrep -i 'bt|bluetooth|hci|l2cap|att|xbox|045e|hid|input|xpadneo|module|lockdown|secure' | tee xpadneo-dmesg.txt

```

<!-- If you installed xpadneo via DKMS, paste the output below the line prepended with # -->
```console
# dkms status

```

## Controller and Bluetooth Information
<!-- Also follow these steps to create addition information
     about your Bluetooth dongle and connection: -->

<!-- First, disconnect the controller. -->

<!-- Run `sudo timeout 90 btmon | tee xpadneo-btmon.txt` and connect the controller, we will collect logs for up to 90 seconds but you can press ctrl+c to stop early. The sudo command may ask for a password, prepare to enter it. No characters will be shown during typing your password. -->

<!-- If btmon (above) produces no output at all, also include:
     - bluetoothctl list
     - rfkill list
     - systemctl status bluetooth --no-pager
-->

<!-- Run `lsusb` and pick the device number of your dongle. -->

<!-- Run `lsusb -v -s## | tee xpadneo-lsusb.txt` where `##` is the device
     number picked in the previous step -->

<!-- Attach the resulting files, do not bundle the files into a single
     archive. If some files are too big, gzip them individually. Drag
     and drop the files below. -->


## Additional Context
<!-- Add any other context about the problem here. -->
