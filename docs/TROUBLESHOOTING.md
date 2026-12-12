# Detection, download and restore troubleshooting

## Device detection

Connect only one Apple USB device. Use a data-capable cable. A booted iPhone/iPad/iPod touch may need unlocking and Trust This Computer. Windows needs the normal Apple USB support and a running Apple Mobile Device Service. The launcher opens Apple's Store page if that service is missing. A locked or unresponsive device may need [recovery buttons](RECOVERY.md).

Normal-mode discovery uses USB/usbmux. Recovery/DFU uses direct USB access through libusb. If recovery access fails, the launcher opens [Zadig instructions](DRIVERS.md). A driver change cannot resolve every cable, USB-port or hardware issue.

Models outside iPhone/iPad/iPod touch/Apple TV HD, and models without Image4 support, are rejected. Macs, Apple Watch, HomePod, AirPods, Vision Pro and Apple TV 4K are outside this Windows workflow. Passing one device's firmware to another model is rejected.

## Firmware download

The catalogue query uses the exact product identifier. The launcher selects the highest numeric version marked signed, excluding beta labels. It downloads from an HTTPS Apple CDN URL into the Windows Downloads known folder, including a redirected Downloads folder where Windows reports one.

The download is written as `.ipsw.part`. Only after checksum, BuildManifest model, version and build checks pass is it renamed to `.ipsw`. An existing download is reused only after the same checks. An interrupted partial file is safely replaced on the next run. Apple signing status is rechecked before requesting recovery, and Apple remains authoritative during the restore itself.

If no signed stable file or checksum is available, or the network/API fails, the flow stops. Downloading alone does not erase or reboot the device. If a long download causes a device already in recovery to leave recovery, finish the download and follow the recovery request/button instructions.

## Early bootloader reconnect stall

The recovered Apple TV HD stalled at this sequence:

```text
Sending iBEC ... 100%
device booted into recovery
build-version not yet supported. reconnecting...
waiting for device to reconnect...
```

If this EARLY wait persists, keep the command running and keep external/mains power connected if used. Unplug only USB from the computer, wait five seconds, and reconnect to the same port. This cleared the recorded Apple TV HD stall. Check whether Windows selected a different recovery driver if access remains blocked.

The launcher prints the reminder after an early reconnect wait lasts 45 seconds. This is a reminder threshold, not proof of failure. The message disables when restore ramdisk/kernel transfer or filesystem transfer begins. **Keep USB and power connected during filesystem writing, verification, firmware updates, RecoveryOS transfer and later restore processing.**

A single `build-version not yet supported` message is logged before the first version check. Its presence alone does not establish a loop. A completed transfer bar alone is only one stage. Confirm the final client result and the device booting to Hello/setup or Pair Remote.

## Errors and logs

- DLL missing / no module named usb. Run Setup again. The installer supplies the DLL and PyUSB and tests DLL loading.
- No langid / USB Input/Output Error. Inspect the current recovery instance and driver. These messages alone do not establish hardware failure.
- Multiple devices. Disconnect other Apple USB devices. An optional explicit ECID is checked as an additional restriction.
- Identity changed after download. Reconnect the originally detected device. The flow does not switch to another target automatically.
- Pairing or recovery request failed. Unlock and Trust where possible, otherwise use the physical recovery buttons. The launcher does not bypass passcodes, Trust or Activation Lock.
- Restore failure. Keep the log and inspect the final error before repeating an erase.

Each restore log is saved to `%LOCALAPPDATA%\AppleTVRestore\logs`. Detection/download state is under `state`; package versions are saved in `installed-packages.txt`. These local files include device identifiers, so review them before sharing. The launcher prevents concurrent toolkit runs from modifying the shared environment.

## Recorded Apple TV recovery

The initial Apple Devices/iTunes attempts failed with 53/1109. The detailed iTunes chain included `failed to recover FDR data`, `Permissions request failed`, and timed-out HTTPS requests to `https://gg.apple.com/ca/authorize`. A Python restore completed on 13.4.8 and the user subsequently confirmed the latest firmware installed and the Apple TV was working.

The private FDR certificate issuer meant curl's untrusted-root result alone did not prove broken Windows trust or VPN interception. Do not import arbitrary root certificates or disable TLS verification. The required VPN stayed connected and the exact reason the Apple Windows client timed out was not established. Stopping Apple Mobile Device Service was tested and did not resolve the USB access failure.

The older Python run printed `KeyError: 'iBootData'`, continued installing RecoveryOS and booted to setup. That observed outcome does not prove the same traceback is harmless on another model. `FDR connected` reports a service connection, not final restore success.
