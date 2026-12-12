# Zadig driver setup and rollback

The guided restore opens Zadig when USB access fails. You can also open it from advanced menu option 2. It downloads the official signed Zadig 2.9 executable, checks its Authenticode signer, and opens it with elevation. Only the driver installer needs administrator access. Leave the launcher running as your normal Windows account.

## Install WinUSB for the recovery parent

1. Connect mains power and a data-capable USB-C cable to the Apple TV HD.
2. Close iTunes and Apple Devices before starting the Python restore.
3. In Zadig choose Options > List All Devices.
4. Clear Options > Ignore Hubs or Composite Parents if that setting is present.
5. Select **Apple Mobile Device (Recovery Mode) (Composite Parent)**. Some installations label it **Apple Recovery (iBoot) USB Composite Device**.
6. Verify **USB ID 05AC 1281**. The composite parent has no Interface 0 or Interface 1 suffix.
7. The left side shows the current driver. With **usbccgp** on the left, choose **WinUSB** on the right and click **Replace Driver**.
8. Wait for the success dialog. Return to the launcher and press Enter to retry its USB test, or use advanced menu option 3.

After replacement, the name can become **Apple Mobile Device (Recovery Mode)** without the Composite Parent suffix. If the left side already says WinUSB, another reinstall is unnecessary.

Do not select a webcam, fingerprint reader, Bluetooth device, USB hub, keyboard, Interface 0, or Interface 1. In the recovered session both child interfaces already used WINUSB. Replacing the composite parent was what allowed Python to read the recovery identifier.

Windows selected usbccgp again when the device changed boot stages. Reopening Zadig and replacing that new recovery parent binding let the restore continue. Check the live USB ID and current driver every time. This is separate from the USB reconnect workaround below.

## Restore iTunes detection afterward

Changing the composite parent can prevent iTunes from detecting recovery mode. To revert it while that recovery instance is connected:

1. Open Device Manager and find the Apple recovery device under Universal Serial Bus devices.
2. Confirm its hardware ID is USB\\VID_05AC&PID_1281.
3. Open Properties > Driver > Roll Back Driver if available.
4. Otherwise choose Update driver > Browse my computer > Let me pick from a list. Select the original **USB Composite Device** driver if listed.
5. If the original driver is absent, uninstall only this selected Apple recovery device and select the checkbox to remove its Zadig driver software. Reconnect USB so Windows can choose the system driver. Do not delete unrelated Apple or USB driver packages.
6. Repeat the USB device diagnostic to confirm the parent service is usbccgp.

These steps apply to the selected recovery instance. The normal booted device may have a different USB ID and binding.

Sources

- https://zadig.akeo.ie/
- https://github.com/pbatard/libwdi/wiki/Zadig
- https://github.com/pbatard/libwdi/wiki/FAQ
- https://github.com/libusb/libusb/wiki/Windows
