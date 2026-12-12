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


def inspect_ipsw(path, product=None):
    from device_workflow import supported_product
    with zipfile.ZipFile(path) as archive:
        manifest = plistlib.loads(archive.read("BuildManifest.plist"))
    products = manifest.get("SupportedProductTypes", [])
    if product is not None and (not supported_product(product) or product not in products):
        raise ValueError("The IPSW does not support the selected device model.")
    if not any(supported_product(item) for item in products):
        raise ValueError("This IPSW is outside the supported iPhone/iPad/iPod touch/Apple TV HD workflow.")
    return {"product": product, "supported_products": products,
            "version": manifest.get("ProductVersion"), "build": manifest.get("ProductBuildVersion")}


def usb_check():
    import asyncio
    from device_workflow import detect
    state = asyncio.run(detect())
    print("USB device accessible:", state["product"], state["ecid"], state["mode"])


def run_restore(firmware, ecid, log_directory, product):
    details = inspect_ipsw(firmware, product)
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
    early_bootloader = True
    with log_path.open("w", encoding="utf-8") as log:
        log.write(json.dumps(details) + "\n")
        try:
            while True:
                try:
                    line = messages.get(timeout=1)
                except queue.Empty:
                    if waiting_since and not prompted and early_bootloader and not filesystem_started:
                        if time.monotonic() - waiting_since >= 45:
                            notice = (
                                "\nEARLY USB RECONNECT WAIT\n"
                                "If the latest restore line is still waiting for device to reconnect,\n"
                                "leave this window running. Keep external power connected, if used.\n"
                                "Unplug ONLY USB from the laptop, wait five seconds, then reconnect\n"
                                "to the SAME port. This cleared the recorded Apple TV HD recovery stall.\n"
                                "If Windows has switched the recovery parent back to usbccgp,\n"
                                "use Zadig for the currently connected recovery USB ID. See docs/DRIVERS.md.\n"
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
                if any(stage in lower for stage in ("sending restoreramdisk", "sending restorekernelcache", "waiting for device to connect for restored")):
                    early_bootloader = False
                    waiting_since = None
                if "sending filesystem now" in lower:
                    filesystem_started = True
                    waiting_since = None
                    print("\nFilesystem transfer started. KEEP POWER AND USB CONNECTED.\n", flush=True)
                if "waiting for device to reconnect" in lower and early_bootloader and not filesystem_started:
                    if waiting_since is None:
                        waiting_since = time.monotonic()
                        prompted = False
                elif "build-version not yet supported" not in lower:
                    waiting_since = None
            exit_code = process.wait()
        except KeyboardInterrupt:
            # Ctrl+C reaches the child in the same console. Allow it to close first.
            print("\nCancellation requested. Keep external power connected, if used.", flush=True)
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
        print("Confirm the device has booted to Hello / setup (Pair Remote on Apple TV).")
        print("A completed transfer bar alone does not confirm the complete restore.")
    return exit_code


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("firmware", type=pathlib.Path)
    inspect.add_argument("--product")
    commands.add_parser("usb-check")
    restore = commands.add_parser("restore")
    restore.add_argument("firmware", type=pathlib.Path)
    restore.add_argument("--ecid", required=True)
    restore.add_argument("--product", required=True)
    restore.add_argument("--logs", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        print(json.dumps(inspect_ipsw(args.firmware, args.product)))
        return 0
    if args.command == "usb-check":
        usb_check()
        return 0
    return run_restore(args.firmware, args.ecid, args.logs, args.product)


if __name__ == "__main__":
    sys.exit(main())
