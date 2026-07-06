"""
Writes Windows' own built-in keyboard remap table (the "Scancode Map"
registry value). This is the real, permanent fix: Windows applies it at
the keyboard driver level, before your desktop even loads, so it:
  - survives restarts
  - works even if this app is never opened again
  - works in games, elevated apps, everywhere - because it's not a hook
    running in some process, it's the OS itself doing the remap

The one limitation: it can only do simple key -> key swaps or disables,
not combos or "type this text" macros (Windows' own table doesn't support
multi-key output from a single physical press). Combos/macros still need
the live app (engine.py) running.

Reference: Microsoft KB245853 "Scan Code Mapper for Windows".
Requires Administrator (writes to HKEY_LOCAL_MACHINE) and a restart to
take effect (also to undo).
"""

import struct
import winreg

REG_PATH = r"SYSTEM\CurrentControlSet\Control\Keyboard Layout"
REG_VALUE = "Scancode Map"

# Maps the `keyboard` library's key names to PS/2 Set-1 scan codes.
# Extended keys (arrows, right ctrl/alt, etc) are prefixed 0xE0 - Windows'
# own format expects those as a single 16-bit value like 0xE048.
SCANCODE_TABLE = {
    "esc": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06,
    "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B,
    "-": 0x0C, "=": 0x0D, "backspace": 0x0E, "tab": 0x0F,
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14, "y": 0x15,
    "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19,
    "[": 0x1A, "]": 0x1B, "enter": 0x1C,
    "left ctrl": 0x1D, "ctrl": 0x1D,
    "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22, "h": 0x23,
    "j": 0x24, "k": 0x25, "l": 0x26,
    ";": 0x27, "'": 0x28, "`": 0x29,
    "left shift": 0x2A, "shift": 0x2A,
    "\\": 0x2B,
    "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32,
    ",": 0x33, ".": 0x34, "/": 0x35,
    "right shift": 0x36,
    "left alt": 0x38, "alt": 0x38,
    "space": 0x39, "caps lock": 0x3A,
    "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E, "f5": 0x3F, "f6": 0x40,
    "f7": 0x41, "f8": 0x42, "f9": 0x43, "f10": 0x44, "f11": 0x57, "f12": 0x58,
    "num lock": 0x45, "scroll lock": 0x46,
    # Extended (E0-prefixed) keys
    "right ctrl": 0xE01D,
    "right alt": 0xE038, "alt gr": 0xE038,
    "insert": 0xE052, "delete": 0xE053,
    "home": 0xE047, "end": 0xE04F,
    "page up": 0xE049, "page down": 0xE051,
    "up": 0xE048, "down": 0xE050, "left": 0xE04B, "right": 0xE04D,
    "windows": 0xE05B, "left windows": 0xE05B, "right windows": 0xE05C,
    "menu": 0xE05D,
}


def _scancode_for(key_name):
    code = SCANCODE_TABLE.get(key_name.lower())
    if code is None:
        raise ValueError(
            f'"{key_name}" isn\'t in the permanent-remap key table yet. '
            "It can still be used with the live/temporary engine."
        )
    return code


def build_blob(pairs):
    """pairs: list of (source_key_name, target_key_name_or_None).
    target=None means disable that key. Returns the binary blob Windows
    expects for the 'Scancode Map' registry value."""
    header = struct.pack("<I", 0)  # version
    header += struct.pack("<I", 0)  # flags
    header += struct.pack("<I", len(pairs) + 1)  # entry count incl. null terminator

    body = b""
    for source, target in pairs:
        src_code = _scancode_for(source)
        dst_code = 0x0000 if target is None else _scancode_for(target)
        # Format per entry: new (target) scancode first, then old (source)
        body += struct.pack("<HH", dst_code, src_code)

    terminator = struct.pack("<I", 0)  # null entry marks the end of the list
    return header + body + terminator


def apply_permanent(mappings):
    """Writes single-key and disabled mappings to the registry.
    Combo/macro mappings are skipped (Windows' table can't express them) -
    returns the list of any that were skipped so the UI can tell the user."""
    pairs = []
    skipped = []

    for m in mappings:
        if not m.get("enabled", True):
            continue
        if m["type"] == "single":
            pairs.append((m["source"], m["target"][0]))
        elif m["type"] == "disabled":
            pairs.append((m["source"], None))
        else:
            skipped.append(m["source"])

    blob = build_blob(pairs)

    key = winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, REG_PATH, 0, winreg.KEY_SET_VALUE)
    try:
        winreg.SetValueEx(key, REG_VALUE, 0, winreg.REG_BINARY, blob)
    finally:
        winreg.CloseKey(key)

    return skipped


def remove_permanent():
    """Deletes the permanent remap table entirely (a restart is still
    needed for the removal to take effect)."""
    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, REG_PATH, 0, winreg.KEY_SET_VALUE)
    try:
        winreg.DeleteValue(key, REG_VALUE)
    except FileNotFoundError:
        pass  # nothing was set, nothing to remove
    finally:
        winreg.CloseKey(key)
