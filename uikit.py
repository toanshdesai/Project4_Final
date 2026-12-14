"""Shared look for every screen: colours, fonts, and a few drawing helpers.

Everything on screen uses these so the game looks like one thing:
  - the colours come from assets/art.json (the same file the pixel art uses)
  - boxes have square corners and a 3-pixel dark edge
  - text is drawn without smoothing, so it stays as crisp as the pixel art
"""

import json
from pathlib import Path

import pygame

ASSETS = Path(__file__).parent / "assets"
ART = json.loads((ASSETS / "art.json").read_text())

SCALE = 4                               # every art pixel is drawn 4x4 on screen
VIEW_W, VIEW_H = 900, 576               # the part of the window that shows the town
PANEL_W = 340                           # the panel on the right
WINDOW = (VIEW_W + PANEL_W, VIEW_H)     # 1240 x 576

UI = {name: tuple(colour) for name, colour in ART["ui"].items()}
INK, PINK, MINT, CREAM, PANEL, BOX, DIM = (UI[k] for k in ("ink", "pink", "mint", "cream", "panel", "box", "dim"))
YELLOW, RED, ORANGE, BLUE = UI["yellow"], UI["red"], UI["orange"], UI["blue"]
WHITE = (255, 255, 255)

_fonts = {}


def font(name="small"):
    """Fonts by role: huge 40, big 22, mid 15, small 13, tiny 11 (Menlo).

    Only the two headline sizes are bold. Bold at 15 px and below, drawn
    without smoothing, fills in the gaps inside letters and they run together.
    """
    if not _fonts:
        for key, size in (("huge", 40), ("big", 22), ("mid", 15), ("small", 13), ("tiny", 11)):
            _fonts[key] = pygame.font.SysFont("menlo", size, bold=size >= 22)
    return _fonts[name]


def write(screen, string, pos, size="small", colour=CREAM, right=False, centre=False):
    """Draw text. pos is the top-left corner, or the top-right (right=True), or the middle (centre=True)."""
    image = font(size).render(str(string), False, colour)
    rect = image.get_rect(topright=pos) if right else image.get_rect(center=pos) if centre else image.get_rect(topleft=pos)
    screen.blit(image, rect)
    return rect


def wrap(string, size, width):
    """Split text into lines that fit in `width` pixels."""
    lines, line = [], ""
    for word in str(string).split():
        trial = (line + " " + word).strip()
        if font(size).size(trial)[0] <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line] if line else lines


def write_wrapped(screen, string, pos, size, colour, width, line_gap=4):
    """Draw text over several lines. Returns the y just below the last line."""
    x, y = pos
    for line in wrap(string, size, width):
        y = write(screen, line, (x, y), size, colour).bottom + line_gap
    return y


def box(screen, rect, fill=BOX, edge=INK, width=3):
    """A flat box with a square dark edge."""
    rect = pygame.Rect(rect)
    pygame.draw.rect(screen, edge, rect)
    pygame.draw.rect(screen, fill, rect.inflate(-2 * width, -2 * width))
    return rect


def button(screen, rect, label, fill=PINK, text_colour=INK, size="mid", enabled=True):
    """A button. Returns its rect so the caller can register it as clickable."""
    rect = box(screen, rect, fill if enabled else BOX)
    write(screen, label, rect.center, size, text_colour if enabled else DIM, centre=True)
    return rect


def bar(screen, rect, share, colour, back=INK):
    """A horizontal bar filled to `share` (0 to 1)."""
    rect = pygame.Rect(rect)
    pygame.draw.rect(screen, back, rect)
    inner = rect.inflate(-4, -4)
    pygame.draw.rect(screen, colour, (inner.x, inner.y, round(inner.w * max(0.0, min(1.0, share))), inner.h))
    return rect


CONCEPTS = {"astar": ("A* · PROJECT 1", YELLOW), "ml": ("ML · PROJECT 2", PINK), "rl": ("RL · PROJECT 3", BLUE)}


def sticker(screen, rect, concept):
    """A small tag on the bottom edge of a box saying which course idea it shows: "astar", "ml" or "rl"."""
    label, colour = CONCEPTS[concept]
    rect = pygame.Rect(rect)
    tag = pygame.Rect(rect.x + 10, rect.bottom - 9, font("tiny").size(label)[0] + 14, 18)
    pygame.draw.rect(screen, INK, tag)
    pygame.draw.rect(screen, colour, tag.inflate(-4, -4))
    write(screen, label, tag.center, "tiny", INK, centre=True)
    return tag


def money(amount):
    """+$265 or -$40."""
    return f"{'+' if amount >= 0 else '-'}${abs(amount):,.0f}"
