# Air 1S joystick lights during sleep

With Joystick Lights set to Off, can both rings stay dark on battery, turn red when a charger is connected during sleep, and go dark again when it is removed? The Air 1S implementations reviewed do not expose that combination.

## What the device did

Both trials began unplugged below the 90% charging limit. The kernel journal confirmed entry into s2idle, the driver's selected action, and one resume after each test. The owner observed the rings directly throughout.

| Driver action at suspend | On battery | Plugged in during sleep | Unplugged again during sleep |
| --- | --- | --- | --- |
| Turn both rings off and retain control | Dark | Dark | Dark |
| Turn both rings off and release control to firmware without resetting the color | Breathing | Red | Breathing |

The screen stayed asleep through both charger changes in both trials. Charging while awake still turned the rings red in the first trial. These tests cover this Air 1S and firmware version 2.22_S20.

## How other software handles it

**HueSync 3.10.1** offers OEM Default, Keep, and Off as separate suspend choices. It writes the kernel driver's `suspend_mode` attribute when available. Its direct AYANEO implementation releases control for OEM, takes control and disables the rings for Off, or leaves the current output alone for Keep. HueSync also listens for Steam battery events while running. That callback does not program a charging rule into the sleeping Air 1S. [Suspend selector](https://github.com/honjow/HueSync/blob/f6d65f83a3d1f1b7213b3e8a01e3b2ed995eda42/src/components/suspendMode.tsx#L19-L23) · [Kernel interface](https://github.com/honjow/HueSync/blob/f6d65f83a3d1f1b7213b3e8a01e3b2ed995eda42/py_modules/huesync.py#L248-L272) · [AYANEO sleep handler](https://github.com/honjow/HueSync/blob/f6d65f83a3d1f1b7213b3e8a01e3b2ed995eda42/py_modules/led/ayaneo_led_device_ec.py#L1092-L1114) · [Steam battery callback](https://github.com/honjow/HueSync/blob/f6d65f83a3d1f1b7213b3e8a01e3b2ed995eda42/src/util/acStateManager.ts#L15-L35)

**The ayaneo-platform Linux driver** documents that Off and Keep ignore charger changes during suspend. OEM gives the firmware control of sleep and charging indications. An Air 1S owner reported getting the HueSync suspend selector working on Bazzite. That report verifies suspend control, but provides no test of connecting and disconnecting power while asleep. [Driver documentation](https://github.com/ShadowBlip/ayaneo-platform/blob/eb849d5deabe70fde004f67349fa281af322a499/README.md#suspend_mode) · [Bazzite Air 1S report](https://github.com/ublue-os/bazzite/issues/2040)

**Other hardware and software.** HueSync has a dedicated charging-during-sleep flag for the ASUS ROG Ally's HID controller. Its AYANEO backend exposes no equivalent. Handheld Companion's AYANEO code handles Windows power and session events and switches both rings together. AYANEO documents AYASpace color, breathing-cycle and battery-level effects on the Air 1S. The product documentation does not establish that these can switch autonomously on charger changes during suspend. [HueSync ASUS command](https://github.com/honjow/HueSync/blob/f6d65f83a3d1f1b7213b3e8a01e3b2ed995eda42/py_modules/led/asus_led_device_hid.py#L12-L68) · [Handheld Companion power handler](https://github.com/Valkirie/HandheldCompanion/blob/7fb25e03855b1a86e7f2c23120387b5447118732/HandheldCompanion/Devices/AYANEO/AYANEODevice.cs#L107-L132) · [Ring controls](https://github.com/Valkirie/HandheldCompanion/blob/7fb25e03855b1a86e7f2c23120387b5447118732/HandheldCompanion/Devices/AYANEO/AYANEODeviceCEc.cs#L166-L187) · [AYANEO Air 1S product documentation](https://www.ayaneo.com/product/AYANEOAIR1S.html#:~:text=RGB%20Joystick%20Light%20Effect)

A demonstrated Air 1S AYASpace setting or a vendor-documented firmware command that controls the two sleep indications independently would justify another trial.
