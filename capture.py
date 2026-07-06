"""
Capturing keys for the UI. Runs on the `keyboard` library's own listener
thread, so results are pushed into a queue.Queue and the GUI polls that
queue on its own thread via `after()` - this avoids touching Tkinter
widgets from a background thread, which isn't safe.
"""

import keyboard


def hook_capture(q, once=True):
    """Hooks global key-down events and pushes each key name into q.
    If once=True, automatically unhooks itself after the first key
    (used for capturing a single source key). If once=False, the caller
    is responsible for calling unhook_capture() when done (used for
    capturing multiple keys for a combo)."""
    state = {}

    def _handler(event):
        if event.event_type == keyboard.KEY_DOWN:
            q.put(event.name)
            if once:
                keyboard.unhook(state["handler"])

    state["handler"] = _handler
    keyboard.hook(_handler, suppress=True)
    return _handler


def unhook_capture(handler):
    if handler is None:
        return
    try:
        keyboard.unhook(handler)
    except (KeyError, ValueError):
        pass  # already unhooked
