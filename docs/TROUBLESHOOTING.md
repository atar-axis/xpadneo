<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

## Troubleshooting

### Gamepad Does Not Connect Properly

#### High Latency or Lost Button Events with Bluetooth LE

**Affected models:** Xbox controllers using Bluetooth LE (Xbox Series X\|S or later)

While using new Xbox Series X\|S controller, you may experience laggy or choppy input, also button presses may be
lost or delayed. This problem only affects Bluetooth LE controllers, the older models are not affected by these
settings even if you think you may see such a problem.

A proper solution is still missing but we isolated it to the Bluetooth LE connection parameters for latency and
intervals. The bluez developers say that the connected device should suggest the best settings, the bluez daemon only
ships sensible default settings. It looks like the new Xbox controllers do not properly suggest their preferred
connection parameters, some BLE mice show the same problem. You can work around it by changing the bluez defaults
instead. This change is not recommended by the bluez developers but as long as you only use a very specific set of BLE
devices, this change should be fine.

The controller uses 100 Hz internally for its protocol, so we decided to use intervals of 8.75..11.25ms. Each tick is
1.25ms, so we end up with `MinConnectionInterval=7` and `MaxConnectionInterval=9`. If you already use a similar
work-around for other devices, you may need to adjust your settings to the proper bounds, i.e. do not increase the
min value, do not lower the max value.

Edit the following file and restart the Bluetooth service or reboot:
```
# /etc/bluetooth/main.conf
[LE]
MinConnectionInterval=7
MaxConnectionInterval=9
ConnectionLatency=0
```

References:

* https://www.novelbits.io/ble-connection-intervals/
* https://github.com/bluez/bluez/issues/156
* https://wiki.archlinux.org/title/Bluetooth_mouse#Mouse_lag


#### Only Three Bluetooth LE Controllers Connect at the Same Time

Xbox Wireless Controllers using Bluetooth LE request the shortest possible connection interval of 7.5 ms. With three
such controllers connected, some adapters (e.g., Intel AX211) have no air time left for scanning: The fourth controller
is never discovered, and no other Bluetooth device can be discovered either. As soon as one controller disconnects, the
waiting controller connects.

As a work-around, you can raise the connection interval of the already connected controllers at runtime. Units are
1.25 ms, so `16` to `24` means 20 to 30 ms which was reported as the best balance between latency and scanning:

```bash
# list connections and their handles
hcitool con
# raise the interval for each LE connection handle
sudo hcitool lecup --handle <handle> --min 16 --max 24 --latency 0 --timeout 500
```

This setting is lost when the controller reconnects, and longer intervals add input latency. xpadneo does not change
Bluetooth connection parameters itself. See <https://github.com/atar-axis/xpadneo/issues/634> for the full analysis.


#### Incompatible Bluetooth Chip Set

Some chip sets, e.g. the CSR 85xx or Intel AX200 (and variants like 3xxx), do have problems when you try to reconnect
the gamepad.

Some chip sets may need additional driver firmware to work correctly. Try installing
`linux-firmware` from your distribution.

See below, if this happens since a firmware upgrade of the controller.

The chip set can also affect rumble while input works fine: With one adapter, rumble was reported to lag behind and to
keep running after the game had stopped it, and another adapter fixed this in the same setup. See
[BT Dongles](https://atar-axis.github.io/xpadneo/#bt-dongles) for adapters tested by users.


#### Gamepad Connects and Immediately Disconnects since Firmware Upgrade

After upgrading the controller firmware, it is essential to fully remove/forget the device from your Bluetooth device
list, then reboot to ensure a clean state, then re-pair the controller.

Reference:

* https://github.com/atar-axis/xpadneo/issues/439


#### Gamepad Asks for a PIN During Pairing

A user found that with genuine Xbox controllers, the fix is often to use an external USB dongle instead of the internal
chip set for pairing the controller (recommended to try first).

If it still asks for a PIN, try `0000` to connect the controller. It should happen just once.

Some third-party controllers and clones will still show the issue on later connects. The issue should be reported to
the Bluez project to fix it, we only provide a work-around here.

To work around the issue, this solution was found. It may affect other devices and reduces security, use at your own
risk:

```ini
# /etc/bluetooth/input.conf

[General]
UserspaceHID=true
ClassicBondedOnly=false
LEAutoSecurity=false
```

Reference:

* https://github.com/atar-axis/xpadneo/issues/262#issuecomment-1913918332


### Gamepad Is Connected but Did not Rumble

If the gamepad does connect but it doesn't rumble, then most probably the wrong driver is loaded,
or the gamepad is quirky and doesn't fully support the protocol. Your kernel may also be missing the `uhid` module
which is needed by all Bluetooth LE devices for input capabilities because the bluez daemon will handle HID data in
user-space. Most distributions include  `uhid` but if in doubt, ask your distribution kernel maintainers.

Check the output of `zgrep UHID /proc/config.gz` to check whether your kernel has uhid support. This is only required
for Xbox controllers with firmware 5.x or higher.

Check the output of the `dmesg` command to see whether xpadneo was loaded and logged your
gamepad.

If another in-kernel driver binds the gamepad before xpadneo is loaded, the udev rules installed by xpadneo will rebind
the device to the correct driver. This is expected, but can make the first connection less deterministic because the
device is briefly bound to the other driver first. Loading xpadneo early during boot avoids the rebind path for already
paired controllers:

```bash
# /etc/modules-load.d/xpadneo.conf
hid_xpadneo
```


### Gamepad Has Quirks (i.e., wrong rumble behavior)

You may want to try several combinations of quirk flags added to the module parameters.
See [Configuration](https://atar-axis.github.io/xpadneo/#configuration) and `modinfo hid-xpadneo`
for more information. You may also want to use the hidraw testing utility which bypasses the
driver and let's you try different combination of parameters. The utility is located at
`misc/examples/c_hidraw`.


### Gamepad Does not Connect at All, Runs A Reconnect Loop, or Immediately Disconnects

Check whether ERTM was disabled (see above). Also, some newer models use a different Bluetooth protocol "Bluetooth
low energy" (BLE) which you may accidentally have disabled. Check the following settings in `/etc/bluetooth/main.conf`:
```
[General]
ControllerMode = dual
JustWorksRepairing = confirm
```


#### Controller Keeps Blinking After Pairing

**Affected models:** Xbox controllers using Bluetooth LE (Xbox Series X\|S or later), mostly with older firmware

Bluez reports the controller as paired and connected, but its LED keeps blinking fast and it sends no input. After
about 150 seconds, the controller drops the connection and forgets the new key, so every reconnect fails with `PIN or
Key Missing`. This was reported on Raspberry Pi with the internal adapter, and on desktop systems with USB adapters.

The controller considers the bond incomplete because bluez does not distribute identity information unless LE privacy
is enabled. Enable it together with the connection parameters from above:

```
# /etc/bluetooth/main.conf
[General]
Privacy = device
JustWorksRepairing = confirm

[LE]
MinConnectionInterval = 7
MaxConnectionInterval = 9
ConnectionLatency = 0
ConnectionSupervisionTimeout = 200
```

Then restart the Bluetooth service, remove the failed pairing (`bluetoothctl remove <MAC>`), and pair and trust the
controller again. Some users needed `JustWorksRepairing = always` instead. `Privacy = device` may prevent pairing some
unrelated devices: temporarily remove the line to pair such devices.

If the controller still keeps blinking, add per-device connection parameters to the pairing information while the
Bluetooth service is stopped, then start it again and connect the controller:

```
# /var/lib/bluetooth/<ADAPTER_MAC>/<CONTROLLER_MAC>/info
[ConnectionParameters]
MinInterval=6
MaxInterval=6
Latency=0
Timeout=300
```

Pressing the pairing button of the controller wipes its key, and pairing again rewrites this file, so you need to add
the section again after each new pairing. Updating the controller firmware (see
[Firmware Update / Flashing Instructions](https://atar-axis.github.io/xpadneo/#firmware-update--flashing-instructions))
usually makes this work-around unnecessary.

See <https://github.com/atar-axis/xpadneo/issues/449> for the full analysis.


#### Xbox Wireless Controller

The newest wireless controllers from Microsoft (Xbox One and Xbox Series X\|S) are known to cause a reconnect loop and
not pairing with Bluez. There are some specific workarounds:

- Plug your controller to a Windows 10 computer via a USB cord. Download
  the [Xbox Accessories application](https://xbox.com/accessories-app). When launching the app, it should ask you to
  update the firmware of the controller. When it's done, your controller should work just fine with any Linux system.
  - If you paired your controller to your linux computer before updating the firmware, and the controller is still not
    connecting properly after the firmware update, try removing the bluetooth device and re-pairing through the usual
    process.
- If it didn't work, you can try these two workarounds:
  - Use a Windows 10 computer *on the same Bluetooth adapter* to pair with the controller. It must absolutely be on the
    same Bluetooth adapter, i.e. the same computer (can be inside a virtual machine with Bluetooth passthrough) if it's
    an internal Bluetooth adapter, or the same Bluetooth dongle. Then, you can get the pairing keys and install them
    within your Linux Bluetooth system.
    - After pairing the controller on Windows, refer to
      [the steps on the ArchLinux wiki](https://wiki.archlinux.org/title/Bluetooth#Extracting_on_Windows) for
      extracting the pairing keys from Windows.
    - Reboot the computer and try connecting.
    - If this fails, try removing the Xbox controller and re-pairing through the usual process.
  - Update to a newer kernel. Kernel 5.13 and higher might have patched a fix.
  - Use a different Bluetooth stack. Xbox controllers work fine with Fluoride (the bluetooth stack from Android).
    Sadly, it's hard to install on another Linux, and Bluez is the only stack easily provided on most Linux
    distributions.
- If none of these options worked, or you can't try them, then the only solution is to plug the controller using a USB
  cord. The controller then uses the GIP protocol instead of HID, which xpadneo does not support, so the default
  controller driver is used instead of xpadneo.


### Gamepad Cannot Be Turned Off by Software and Reconnects

Closing the Bluetooth connection from the computer, e.g. with `bluetoothctl disconnect`, does not turn an Xbox
controller off. The controller stays switched on and tries to connect again. With an Xbox One S controller (model
1708), it was reported to reconnect immediately, which also wakes up a suspended system if the Bluetooth adapter is
allowed to do that.

xpadneo cannot change this. It is a HID driver and neither sees nor controls the Bluetooth connection. The controllers
do have a command to power them off, but only in the GIP protocol, which they use with a USB cable or the wireless
dongle, and not via Bluetooth.

The controller turns off

- if you hold the Xbox logo button for about six seconds, or
- by itself after 15 minutes without input.

If the controller wakes up your system from suspend, disable the wake-up capability of the Bluetooth adapter.

Reference:

* https://github.com/atar-axis/xpadneo/issues/540


### Gamepad Battery Is Missing in sysfs

xpadneo registers a battery as `/sys/class/power_supply/xpadneo_battery_*` once the controller sends its battery level
in a HID report. The first report usually arrives one or two seconds after connecting, sometimes up to ten seconds, so
the battery always shows up with a delay.

Controllers with Bluetooth LE firmware may not send this report at all. They report the battery level through the
Bluetooth battery service instead, which is handled by the bluez daemon and never reaches xpadneo. For these
controllers, there is no battery in sysfs and no `battery registered` message in the kernel log. This was seen with an
Xbox Series X|S controller using firmware 5.23.

The battery level is still available from bluez, and desktop environments usually show it through UPower:

```bash
# use the Bluetooth address of your controller
bluetoothctl info 11:22:33:44:55:66 | grep Battery
busctl --system get-property org.bluez /org/bluez/hci0/dev_11_22_33_44_55_66 org.bluez.Battery1 Percentage
upower -d
```

Scripts that read the battery level from sysfs need to read it from bluez or UPower for these controllers. If bluez
does not show a battery, check that its battery plugin is not disabled (`bluetoothd --noplugin=battery`).

Reference:

* https://github.com/atar-axis/xpadneo/issues/643


### Gamepad Axes Have Phantom Input, Erratic Behavior, or Triggers Get Stuck

If you observe some of these issues, this is usually a problem with deadzones:

- Triggers get stuck when randomly pressing and depressing them
- Camera or character drift when releasing an axis
- Your hardware degrades and software deadzones become too small

It depends on your situation and setup to decide what your preferred way of fixing is.

xpadneo supports a high precision mode which you can activate via a module parameter. It defaults to off. It is called
`disabled_deadzones`, and when you enable it, xpadneo won't allow the kernel to process any deadzone handling. This is
useful if you run games that properly implement circular deadzones or need very high precision movement. Most Windows
games running via Proton belong to this category. Sometimes, you still need to adjust the settings in game to balance
precision and phantom inputs.

If you stick with the default behavior, the kernel implement deadzones. But this is a very simple implementation and is
based just on absolute axis values instead of center point distance (circular). If you want to or need to use bigger
deadzones, you most likely want to use the deadzone implementation of Proton or games.

This problem will also affect the triggers. One user reported that an emulator didn't properly work until the deadzones
had been adjusted in the emulator, see: https://github.com/atar-axis/xpadneo/issues/474

Finally, over time, most controllers will start to drift slightly. We cannot fix this in the driver because we should
not increase deadzones to arbitrarily high values for all users. Use the game or kernel settings instead to increase
the deadzone. Controllers that use contact-less sensors (hall effect, MR, AMR, or TMR sensors) are usually not
affected.

If neither the game nor the kernel offers a suitable deadzone, [xmorpheo](https://xpadneo.github.io/xmorpheo/) can
apply a deadzone or response curve per axis to the controller before any game or driver sees the input, including
games in Proton that read the device through `hidraw`.


### Gamepad Axes Are Swapped, Seemingly Unresponsive or Strange Behavior

If you observe this problem with `jstest`, `systemsettings joystick` (KDE) or `jstest-gtk`, there's usually nothing
to do as these test programs use the old `joydev` API while most (modern) games use the `evdev` API. Some emulators,
tho, use the `joydev` API and do not respect the axes naming from `evdev`. In this case, please run the following
command to correct the axes mapping for the js interface.

Older native Linux games, especially most native Unity games, are known to use a broken internal mapping on top of
the `joydev` API. Before trying `jscal`, run the Windows version of the game via Proton instead: In Steam, open the
game properties, enable "Force the use of a specific Steam Play compatibility tool" and select a Proton version.
Users reported that this fixes the mapping, and Proton often performs better than old native builds anyway.

If you still need to fix the `joydev` mapping, first query the current mapping:

```bash
jscal -q /dev/input/js0
```

This prints the current mapping as a `-u` argument in the format
`-u <number of axes>,<axis codes>,<number of buttons>,<button codes>`. The number of axes and buttons depends on the
controller model and the xpadneo version, e.g., current versions expose 9 axes including the profile axis (code `33`).
`jscal` refuses a mapping with a different number of axes or buttons, so keep both counts and the button codes exactly
as printed, and only move axes codes `3,4` (right stick) in front of code `2` (left trigger). With 9 axes, the result
looks like this:

```bash
jscal -u 9,0,1,3,4,2,5,16,17,33,<buttons from jscal -q> /dev/input/js0
```

Explanation: `-u` sets the mapping for `9` axes to axes codes `0,1,3,4,...`, followed by the number of buttons and
their button codes. This only remaps the `joydev` API, **not** the `evdev` API. Making this change may have unexpected
consequences for applications using both APIs.

**IMPORTANT:** Now test all your axes to collect calibration data. You can then use the following command to store the
settings permanently:

```bash
sudo jscal-store /dev/input/js0
```

If the gamepad does not restore the mapping after disconnecting and reconnecting it, i.e., your distribution doesn't
ship a proper udev rule for that, you may want to add the this udev rule, then reboot (see also
`/misc/examples/udev-rules/99-xpadneo-joydev.rules`):

```bash
# /etc/udev/rules.d/99-xpadneo-joydev.rules
KERNEL=="js*", ACTION=="add", DRIVERS=="xpadneo", RUN+="/usr/bin/jscal-restore %E{DEVNAME}"
```

From now on, connecting the gamepad should restore the values from /var/lib/joystick/joystick.state. If you messed up,
simply remove your gamepad from the file and start over.

Please check, if `jscal-restore` is really in `/usr/bin`, otherwise use the correct path, found by running:

```bash
type -p jscal-restore
```

**IMPORTANT NOTE:** The Chrome gamepad API (used for Stadia and other browser games) is a hybrid user of both the
`joydev` and the `evdev` API bit it uses a hard-coded axes mapping for each controller model. Thus, when you run the
above commands, the API will be confused and now shows the problem you initially tried to fix. To use the Chrome
gamepad API, you'd need to revert that settings. There is currently no known work-around.
