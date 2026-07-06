# Contributing

Thanks for considering it — this started as a fix for one broken laptop
keyboard, so there's a lot of room to make it better for everyone else.

## Reporting a bug

Please include:
- What key(s) are affected and what mapping type you used (single/combo/macro/disabled)
- Whether you're using Live mode, Permanent mode, or both
- Windows version, and whether you were running as Administrator
- The exact error message/traceback if there was one

## Suggesting a feature

Open an issue describing the use case, not just the feature - "I want X
so that Y" helps more than "add X."

## Submitting a change

1. Fork the repo, create a branch off `main`
2. Keep changes focused - one fix/feature per PR is much easier to review
3. Test it actually running on Windows before opening the PR (this app is
   Windows-only by nature - the keyboard hook and registry writes don't
   apply anywhere else)
4. Describe what you tested in the PR description

## Good first contributions

- Adding more keys to the scan code table in `scancode_map.py` (numpad
  keys, media keys, etc. aren't all covered yet)
- Handling key auto-repeat more precisely in `engine.py`
- A "panic hotkey" to instantly disable all mappings if one goes wrong
- macOS/Linux support would need a different engine backend entirely -
  big undertaking, but very welcome if someone wants to tackle it
