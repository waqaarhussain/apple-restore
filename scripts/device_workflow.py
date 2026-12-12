"""Detect one USB device, obtain its latest signed IPSW, and request recovery."""
import argparse
import asyncio
import contextlib
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import unquote, urlparse

import requests

RECOVERY_PIDS = {0x1280, 0x1281, 0x1282, 0x1283, 0x1227}


class WorkflowError(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def supported_product(product):
    return bool(re.fullmatch(r"(?:iPhone|iPad|iPod)\d+,\d+", product or "")) or product == "AppleTV5,3"


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)


def recovery_inventory():
    import libusb_package
    import usb.util
    devices = list(libusb_package.find(find_all=True, idVendor=0x05AC))
    try:
        return [device.idProduct for device in devices if device.idProduct in RECOVERY_PIDS]
    finally:
        for device in devices:
            usb.util.dispose_resources(device)


async def detect(expected=None):
    from pymobiledevice3 import usbmux
    from pymobiledevice3.irecv import IRecv
    from pymobiledevice3.lockdown import create_using_usbmux
    try:
        normal = [d for d in await asyncio.wait_for(usbmux.list_devices(), 5) if d.connection_type == "USB"]
    except Exception:
        normal = []
    recovery = recovery_inventory()
    if len(normal) + len(recovery) > 1:
        raise WorkflowError("Connect only ONE Apple USB device, then retry.", 22)
    if recovery:
        try:
            client = IRecv(timeout=5)
        except Exception as error:
            ids = ", ".join(f"05AC:{pid:04X}" for pid in recovery)
            raise WorkflowError(f"Recovery USB access failed for {ids}. Check its driver in Zadig. {error}", 20) from error
        try:
            state = {"product": client.product_type, "ecid": hex(client.ecid),
                     "mode": "recovery" if client.mode.is_recovery else "dfu",
                     "pid": client.device.idProduct if hasattr(client.device, 'idProduct') else recovery[0]}
            if not client.is_image4_supported:
                raise WorkflowError("This automated flow requires an Image4-capable model. Use Apple's official restore tools for this older model.", 23)
        finally:
            client.device.close()
    elif normal:
        try:
            client = await asyncio.wait_for(create_using_usbmux(serial=normal[0].serial,
                                                              connection_type="USB", autopair=True, pair_timeout=45), 60)
            try:
                state = {"product": client.product_type, "ecid": hex(client.ecid),
                         "mode": "normal", "udid": normal[0].serial}
                try:
                    image4 = await client.get_value("", "Image4Supported")
                except Exception as error:
                    raise WorkflowError("Image4 capability could not be read. Unlock / Trust the device or enter recovery and retry.", 24) from error
                if not image4:
                    raise WorkflowError("This older model does not report Image4 support. Use Apple's official restore tools.", 23)
            finally:
                await client.close()
        except WorkflowError:
            raise
        except Exception as error:
            raise WorkflowError(f"Unlock the device and allow USB access / Trust This Computer, then retry. If unavailable, enter recovery using its buttons. {error}", 24) from error
    else:
        raise WorkflowError("No supported device detected. Check USB, unlock the device, and install/open Apple Devices once if its Windows USB support is missing. Recovery-button instructions are in docs/RECOVERY.md.", 21)
    if not supported_product(state["product"]):
        raise WorkflowError(f"{state['product']} is outside this Windows iPhone/iPad/iPod touch/Apple TV HD workflow.", 23)
    if expected and (int(state["ecid"], 0) != int(expected["ecid"], 0) or state["product"] != expected["product"]):
        raise WorkflowError("The connected device changed. Reconnect the originally selected device.", 22)
    return state


def latest_signed(metadata):
    releases = []
    for firmware in metadata.get("firmwares", []):
        version = str(firmware.get("version", ""))
        if firmware.get("signed") is True and re.fullmatch(r"\d+(?:\.\d+)*", version):
            releases.append(firmware)
    if not releases:
        raise WorkflowError("No signed stable IPSW is listed for this exact model.")
    def order(firmware):
        version = tuple(int(part) for part in firmware["version"].split("."))
        return version + (0,) * (5 - len(version)), (firmware.get("releasedate") or ""), firmware["buildid"]
    return max(releases, key=order)


def apple_url(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (host.endswith(".apple.com") or host.endswith(".cdn-apple.com"))


def file_digest(path, algorithm):
    digest = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_firmware(path, state, firmware, algorithm, digest):
    from restore_runner import inspect_ipsw
    if file_digest(path, algorithm) != digest:
        raise WorkflowError("The IPSW checksum did not match. The downloaded file will not be restored.")
    details = inspect_ipsw(path, state["product"])
    if details["version"] != firmware["version"] or details["build"] != firmware["buildid"]:
        raise WorkflowError("The IPSW version/build does not match the selected signed release.")


def download_latest(state, downloads):
    response = requests.get(f"https://api.ipsw.me/v4/device/{state['product']}", params={"type": "ipsw"}, timeout=30)
    response.raise_for_status()
    metadata = response.json()
    if metadata.get("identifier") != state["product"]:
        raise WorkflowError("The firmware catalogue returned a different product identifier.")
    firmware = latest_signed(metadata)
    url = firmware["url"]
    if not apple_url(url):
        raise WorkflowError("The firmware catalogue did not provide an HTTPS Apple download URL.")
    algorithm, digest = "", ""
    for name, field, length in [("sha256", "sha256sum", 64), ("sha1", "sha1sum", 40)]:
        value = str(firmware.get(field) or "").lower()
        if re.fullmatch(r"[0-9a-f]{" + str(length) + r"}", value):
            algorithm, digest = name, value
            break
    if not digest:
        raise WorkflowError("No usable IPSW checksum is available in the catalogue.")
    filename = Path(unquote(urlparse(url).path)).name
    if not filename.lower().endswith(".ipsw"):
        raise WorkflowError("The catalogue did not point to an IPSW file.")
    downloads.mkdir(parents=True, exist_ok=True)
    target = downloads / filename
    print(f"Newest signed release for {state['product']}: {firmware['version']} ({firmware['buildid']})", flush=True)
    print(f"Download destination: {target}", flush=True)
    if target.exists():
        try:
            verify_firmware(target, state, firmware, algorithm, digest)
            print("Reusing the matching, checksum-verified download.", flush=True)
            return target, firmware
        except WorkflowError:
            print("Existing file failed validation. Downloading a verified replacement.", flush=True)
    partial = target.with_suffix(".ipsw.part")
    with requests.get(url, stream=True, timeout=(15, 120)) as response:
        response.raise_for_status()
        if not apple_url(response.url):
            raise WorkflowError("The firmware download redirected outside Apple's HTTPS servers.")
        total = int(response.headers.get("Content-Length") or firmware.get("filesize") or 0)
        received = 0
        last_report = 0.0
        with partial.open("wb") as stream:
            for chunk in response.iter_content(1024 * 1024):
                if not chunk:
                    continue
                stream.write(chunk)
                received += len(chunk)
                if time.monotonic() - last_report >= 2:
                    progress = f"{received * 100 // total}%" if total else f"{received // (1024 * 1024)} MiB"
                    print(f"Downloading IPSW {progress}", flush=True)
                    last_report = time.monotonic()
        if total and received != total:
            raise WorkflowError("The IPSW download ended before the expected file size was received.")
    verify_firmware(partial, state, firmware, algorithm, digest)
    partial.replace(target)
    print("Download complete. Checksum, product, version and build verified.", flush=True)
    return target, firmware


def recheck_signed(state):
    response = requests.get(f"https://api.ipsw.me/v4/device/{state['product']}", params={"type": "ipsw"}, timeout=30)
    response.raise_for_status()
    if not any(f.get("signed") is True and f.get("buildid") == state["build"]
               for f in response.json().get("firmwares", [])):
        raise WorkflowError("The selected build is no longer listed as signed. Restart to choose the newest signed release.")


async def enter_recovery(state):
    from pymobiledevice3.lockdown import create_using_usbmux
    current = await detect(state)
    if current["mode"] != "normal":
        print("The selected device is already in recovery/DFU.")
        return
    print("Requesting recovery. Unlock and tap Trust if requested.", flush=True)
    client = await asyncio.wait_for(create_using_usbmux(serial=current["udid"], connection_type="USB",
                                                       autopair=True, pair_timeout=45), 60)
    try:
        if int(client.ecid) != int(state["ecid"], 0) or client.product_type != state["product"]:
            raise WorkflowError("Device identity changed before the recovery request.")
        await client.enter_recovery()
    finally:
        with contextlib.suppress(Exception):
            await client.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["detect", "download", "enter", "check", "signed"])
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--downloads", type=Path)
    args = parser.parse_args()
    if args.command == "detect":
        state = asyncio.run(detect())
        save_state(args.state, state)
        print(f"Detected {state['product']} | ECID {state['ecid']} | {state['mode']}")
        return 0
    state = json.loads(args.state.read_text(encoding="utf-8-sig"))
    if args.command == "download":
        path, firmware = download_latest(state, args.downloads)
        state.update({"firmware": str(path), "version": firmware["version"], "build": firmware["buildid"]})
        save_state(args.state, state)
    elif args.command == "enter":
        asyncio.run(enter_recovery(state))
    elif args.command == "check":
        current = asyncio.run(detect(state))
        if current["mode"] == "normal":
            raise WorkflowError("The device is still booted normally. Use its recovery buttons and press Enter to retry.", 21)
        print("Recovery device identity verified.")
    elif args.command == "signed":
        recheck_signed(state)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except WorkflowError as error:
        print(str(error), file=sys.stderr)
        sys.exit(error.code)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        sys.exit(1)
