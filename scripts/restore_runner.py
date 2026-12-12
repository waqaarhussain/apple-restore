"""Run the installed restore CLI, log its output, and explain early USB stalls."""
import argparse
import datetime
import json
import pathlib
import plistlib
import queue
import subprocess
import sys
import threading
import time
import zipfile


def inspect_ipsw(path):
    with zipfile.ZipFile(path) as archive:
        manifest = plistlib.loads(archive.read("BuildManifest.plist"))
    if "AppleTV5,3" not in manifest.get("SupportedProductTypes", []):
        raise ValueError("This toolkit requires an AppleTV5,3 IPSW for Apple TV HD.")
    return {"product": "AppleTV5,3", "version": manifest.get("ProductVersion"),
            "build": manifest.get("ProductBuildVersion")}


def usb_check():
    import ctypes
    import ctypes.util
    import libusb_package
    import usb.util
    library = ctypes.util.find_library("libusb-1.0")
    if not library:
        raise RuntimeError("libusb DLL was not found on PATH.")
    ctypes.CDLL(library)
    device = libusb_package.find(idVendor=0x05AC, idProduct=0x1281)
    if device is None:
        raise RuntimeError("Apple recovery device 05AC:1281 was not found.")
    try:
        descriptor = device.ctrl_transfer(0x80, 0x06, 0x0300, 0, 255, timeout=5000)
        identifier = device.serial_number
        print("Descriptor read succeeded:", list(descriptor))
        if "CPID:7000" not in identifier or "BDID:34" not in identifier:
            raise ValueError("The recovery device does not match the Apple TV HD hardware.")
        print("Device identifier:", identifier)
    finally:
        usb.util.dispose_resources(device)


def run_restore(firmware, ecid, log_directory):
    details = inspect_ipsw(firmware)
    print("Selected firmware:", json.dumps(details), flush=True)
    log_directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    log_path = log_directory / ("restore-" + stamp + ".log")
    print("Restore log:", log_path, flush=True)
    command = [sys.executable, "-u", "-m", "pymobiledevice3", "-v", "restore", "update",
               "--ecid", ecid, "--erase", "--ipsw", str(firmware)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace", bufsize=1)
    messages = queue.Queue()

    def read_output():
        try:
            for line in process.stdout:
                messages.put(line)
        finally:
            messages.put(None)

    threading.Thread(target=read_output, daemon=True).start()
    waiting_since = None
    prompted = False
    filesystem_started = False
    with log_path.open("w", encoding="utf-8") as log:
        log.write(json.dumps(details) + "\n")
        try:
            while True:
                try:
                    line = messages.get(timeout=1)
                except queue.Empty:
                    if waiting_since and not prompted and not filesystem_started:
                        if time.monotonic() - waiting_since >= 45:
                            notice = (
                                "\nEARLY USB RECONNECT WAIT\n"
                                "If the latest restore line is still waiting for device to reconnect,\n"
                                "leave this window running and leave Apple TV mains power connected.\n"
                                "Unplug ONLY USB from the laptop, wait five seconds, then reconnect\n"
                                "to the SAME port. This worked during the recorded recovery.\n"
                                "If Windows has switched the recovery parent back to usbccgp,\n"
                                "follow docs/DRIVERS.md to bind only 05AC:1281 to WinUSB.\n"
                                "Use this step only at this early wait.\n\n")
                            print(notice, flush=True)
                            log.write(notice)
                            log.flush()
                            prompted = True
                    continue
                if line is None:
                    break
                print(line, end="", flush=True)
                log.write(line)
                log.flush()
                lower = line.lower()
                if "sending filesystem now" in lower:
                    filesystem_started = True
                    waiting_since = None
                    print("\nFilesystem transfer started. KEEP POWER AND USB CONNECTED.\n", flush=True)
                if "waiting for device to reconnect" in lower and not filesystem_started:
                    if waiting_since is None:
                        waiting_since = time.monotonic()
                        prompted = False
                elif "build-version not yet supported" not in lower:
                    waiting_since = None
            exit_code = process.wait()
        except KeyboardInterrupt:
            # Ctrl+C reaches the child in the same console. Allow it to close first.
            print("\nCancellation requested. Keep the Apple TV powered.", flush=True)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait()
            return 130
    print("\nRestore process exit code:", exit_code)
    print("Saved log:", log_path)
    if exit_code:
        print("Restore reported an error. Check the last log lines before retrying.")
    else:
        print("Confirm the Apple TV has booted to setup / Pair Remote on the monitor.")
        print("A completed transfer bar alone does not confirm the complete restore.")
    return exit_code


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("firmware", type=pathlib.Path)
    commands.add_parser("usb-check")
    restore = commands.add_parser("restore")
    restore.add_argument("firmware", type=pathlib.Path)
    restore.add_argument("--ecid", required=True)
    restore.add_argument("--logs", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        print(json.dumps(inspect_ipsw(args.firmware)))
        return 0
    if args.command == "usb-check":
        usb_check()
        return 0
    return run_restore(args.firmware, args.ecid, args.logs)


if __name__ == "__main__":
    sys.exit(main())
