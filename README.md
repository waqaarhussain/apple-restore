# apple-restore

One-command Windows setup for restoring the USB-C Apple TV HD (A1625 / AppleTV5,3).

## Run

Paste this into a normal Windows PowerShell window:

```powershell
irm https://raw.githubusercontent.com/waqaarhussain/apple-restore/main/install.ps1 | iex
```

It downloads the whole toolkit, installs the Python environment and USB libraries, opens an IPSW file picker, detects the connected Apple TV HD, and checks USB access. No GitHub login, separate Python install, or menu selection is needed.

The remaining steps are shown as needed:

1. Select a signed **AppleTV5,3 IPSW** in the file picker. [Download choices](https://ipsw.me/AppleTV5,3/).
2. Connect mains power and a data USB-C cable. Close iTunes and Apple Devices.
3. If USB access fails, Zadig downloads and opens automatically. Choose **Options > List All Devices**, show composite parents, select **Apple Mobile Device (Recovery Mode) (Composite Parent)** with **USB ID 05AC:1281**, then replace **usbccgp** with **WinUSB**. Press Enter in the launcher after the driver installer finishes. If already using WinUSB, follow the diagnostics shown. [Driver details and rollback](docs/DRIVERS.md).
4. Check the firmware and detected device, then type **RESTORE** to erase and start.
5. If it stalls at the EARLY `waiting for device to reconnect` stage, the launcher reminds you after 45 seconds to leave mains power connected, unplug only USB from the laptop for five seconds, and reconnect to the same port. The 45 seconds is a reminder threshold. [Progress and troubleshooting](docs/TROUBLESHOOTING.md).

**After filesystem transfer starts, keep USB and power connected through completion.** The early reconnect reminder disables at that stage. Confirm the Apple TV boots to setup / Pair Remote after the restore finishes.

Run this when you need another restore. A working device does not need to be erased to test the installer.

## Recovery entry

If the Apple TV is already booted into setup, the launcher offers **R** to request recovery over USB. Disconnect other Apple USB devices before using that option. It needs Windows to detect the booted device and the device to permit the request. A device that cannot be detected or paired may require its remote or further diagnosis.

The launcher identifies recovery-mode Apple TV HD using its USB hardware information and extracts the ECID automatically. There is no saved personal device identifier. It rejects multiple recovery-mode Apple TV HD devices and uses the detected ECID explicitly for the restore.

## What it installs

Everything is stored under `%LOCALAPPDATA%\AppleTVRestore` in your current Windows account:

- Portable uv from the official Astral release.
- Managed CPython 3.12.16 and an isolated environment.
- pymobiledevice3 11.75.0, libusb-package 1.0.30.1 and PyUSB 1.3.1.
- The complete Windows Python 3.12 dependency lock, installed with hash verification.
- The libusb DLL next to Python, with PATH set for the launcher process and a DLL loading check.
- Official Zadig 2.9, downloaded only when needed and checked for a valid Akeo Consulting signature before opening with administrator elevation.
- A separate timestamped log for every restore and an installed package snapshot.

Each bootstrap run downloads a fresh toolkit copy. Existing Python environments and logs are reused. Keep the main launcher under your normal account; Zadig requests its own elevation. The installer runs the downloaded launcher in the current STA PowerShell window, or starts an STA window when needed for the Windows file picker. Organizational application controls and PowerShell restrictions may still prevent execution.

## Advanced use

The normal command starts the guided restore directly. If you extracted the source ZIP, you can open `Start-Apple-Restore.cmd` or use:

```powershell
.\Start-Apple-Restore.ps1 -Action Menu
.\Start-Apple-Restore.ps1 -Action Setup
.\Start-Apple-Restore.ps1 -Action Diagnostics
.\Start-Apple-Restore.ps1 -Action Signing
```

An optional `-Ecid 0xYOUR_DEVICE_ECID` restricts detection to that device. Signing-only testing requests Apple signing tickets without flashing. Cancelling the picker starts no restore. Firmware, logs and downloaded binaries are excluded from git.

## Recorded recovery and validation

During the 12 December 2026 recovery session, Apple Devices/iTunes failed with 53/1109. The detailed iTunes log included timed-out FDR HTTPS requests. The alternative client restored tvOS 13.4.8 and later the user confirmed the latest-firmware attempt also installed and the Apple TV was working. A WinUSB composite-parent binding and USB-only reconnect at the early bootloader stall were needed. The exact cause of iTunes' network timeout was not established.

The wrapper's firmware validation, reminder behaviour and PowerShell parsing are checked separately. The new one-command Windows flow still needs a complete run on physical hardware. The dependency lock was generated for this toolkit; the original session's full transitive package snapshot was unavailable.

This toolkit is for Apple TV HD. Apple TV 4K has no equivalent USB-C computer restore port. Apple signing and restore services are still required.

Sources

- https://github.com/doronz88/pymobiledevice3
- https://doronz88.github.io/pymobiledevice3/latest/cli/restore/
- https://github.com/astral-sh/uv
- https://zadig.akeo.ie/
- https://github.com/libusb/libusb/wiki/Windows
- https://support.apple.com/en-gb/108807
