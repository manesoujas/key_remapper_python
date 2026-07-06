"""
Tray icon so the app can run in the background after minimizing, per the
original requirement. Drawn programmatically (no image asset needed).
"""

import pystray
from PIL import Image, ImageDraw


def _make_icon_image():
    img = Image.new("RGB", (64, 64), "#14161A")
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((8, 20, 56, 44), radius=6, outline="#6C8CFF", width=3)
    for x in range(14, 50, 8):
        draw.rectangle((x, 26, x + 4, 38), fill="#6C8CFF")
    return img


def create_tray_icon(on_open, on_quit):
    menu = pystray.Menu(
        pystray.MenuItem("Open", lambda: on_open()),
        pystray.MenuItem("Quit", lambda: on_quit()),
    )
    return pystray.Icon("keyremapper", _make_icon_image(), "Key Remapper", menu)
