"""
Key Remapper - main GUI.

Flow:
  Main window -> "+ Add mapping" -> popup:
    Step 1: press the key you want to remap (auto-advances once captured)
    Step 2: dropdown - Single key / Key combination / Macro / Disable,
            then capture the target (or type macro text) -> Save.
"""

import ctypes
import queue
import subprocess
import threading

import customtkinter as ctk
from tkinter import messagebox

import capture
import scancode_map
from engine import RemapEngine
from storage import load_mappings, save_mappings
from tray import create_tray_icon

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

TYPE_COLORS = {
    "single": "#6C8CFF",
    "combo": "#B68CFF",
    "macro": "#F5B84C",
    "disabled": "#9AA0AC",
}
TYPE_LABELS = {
    "single": "SINGLE KEY",
    "combo": "COMBO",
    "macro": "MACRO",
    "disabled": "DISABLED",
}
TYPE_DISPLAY_TO_KEY = {
    "Single key": "single",
    "Key combination": "combo",
    "Macro (type text)": "macro",
    "Disable key": "disabled",
}
TYPE_KEY_TO_DISPLAY = {v: k for k, v in TYPE_DISPLAY_TO_KEY.items()}


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class KeyCap(ctk.CTkFrame):
    """Renders a key name like a physical keycap - used everywhere a key
    is shown so the app visually reads as 'a keyboard'."""

    def __init__(self, master, label, color="#3A3F4B", **kwargs):
        super().__init__(master, corner_radius=8, fg_color=color, **kwargs)
        ctk.CTkLabel(
            self, text=label,
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
        ).pack(padx=10, pady=6)


class MappingRow(ctk.CTkFrame):
    def __init__(self, master, mapping, on_edit, on_delete, **kwargs):
        super().__init__(master, corner_radius=12, fg_color="#1D2027", **kwargs)
        self.mapping = mapping
        color = TYPE_COLORS.get(mapping["type"], "#3A3F4B")

        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", padx=12, pady=10)
        KeyCap(left, mapping["source"].upper(), color=color).pack(side="left")

        mid = ctk.CTkFrame(self, fg_color="transparent")
        mid.pack(side="left", padx=10, pady=10, fill="x", expand=True)
        ctk.CTkLabel(
            mid, text=TYPE_LABELS.get(mapping["type"], ""), text_color=color,
            font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            mid, text=self._describe(), text_color="#AAAAAA",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.pack(side="right", padx=12)
        ctk.CTkButton(
            right, text="Edit", width=60, height=28, fg_color="#2A2E38",
            command=lambda: on_edit(mapping),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            right, text="Delete", width=60, height=28, fg_color="#7A2E2E",
            hover_color="#8F3A3A", command=lambda: on_delete(mapping),
        ).pack(side="left")

    def _describe(self):
        m = self.mapping
        if m["type"] == "disabled":
            return "Key does nothing"
        if m["type"] == "macro":
            return f'Types: "{m.get("text", "")}"'
        return " + ".join(t.upper() for t in m.get("target", []))


class AddMappingDialog(ctk.CTkToplevel):
    def __init__(self, master, on_save, existing=None):
        super().__init__(master)
        self.title("Edit mapping" if existing else "New mapping")
        self.geometry("440x460")
        self.resizable(False, False)
        self.configure(fg_color="#14161A")
        self.on_save = on_save

        self.source_key = existing["source"] if existing else None
        self.mtype = existing["type"] if existing else "single"
        self.target_keys = list(existing.get("target", [])) if existing else []
        self.macro_text = existing.get("text", "") if existing else ""

        self._capture_queue = queue.Queue()
        self._capture_handler = None
        self._capture_mode = None  # "source" or "target"
        self._polling = False

        self.transient(master)
        self.grab_set()
        self._build_step1()

    # ---------- STEP 1: capture the source key ----------
    def _build_step1(self):
        self._stop_capture()
        for w in self.winfo_children():
            w.destroy()

        ctk.CTkLabel(self, text="STEP 1", text_color="#6C8CFF",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(pady=(24, 0))
        ctk.CTkLabel(self, text="Press the key you want to remap",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(4, 24))

        self.source_display = ctk.CTkLabel(
            self, text=(self.source_key.upper() if self.source_key else "—"),
            font=ctk.CTkFont(family="Consolas", size=30, weight="bold"),
        )
        self.source_display.pack(pady=6)

        self.capture_btn = ctk.CTkButton(self, text="Capture key",
                                          command=self._start_capture_source)
        self.capture_btn.pack(pady=16)

        self.next_btn = ctk.CTkButton(
            self, text="Next →", width=140,
            state="normal" if self.source_key else "disabled",
            command=self._build_step2,
        )
        self.next_btn.pack(side="bottom", pady=24)

    def _start_capture_source(self):
        self.capture_btn.configure(text="Press any key…")
        self._capture_mode = "source"
        self._capture_handler = capture.hook_capture(self._capture_queue, once=True)
        self._start_polling()

    # ---------- STEP 2: choose what it becomes ----------
    def _build_step2(self):
        self._stop_capture()
        for w in self.winfo_children():
            w.destroy()

        ctk.CTkLabel(self, text="STEP 2", text_color="#6C8CFF",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(pady=(24, 0))
        ctk.CTkLabel(self, text=f'"{self.source_key.upper()}" should become…',
                     font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(4, 16))

        self.type_var = ctk.StringVar(value=TYPE_KEY_TO_DISPLAY.get(self.mtype, "Single key"))
        ctk.CTkOptionMenu(
            self, values=list(TYPE_DISPLAY_TO_KEY.keys()),
            variable=self.type_var, command=lambda _v: self._render_detail(),
        ).pack(pady=6)

        self.detail_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.detail_frame.pack(pady=16, fill="both", expand=True)
        self._render_detail()

        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(side="bottom", pady=24)
        ctk.CTkButton(nav, text="← Back", fg_color="#2A2E38",
                      command=self._build_step1).pack(side="left", padx=8)
        ctk.CTkButton(nav, text="Save", command=self._save).pack(side="left", padx=8)

    def _render_detail(self):
        for w in self.detail_frame.winfo_children():
            w.destroy()
        mtype = TYPE_DISPLAY_TO_KEY[self.type_var.get()]

        if mtype in ("single", "combo"):
            self.target_display = ctk.CTkLabel(
                self.detail_frame,
                text=" + ".join(k.upper() for k in self.target_keys) or "—",
                font=ctk.CTkFont(family="Consolas", size=18),
            )
            self.target_display.pack(pady=6)
            hint = ("Press one key" if mtype == "single"
                    else "Press the modifiers then the key, e.g. Ctrl then C")
            ctk.CTkLabel(self.detail_frame, text=hint, font=ctk.CTkFont(size=11),
                         text_color="#888").pack()
            row = ctk.CTkFrame(self.detail_frame, fg_color="transparent")
            row.pack(pady=10)
            ctk.CTkButton(row, text="Capture", width=90,
                          command=self._start_capture_target).pack(side="left", padx=4)
            ctk.CTkButton(row, text="Clear", width=70, fg_color="#2A2E38",
                          command=self._clear_target).pack(side="left", padx=4)

        elif mtype == "macro":
            self.macro_entry = ctk.CTkEntry(self.detail_frame, width=300,
                                             placeholder_text="Text to type")
            self.macro_entry.insert(0, self.macro_text)
            self.macro_entry.pack(pady=10)

        elif mtype == "disabled":
            ctk.CTkLabel(self.detail_frame, text="This key will do nothing.",
                         font=ctk.CTkFont(size=12), text_color="#888").pack(pady=10)

    def _start_capture_target(self):
        self.target_keys = []
        self._refresh_target_display()
        self._capture_mode = "target"
        self._capture_handler = capture.hook_capture(self._capture_queue, once=True)
        self._start_polling()

    def _clear_target(self):
        self.target_keys = []
        self._refresh_target_display()

    def _refresh_target_display(self):
        if hasattr(self, "target_display") and self.target_display.winfo_exists():
            self.target_display.configure(
                text=" + ".join(k.upper() for k in self.target_keys) or "—"
            )

    # ---------- shared capture polling ----------
    def _start_polling(self):
        if not self._polling:
            self._polling = True
            self.after(50, self._poll_capture)

    def _poll_capture(self):
        try:
            key = self._capture_queue.get_nowait()
        except queue.Empty:
            self.after(50, self._poll_capture)
            return

        if self._capture_mode == "source":
            self.source_key = key
            self.source_display.configure(text=key.upper())
            self.capture_btn.configure(text="Capture key")
            self.next_btn.configure(state="normal")
            self._polling = False
        elif self._capture_mode == "target":
            if key not in self.target_keys:
                self.target_keys.append(key)
            self._refresh_target_display()
            # keep listening so combos (e.g. Ctrl then C) can be built up
            self._capture_handler = capture.hook_capture(self._capture_queue, once=True)
            self.after(50, self._poll_capture)

    def _stop_capture(self):
        capture.unhook_capture(self._capture_handler)
        self._capture_handler = None
        self._polling = False

    def _save(self):
        mtype = TYPE_DISPLAY_TO_KEY[self.type_var.get()]
        mapping = {"source": self.source_key, "type": mtype, "enabled": True}

        if mtype in ("single", "combo"):
            if not self.target_keys:
                messagebox.showerror("Missing target", "Capture at least one target key first.")
                return
            mapping["target"] = self.target_keys
        elif mtype == "macro":
            text = self.macro_entry.get()
            if not text:
                messagebox.showerror("Missing text", "Type the text this key should produce.")
                return
            mapping["text"] = text

        self._stop_capture()
        self.on_save(mapping)
        self.destroy()

    def destroy(self):
        self._stop_capture()
        super().destroy()


class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Key Remapper")
        self.geometry("560x640")
        self.configure(fg_color="#14161A")

        self.mappings = load_mappings()
        self.engine = RemapEngine()
        self.tray_icon = None

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(16, 8))
        ctk.CTkLabel(header, text="Key Remapper",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")

        self.status_var = ctk.StringVar(value="Stopped")
        ctk.CTkLabel(header, textvariable=self.status_var,
                     font=ctk.CTkFont(size=13)).pack(side="right", padx=6)
        self.toggle_switch = ctk.CTkSwitch(header, text="", command=self._toggle_engine)
        self.toggle_switch.pack(side="right")

        if not is_admin():
            ctk.CTkLabel(
                self,
                text="⚠ Not running as Administrator — some apps/games may not respond to remaps.",
                text_color="#F5B84C", font=ctk.CTkFont(size=12),
            ).pack(fill="x", padx=16, pady=(0, 8))

        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=8)

        ctk.CTkButton(
            self, text="+  Add mapping", height=44,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._open_add_dialog,
        ).pack(fill="x", padx=16, pady=(16, 8))

        perm_row = ctk.CTkFrame(self, fg_color="#1D2027", corner_radius=12)
        perm_row.pack(fill="x", padx=16, pady=(0, 16))
        info = ctk.CTkFrame(perm_row, fg_color="transparent")
        info.pack(side="left", padx=14, pady=12, fill="x", expand=True)
        ctk.CTkLabel(info, text="Make it permanent", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(
            info,
            text="Bakes single-key/disable mappings into Windows itself.\nSurvives restarts, works even if this app never runs again.",
            font=ctk.CTkFont(size=11), text_color="#888", justify="left",
        ).pack(anchor="w")
        btns = ctk.CTkFrame(perm_row, fg_color="transparent")
        btns.pack(side="right", padx=14, pady=12)
        ctk.CTkButton(btns, text="Apply", width=80, command=self._apply_permanent).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Remove", width=80, fg_color="#2A2E38",
                      command=self._remove_permanent).pack(side="left", padx=4)

        self._refresh_list()

    def _refresh_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.mappings:
            ctk.CTkLabel(
                self.list_frame,
                text="No mappings yet.\nTap 'Add mapping' to remap your first key.",
                text_color="#888", justify="center",
            ).pack(pady=60)
            return

        for m in self.mappings:
            MappingRow(self.list_frame, m, on_edit=self._edit_mapping,
                       on_delete=self._delete_mapping).pack(fill="x", pady=6)

    def _open_add_dialog(self):
        AddMappingDialog(self, on_save=self._save_mapping)

    def _edit_mapping(self, mapping):
        AddMappingDialog(self, on_save=self._save_mapping, existing=mapping)

    def _save_mapping(self, mapping):
        self.mappings = [m for m in self.mappings if m["source"] != mapping["source"]]
        self.mappings.append(mapping)
        save_mappings(self.mappings)
        self._refresh_list()
        if self.engine.active:
            self.engine.start(self.mappings)  # reload live

    def _delete_mapping(self, mapping):
        if not messagebox.askyesno("Remove mapping",
                                    f'Remove the mapping for "{mapping["source"].upper()}"?'):
            return
        self.mappings = [m for m in self.mappings if m["source"] != mapping["source"]]
        save_mappings(self.mappings)
        self._refresh_list()
        if self.engine.active:
            self.engine.start(self.mappings)

    def _toggle_engine(self):
        if self.toggle_switch.get():
            self.engine.start(self.mappings)
            self.status_var.set("Active")
        else:
            self.engine.stop()
            self.status_var.set("Stopped")

    def _apply_permanent(self):
        if not is_admin():
            messagebox.showerror(
                "Administrator required",
                "Making mappings permanent edits a system registry key and "
                "needs Administrator rights. Close the app and reopen it "
                "as Administrator, then try again.",
            )
            return
        try:
            skipped = scancode_map.apply_permanent(self.mappings)
        except Exception as e:  # registry/permission errors, unknown keys, etc.
            messagebox.showerror("Couldn't apply", str(e))
            return

        msg = ("Applied! Restart your PC for this to take effect.\n"
               "After that, these mappings work at the Windows level, "
               "even if this app is never opened again.")
        if skipped:
            msg += ("\n\nNote: combo/macro mappings for "
                    f"{', '.join(k.upper() for k in skipped)} were skipped - "
                    "Windows' permanent table only supports single-key remaps "
                    "and disables. Those will keep working via the live "
                    "toggle above instead.")
        if messagebox.askyesno("Applied", msg + "\n\nRestart now?"):
            subprocess.run(["shutdown", "/r", "/t", "0"])

    def _remove_permanent(self):
        if not is_admin():
            messagebox.showerror(
                "Administrator required",
                "Removing the permanent mappings needs Administrator rights. "
                "Close the app and reopen it as Administrator, then try again.",
            )
            return
        try:
            scancode_map.remove_permanent()
        except Exception as e:
            messagebox.showerror("Couldn't remove", str(e))
            return
        if messagebox.askyesno(
            "Removed",
            "Permanent mappings cleared. Restart your PC for this to take "
            "effect.\n\nRestart now?",
        ):
            subprocess.run(["shutdown", "/r", "/t", "0"])

    def _on_close(self):
        self.withdraw()
        if self.tray_icon is None:
            self.tray_icon = create_tray_icon(on_open=self._restore, on_quit=self._quit)
            threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _restore(self):
        self.after(0, self.deiconify)

    def _quit(self):
        self.engine.stop()
        if self.tray_icon:
            self.tray_icon.stop()
        self.after(0, self.destroy)


if __name__ == "__main__":
    app = MainWindow()
    app.mainloop()
