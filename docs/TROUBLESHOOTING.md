# Restore progress and the USB reconnect workaround

## The exact early stall fixed during this session

The terminal showed the following sequence and then remained on the last line:

```text
Sending iBEC ... 100%
device booted into recovery
build-version not yet supported. reconnecting...
waiting for device to reconnect...
```

If that early reconnect wait persists, with no filesystem transfer begun:

1. Leave the restore command running.
2. Leave the Apple TV mains power connected.
3. Unplug ONLY the USB cable from the laptop.
4. Wait five seconds.
5. Reconnect to the SAME USB port.
6. Watch for `iBoot build-version`, `Sending RestoreLogo`, and `Sending RestoreRamDisk`.

This USB reconnect worked in both the successful tvOS 13.4.8 run and the later latest-firmware attempt. The user subsequently confirmed the latest firmware installed and the Apple TV was working. The launcher prints these instructions automatically after an early reconnect wait has lasted 45 seconds. That delay is a reminder threshold, not a restore failure timeout.

A single `build-version not yet supported` message appears before the first version check in the client. Its presence alone does not establish a failed or unsupported bootloader.

If the USB reconnect does not resume output, inspect the current device using the advanced menu USB device diagnostic or a second PowerShell window:

```powershell
Get-CimInstance Win32_PnPEntity |
    Where-Object { $_.PNPDeviceID -like 'USB\VID_05AC*' } |
    Select-Object Name,Status,Service,PNPDeviceID |
    Format-List
```

If the 05AC:1281 composite parent has returned to usbccgp, use the specific steps in [DRIVERS.md](DRIVERS.md). An already installed WinUSB driver does not need repeated replacement.

## Once filesystem transfer begins

At `sending filesystem now`, or during filesystem verification, firmware installation, RecoveryOS transfer, or later FDR processing, KEEP POWER AND USB CONNECTED. The launcher disables its early USB reconnect reminder once filesystem transfer starts. Do not apply the early reconnect workaround during these later stages.

A blank monitor before `Sending RestoreLogo` occurred during bootloader loading. Diagnose using the terminal stage and current USB device detection. A completed filesystem or verification bar is only one stage. Confirm the final client result and the Apple TV booting to setup / Pair Remote.

## USB access errors

- `libusb-1.0 was not found`: run Setup. It copies the DLL next to the isolated Python and adds that directory to this process PATH.
- `No module named usb`: run Setup, which installs PyUSB for the diagnostic.
- `The device has no langid` or `Input/Output Error`: inspect the parent driver and selected recovery instance. Those errors alone do not diagnose hardware failure.
- `Recovery device not found`: confirm power, USB cable, USB port and current mode. A booted Apple TV at setup may not have PID 1281.
- AMDS was stopped for an administrator test during the original troubleshooting. The USB read still failed. It was restarted and running. Stopping the service was not the fix and this launcher does not change it.

## Error 53, error 1109, and FDR

The original iTunes log showed error 53 after the filesystem was written and verified. The detailed chain included `failed to recover FDR data`, `Permissions request failed`, and timed-out HTTPS requests to `https://gg.apple.com/ca/authorize`. Earlier Apple Devices attempts also showed error 1109 and WKMS errors. These describe those particular attempts. They do not establish one universal cause for each error number.

`curl` reported an untrusted root for gg.apple.com. The inspected issuer was Apple's private FDR-DC-SSL-ROOT. That curl result alone did not prove a broken Windows trust store or VPN interception. Do not import an arbitrary root certificate or disable TLS verification as a workaround.

The mandatory VPN remained connected. Windows proxy checks showed direct WinHTTP access and no configured user proxy. The session did not establish why Apple's Windows client timed out while the Python client completed the older restore.

Python still requested Apple signing tickets, and handled restore/FDR traffic through its own client. `FDR connected` alone reports a service connection, not final Apple authorization success. Neither a different client nor an older IPSW removes Apple's signing requirements.

## iBootData traceback

The 13.4.8 Python run printed `KeyError: 'iBootData'`, continued transferring RecoveryOS, and eventually booted to Pair Remote. Record any such error and inspect the final result. Do not assume it is harmless in a different attempt.

## Logs and further diagnosis

The launcher saves each full restore output under `%LOCALAPPDATA%\AppleTVRestore\logs`. The environment's installed package list is saved to `%LOCALAPPDATA%\AppleTVRestore\installed-packages.txt` after Setup. Logs contain device identifiers. Review them before sharing.

For signing-only testing use the advanced signing-only option. Success means Apple returned a signing ticket. It does not prove a later FDR exchange will complete.

## Returning a booted Apple TV to recovery without its remote

Menu option 4 requests recovery through the USB connection. This needs a detectable normal-mode Apple device that permits the request. The pairing/setup state and Windows driver/service configuration can affect it. If it waits for a device or fails pairing, cancel that waiting command and inspect detection. Do not promise recovery entry from every setup state. A working remote and Apple's normal software update path remain available after setup.

Sources

- https://support.apple.com/en-gb/108807
- https://doronz88.github.io/pymobiledevice3/latest/cli/restore/
- https://github.com/doronz88/pymobiledevice3/blob/master/pymobiledevice3/restore/recovery.py
