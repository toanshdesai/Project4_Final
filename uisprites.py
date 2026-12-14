"""Loads the small pictures used by the menus: upgrade icons, stars, medals, the logo.

All of them live on one image, assets/ui.png, and assets/ui.json says where each
one sits on it: {"sprites": {"name": [x, y, width, height]}} in art pixels.
(Both files are written by art/src/ui_art.js.)

    import uisprites
    icon = uisprites.get("icon_gps", 3)      # a pygame Surface 3x bigger, or None
    if icon:
        screen.blit(icon, (20, 20))

Pixel art must be made bigger by whole numbers only (2x, 3x, 4x) and without
smoothing, or the pixels turn blurry. pygame.transform.scale does exactly that.

Nothing here ever raises an error. If a file or a name is missing, get() returns
None and the caller draws something plain instead.
"""

import json
from pathlib import Path

import pygame

ASSETS = Path(__file__).parent / "assets"

_sheet = None       # the whole ui.png, loaded once
_boxes = {}         # name -> (x, y, w, h) on the sheet
_tried = False      # so a missing file is only looked for once
_cache = {}         # (name, scale) -> [surface, was it converted for the display?]


def _load():
    """Read ui.json and ui.png the first time anything is asked for."""
    global _sheet, _boxes, _tried
    if _tried:
        return
    _tried = True
    try:
        boxes = json.loads((ASSETS / "ui.json").read_text())["sprites"]
        sheet = pygame.image.load(str(ASSETS / "ui.png"))
        _boxes = {name: tuple(int(v) for v in box) for name, box in boxes.items()}
        _sheet = sheet
    except Exception:
        _sheet, _boxes = None, {}


def _display_ready():
    """True once pygame.display.set_mode has been called."""
    try:
        return pygame.display.get_init() and pygame.display.get_surface() is not None
    except Exception:
        return False


def names():
    """Every sprite name on the sheet (an empty list if the files are missing)."""
    _load()
    return sorted(_boxes)


def size(name, scale=3):
    """The (width, height) in screen pixels that get(name, scale) would have, or None."""
    _load()
    if _sheet is None or name not in _boxes:
        return None
    try:
        scale = max(1, int(scale))
    except Exception:
        return None
    _, _, w, h = _boxes[name]
    return (w * scale, h * scale)


def get(name, scale=3):
    """The sprite as a Surface, `scale` times bigger with hard pixel edges, or None if missing."""
    try:
        _load()
        if _sheet is None or name not in _boxes:
            return None
        scale = max(1, int(scale))
        key = (name, scale)
        if key not in _cache:
            x, y, w, h = _boxes[name]
            small = _sheet.subsurface(pygame.Rect(x, y, w, h))
            _cache[key] = [pygame.transform.scale(small, (w * scale, h * scale)), False]
        entry = _cache[key]
        # convert_alpha makes drawing faster, but it only works once a window exists.
        if not entry[1] and _display_ready():
            entry[0] = entry[0].convert_alpha()
            entry[1] = True
        return entry[0]
    except Exception:
        return None
