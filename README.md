# Key Remapper

A free, open-source tool for remapping keys on a Windows keyboard —
originally built to work around a physically damaged laptop keyboard
(stuck/ghosting keys sending the wrong character), but useful for anyone
who wants to:

- Work around broken or damaged keyboard keys
- Set up custom gaming key layouts
- Improve accessibility
- Build productivity shortcuts / macros

No compiler, no admin knowledge required beyond following the steps below.
Pure Python, MIT licensed, contributions welcome.

## Features

- **Remap any key to any other key** (`A → B`)
- **Remap a key to a combo** (`M → Ctrl+C`)
- **Turn a key into a macro** that types out text (`F1 → "Hello"`)
- **Disable a key entirely** — the fix for a stuck/ghosting key
- **Two modes:**
  - **Live** — takes effect instantly, no restart, supports combos/macros,
    but only while the app is running
  - **Permanent** — writes single-key/disable mappings straight into
    Windows' own keyboard driver table. Survives restarts. Works even if
    you never open this app again. (Can't do combos/macros — that's a
    Windows limitation, not this app's.)
- Runs in the background / system tray after closing the window
- Settings persist in a local `mappings.json`

## Download (no Python needed)

Grab the latest `KeyRemapper.exe` from the
**[Releases](../../releases)** page. Just run it — no installation, no
dependencies. See [Usage](#usage) below for how to run it correctly.

## Usage

1. **Run `KeyRemapper.exe` as Administrator** (right-click → *Run as
   administrator*, or it'll prompt you automatically thanks to the built-in
   UAC request). This is required for the keyboard hook and registry
   write to work.
2. Click **+ Add mapping**.
3. **Step 1** — click *Capture key*, then press the physical key you want
   to remap.
4. **Step 2** — choose Single key / Key combination / Macro / Disable key,
   then capture the target (or type your macro text).
5. Click **Save**, then flip the switch at the top to turn Live mode on —
   or click **Apply** in the "Make it permanent" section for a mapping
   that survives restarts (single-key/disable mappings only).

## Running from source

```bash
git clone https://github.com/YOUR_USERNAME/key-remapper.git
cd key-remapper
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows PowerShell
pip install -r requirements.txt
python main.py
```

### Building your own .exe

```powershell
pip install pyinstaller
python -m PyInstaller --onefile --windowed --uac-admin --collect-data customtkinter --name KeyRemapper main.py
```

The result is in `dist/KeyRemapper.exe`. (This repo's GitHub Actions
workflow does this automatically for every tagged release — see
`.github/workflows/build.yml`.)

## Known limitations

- **Some games ignore remapped input.** Titles using raw DirectInput/XInput
  polling, or anti-cheat that filters synthetic input, may not respond to
  Live-mode remaps. This is a Windows-level limitation shared by PowerToys,
  AutoHotkey, and every other remapper — not something fixable here.
- **Permanent mode can't do combos or macros** — only simple key-to-key
  swaps and disables (a limitation of Windows' own remap table, not this app).
- **Elevated windows** need this app (or the permanent registry mapping)
  to actually take effect inside them.
- Holding a key down repeats the OS's normal key-repeat, so a held combo
  currently "repeats" the whole combo rather than just the final key.

## How it works (for the curious / for contributors)

- **Live mode** (`engine.py`) uses the [`keyboard`](https://github.com/boppreh/keyboard)
  library's global hook to intercept and rewrite key events in real time.
- **Permanent mode** (`scancode_map.py`) writes to the
  `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Keyboard Layout\Scancode Map`
  registry value — Windows' own built-in remap mechanism (see
  [Microsoft KB245853](https://support.microsoft.com/en-us/topic/keyboard-layouts-doku-map-3fa9a840-1c73-3a25-4425-2e7d1eda6a91)),
  which the OS applies at the keyboard driver level before your desktop
  even loads.

## Contributing

Bug reports, feature requests, and PRs are welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md).

## Safety notes

- Permanent mode edits a system registry key. This app only ever writes
  to the single, documented `Scancode Map` value and can cleanly remove
  it via the **Remove** button — but as with any registry edit, you're
  encouraged to know what you're doing. No warranty is provided (see LICENSE).
- If a permanent mapping ever locks you out of a key you need (e.g. you
  disabled Enter and can't confirm a dialog), boot into Safe Mode or use
  System Restore to undo the registry change, or run
  `scancode_map.remove_permanent()` from a Python shell / the app's Remove
  button, then restart.

## License

MIT — see [LICENSE](LICENSE). Free to use, modify, and redistribute.
