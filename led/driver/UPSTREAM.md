# AYANEO LED driver

The driver is based on Tiago Silva's [ayaneo-leds revision 0be120d](https://github.com/TiPSilva/ayaneo-leds/tree/0be120d0d580363f386a9e51ebf0370d6367f45c), licensed GPL-2.0-or-later. The upstream driver credits [ShadowBlip's ayaneo-platform](https://github.com/ShadowBlip/ayaneo-platform) for the embedded controller's LED protocol.

This adaptation limits the driver to the Air 1S and exposes its combined RGB rings under the name used by the stock Joystick Lights menu. It adds solid color, an on/off control, and a charging indicator. The existing `ayaneo_ec` driver continues to manage the charge controls and fan.
