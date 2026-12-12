# Automatic recovery and manual fallback

The automatic flow identifies the device and downloads its IPSW first. After you type RESTORE, it requests recovery over USB. Unlocking the device, entering its passcode and accepting Trust This Computer may be needed. A disabled, unresponsive, untrusted or USB-restricted device may require its physical recovery buttons.

Keep it attached to the computer during these button sequences. Continue holding past the Apple logo until the recovery computer/cable screen appears. The launcher then checks the same ECID and product again.

| Device | Recovery buttons |
| --- | --- |
| iPhone 8 or later, including SE 2nd/3rd generation | Quickly press Volume Up, quickly press Volume Down, then hold the Side button until recovery appears. |
| iPhone 7 / 7 Plus | Hold Side and Volume Down together until recovery appears. |
| iPhone 6s / SE 1st generation or earlier | Hold Home and Side/Top together until recovery appears. |
| iPod touch 7th generation | Hold Top and Volume Down until recovery appears. |
| iPod touch 6th generation | Hold Home and Top until recovery appears. |
| iPad without a Home button | Quickly press the volume button nearest Top, then the volume button farthest from Top. Hold Top until the recovery screen appears. |
| iPad with a Home button | Hold Home and Top. When the iPad turns off, release Top and keep holding Home until recovery appears. |

For newer or different hardware, follow Apple's current model-specific instructions. If a long download causes a device that was already in recovery to leave recovery, let the download finish. The launcher attempts recovery afterward, or shows the manual fallback.

## Apple TV HD

A booted Apple TV HD may accept the USB recovery request. If it cannot be detected or paired, its remote may be needed. Computer restoration uses mains power and a data USB-C cable. Apple TV 4K has no equivalent USB-C computer restore port and is outside this workflow.

## Recovery and DFU drivers

Recovery and DFU appear as different Windows USB instances. The launcher displays the live VID/PID in its diagnostics. If the device is already in DFU, the client can attempt restore from that state. This launcher does not automate DFU button timing. See [DRIVERS.md](DRIVERS.md).

## Windows prerequisites

Apple's normal USB/usbmux support must be installed and running for discovery and later restore communications. If Apple Mobile Device Service is missing, the launcher opens the official Apple Devices Store page and waits for installation and first launch. If installed but stopped, start the service using Apple Devices/iTunes or Windows Services and rerun. Close the Apple Devices/iTunes UI before the Python restore.

Sources

- https://support.apple.com/en-gb/118106
- https://support.apple.com/en-gb/108925
- https://support.apple.com/en-gb/108807
- https://doronz88.github.io/pymobiledevice3/latest/cli/restore/
