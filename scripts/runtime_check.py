"""Small file-based commands avoid Windows PowerShell native quote conversion."""
import ctypes
import ctypes.util
import sys
from importlib.metadata import version

if sys.argv[1] == "version":
    print(version("pymobiledevice3"))
elif sys.argv[1] == "library":
    import libusb_package
    print(libusb_package.get_library_path() or "")
elif sys.argv[1] == "load":
    path = ctypes.util.find_library("libusb-1.0")
    if not path:
        raise RuntimeError("libusb DLL missing from PATH")
    ctypes.CDLL(path)
    print("libusb DLL loaded successfully")
