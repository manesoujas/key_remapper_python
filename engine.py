"""
Applies key mappings system-wide using the third-party `keyboard` library
(pip install keyboard). This replaces the old C++ WH_KEYBOARD_LL hook -
`keyboard` already wraps that Win32 API for us, so there's nothing to compile.

Must be run as Administrator for remaps to take effect inside elevated
windows (some games, installers, Task Manager, etc) - same limitation any
key remapper (PowerToys, AutoHotkey) has, it's a Windows restriction, not
something this app can work around.
"""

import keyboard


class RemapEngine:
    def __init__(self):
        self.active = False
        # source_key -> ("remap" | "hotkey", handle_or_None) for clean teardown
        self._handles = {}

    def start(self, mappings):
        """(Re)applies the full mapping list. Safe to call again to reload
        after an edit while already running."""
        if self.active:
            self.stop()
        for m in mappings:
            if m.get("enabled", True):
                self._apply_one(m)
        self.active = True

    def stop(self):
        for source, (kind, handle) in list(self._handles.items()):
            try:
                if kind == "remap":
                    keyboard.unremap_key(source)
                elif kind == "hotkey":
                    keyboard.remove_hotkey(handle)
            except (KeyError, ValueError):
                pass  # already gone, nothing to clean up
        self._handles.clear()
        self.active = False

    def _apply_one(self, mapping):
        source = mapping["source"]
        mtype = mapping["type"]

        if mtype == "single":
            target = mapping["target"][0]
            keyboard.remap_key(source, target)
            self._handles[source] = ("remap", None)

        elif mtype == "combo":
            combo = "+".join(mapping["target"])
            handle = keyboard.add_hotkey(
                source, lambda c=combo: keyboard.send(c), suppress=True
            )
            self._handles[source] = ("hotkey", handle)

        elif mtype == "macro":
            text = mapping.get("text", "")
            handle = keyboard.add_hotkey(
                source, lambda t=text: keyboard.write(t), suppress=True
            )
            self._handles[source] = ("hotkey", handle)

        elif mtype == "disabled":
            # Hotkey with a no-op action, suppressed - the key press vanishes.
            handle = keyboard.add_hotkey(source, lambda: None, suppress=True)
            self._handles[source] = ("hotkey", handle)
