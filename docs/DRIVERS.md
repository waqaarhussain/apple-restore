# Windows USB drivers and Zadig

The automatic flow opens Zadig only when a connected recovery/DFU device cannot be opened. It downloads the official signed Zadig 2.9 executable and checks for a valid Akeo Consulting signature. Only Zadig requests administrator elevation.

## Normal booted devices

Use Apple's USB support supplied by Apple Devices/iTunes. Unlock the iPhone/iPad/iPod touch and accept Trust if asked. Do not replace a normal-mode Apple device's driver with Zadig as a generic detection fix. The recovery connection uses a different Windows device instance.

## Recovery / DFU

1. Check the live Apple USB device diagnostic printed by the launcher. Recovery IDs include **05AC:1280**, **05AC:1281**, **05AC:1282**, **05AC:1283**. DFU commonly appears as **05AC:1227**. Match the current ID of the connected target.
2. In Zadig choose **Options > List All Devices**. Clear **Ignore Hubs or Composite Parents** if shown.
3. Select the connected **Apple Recovery / Recovery Mode / DFU** device with that exact USB ID. If it is a composite device, select its **Composite Parent** rather than Interface 0 or Interface 1.
4. Choose **WinUSB** on the right. If the left driver is usbccgp or another incompatible recovery binding, click **Replace Driver**. Wait for success.
5. Return to the launcher and press Enter. It rechecks USB access and device identity.

Do not select a webcam, keyboard, fingerprint reader, Bluetooth device, hub or unrelated Apple device. If more than one Apple USB device is connected, disconnect the others before starting the automated flow.

The name may lose its Composite Parent suffix after replacement. If the current left driver already says WinUSB, another reinstall may not help. Recheck the live USB ID and use the diagnostic output. Windows may select a different driver when the device changes from DFU to recovery or another recovery stage.

## The recorded Apple TV HD case

The parent was **Apple Mobile Device (Recovery Mode) (Composite Parent)** / **Apple Recovery (iBoot) USB Composite Device**, USB ID **05AC:1281**. Replacing its usbccgp binding with WinUSB enabled Python access. Both child interfaces already used WINUSB. Another boot stage required the parent binding again. That specific ID must not be assumed for every iPhone or iPad.

## Revert a Zadig recovery driver

The change can affect detection in Apple Devices/iTunes. With the selected recovery instance connected:

1. Open Device Manager and locate that same Apple recovery/DFU device. Check its hardware IDs.
2. Open Properties > Driver > Roll Back Driver if available.
3. Otherwise use Update driver > Browse my computer > Let me pick, and choose the original driver if listed. The recorded composite parent used **USB Composite Device** (usbccgp). Other device instances may use a different Apple driver.
4. If the original driver is absent, uninstall only the selected recovery device and remove that device's Zadig driver software when offered. Reconnect it so Windows can reinstall its original driver. Apple Devices/iTunes may need repair if its driver is unavailable.
5. Do not remove unrelated Apple or USB packages. A normal booted device is a separate USB instance.

Sources

- https://zadig.akeo.ie/
- https://github.com/pbatard/libwdi/wiki/Zadig
- https://github.com/pbatard/libwdi/wiki/FAQ
- https://github.com/libusb/libusb/wiki/Windows
