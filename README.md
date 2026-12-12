# apple-restore

One-command Windows x64 setup for supported iPhones, iPads, iPod touch models and Apple TV HD. Detects one USB device, finds its newest signed stable IPSW, downloads it to **Downloads**, requests recovery, and performs a factory restore.

## Run

Connect one device, then paste into Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/waqaarhussain/apple-restore/main/install.ps1 | iex
```

The guided flow does the following automatically:

1. Installs the isolated Python tools and checks Apple Windows USB support. If missing, opens the official Apple Devices installation page.
2. Detects the exact model and ECID over USB. Unlock and tap Trust if asked.
3. Selects the newest numeric stable version marked signed for that model in the IPSW catalogue.
4. Downloads the IPSW from Apple's HTTPS servers into your Windows Downloads folder. Verifies its checksum, model, version and build. Reuses an existing file only if verification passes.
5. Shows the target and firmware. **Type RESTORE to confirm the factory erase.** Apple Account / Activation Lock requirements still apply.
6. Rechecks signing, requests recovery mode, and verifies the same model/ECID after the transition.
7. Opens Zadig only if recovery USB access needs a driver change, then performs the restore and saves its log.

A device may need unlocking/Trust, a recovery button sequence, or a driver change. Those are shown only as needed. Fully unattended restoration cannot be guaranteed for locked, untrusted, unresponsive, unsupported or faulty devices.

**After filesystem/firmware transfer starts, keep USB and power connected until completion.** An early bootloader reconnect reminder appears only before the restore ramdisk/kernel or filesystem stage. That workaround was verified on the recorded Apple TV HD recovery.

## Supported scope

The automated flow accepts Image4-capable **iPhone, iPad and iPod touch** identifiers and **Apple TV HD (AppleTV5,3 / A1625)** where the underlying client and currently signed firmware support restoration. It validates Image4 support in normal and recovery mode. Older models without it are rejected.

This is not a restore tool for every Apple product. **Mac, Apple Watch, HomePod, AirPods, Vision Pro and Apple TV 4K are outside this Windows workflow.** A downloadable IPSW alone does not establish that this tool can restore a product.

The physical workflow was verified on Apple TV HD. iPhone/iPad/iPod touch automation is implemented against the pinned client's APIs and covered by automated logic checks, but still needs hardware validation on those families. Hardware faults, management restrictions and upstream client limitations can prevent restoration.

## Short guides

- [Recovery buttons and Trust/Windows prerequisites](docs/RECOVERY.md)
- [Zadig, live USB IDs and restoring the original driver](docs/DRIVERS.md)
- [Download validation, early USB reconnect and error logs](docs/TROUBLESHOOTING.md)

## Manual IPSW and diagnostics

The existing file picker remains available for a downloaded signed IPSW:

```powershell
.\Start-Apple-Restore.ps1 -Action Manual
```

Other actions are `Menu`, `Setup`, `USB`, `Drivers` and `Diagnostics`. `Auto`, `Quick` and `Restore` all use the automatic latest-signed flow. An optional `-Ecid 0xYOUR_DEVICE_ECID` adds an explicit target restriction. Multiple connected Apple USB devices cause the automatic flow to stop for selection by disconnecting the others.

When running source files directly, extract the whole repository. The bootstrap normally runs in the existing STA PowerShell window or starts an STA process for the optional Windows picker. Organizational application or PowerShell restrictions may require your approved execution method.

## Installation and storage

Everything is stored under `%LOCALAPPDATA%\AppleTVRestore` for your current Windows account:

- Portable official Astral uv and managed CPython 3.12.16.
- pymobiledevice3 11.75.0, libusb-package 1.0.30.1 and PyUSB 1.3.1.
- The complete Windows Python 3.12 dependency lock with installation hash checks.
- libusb DLL placement and a DLL loading check.
- Signature-checked official Zadig 2.9, only when needed.
- Per-run target/download state, package snapshot and timestamped restore logs.

Completed IPSWs are saved in the Windows Downloads known folder. Partial downloads use `.ipsw.part` until verified. Each bootstrap downloads a fresh toolkit copy and reuses the installed environment. Concurrent toolkit runs are blocked from changing that shared environment. Device identifiers are detected locally and are not saved in the repository. Firmware, local state, logs and downloaded binaries are excluded from git.

## Signing and validation

The toolkit queries the [IPSW Downloads API](https://api.ipsw.me/) for the exact product and checks listed signing status again after download. Apple's signing service makes the authoritative decision during restoration. If a build becomes unsigned, the restore cannot be forced by this launcher. It does not remove Activation Lock or replace Apple's authorization.

Automated checks cover signed stable version selection, product/build/checksum validation, Apple CDN URL validation, verified download reuse, interrupted-file handling and withdrawn-signature rejection. PowerShell parsing is checked on Windows and Linux in GitHub Actions. These checks do not replace a complete physical restore test on each device family.

The original Apple TV HD session succeeded on tvOS 13.4.8 and the latest firmware after switching the recovery composite parent to WinUSB and reconnecting USB at an early bootloader stall. The detailed iTunes logs had shown FDR HTTPS timeouts. The exact cause of the Apple Windows client's timeout was not established.

Sources

- https://github.com/doronz88/pymobiledevice3
- https://doronz88.github.io/pymobiledevice3/latest/cli/restore/
- https://ipswdownloads.docs.apiary.io/
- https://support.apple.com/en-gb/118106
- https://support.apple.com/en-gb/108925
- https://support.apple.com/en-gb/108807
- https://zadig.akeo.ie/
