"""Play the ice cream truck game in a window.

Run:   .venv/bin/python play.py               a random week
       .venv/bin/python play.py 2024-07-08    the week starting on that Monday

Each morning: pick a spot (click it in the list or on the minimap, or press
1-5), set how many scoops to load (left/right arrows = 10, up/down = 50), and
press Enter. A* drives the truck there, then you see how the day went.

While it drives, the truck stays in the middle of the view and the town
scrolls past it. When you pick a spot, the view slides over to show it, and
slides back to the truck when you set off. The minimap in the bottom left
shows the whole town, where the truck is, and where the five spots are.

Keys:  1-5 spot    arrows scoops    Enter go / next day    R new week    Esc quit

The art comes from art/src/town_art.js (made with the codixel skill).
"""

import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pygame

import town
from icecream import Week, SPOT_NAMES, CAPACITY, PRICE, COST, all_mondays, crowd, expected_demand, is_game_day

ASSETS = Path(__file__).parent / "assets"
ART = json.loads((ASSETS / "art.json").read_text())

SCALE = 4                               # every art pixel is drawn 4x4 on screen
TILE = ART["tile"] * SCALE              # screen pixels per map tile (64)
VIEW_W, VIEW_H = 900, 576               # the part of the window that shows the town
PANEL_W = 340
WINDOW = (VIEW_W + PANEL_W, VIEW_H)
MINI = 5                                # minimap pixels per map tile
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TRUCK_TILES_PER_SECOND = 7              # the same speed whatever the destination
PAN_EASE = 5.0                          # how quickly the view slides toward where it is going
PAN_MIN_SPEED = 3.0                     # tiles per second, so a slide never crawls at the end

UI = {name: tuple(colour) for name, colour in ART["ui"].items()}
INK, PINK, MINT, CREAM, PANEL, BOX, DIM = (UI[k] for k in ("ink", "pink", "mint", "cream", "panel", "box", "dim"))
YELLOW, RED, ORANGE = UI["yellow"], UI["red"], UI["orange"]
PLACE_COLOUR = {name: tuple(colour) for name, colour in ART["place_colour"].items()}
MINI_COLOUR = {ch: tuple(colour) for ch, colour in ART["minimap"].items()}


def money(amount):
    """+$265 or -$40."""
    return f"{'+' if amount >= 0 else '-'}${abs(amount):,.0f}"


def is_road(row, col):
    return 0 <= row < town.ROWS and 0 <= col < town.COLS and (town.MAP[row][col] in "=-" or town.MAP[row][col] in town.PLACES)


class Game:
    def __init__(self, monday=None):
        self.mondays = all_mondays()
        self.buttons = {}
        self.camera = [float(town.DEPOT[0]), float(town.DEPOT[1])]     # the map tile in the middle of the view
        self.new_week(monday)

    def new_week(self, monday=None):
        self.week = Week(monday or random.choice(self.mondays))
        self.start_day()

    def start_day(self):
        self.phase = "plan"            # plan -> drive -> result (-> done after Sunday)
        self.forecast = self.week.forecast("model")
        self.spot = None
        self.scoops = 0
        self.result = None
        self.path = [town.DEPOT]
        self.truck_progress = 0.0      # tiles travelled along the route
        self.facing = "down"
        self.camera_on_truck = False   # True once the view is locked to the truck for the drive

    def choose(self, spot):
        if self.phase == "plan":
            self.spot = spot
            # Start from what the forecast says you'd sell; the player adjusts from there.
            self.scoops = min(CAPACITY, round(expected_demand(spot, self.week.today, self.forecast[0]) / 10) * 10)

    def change_scoops(self, amount):
        if self.phase == "plan" and self.spot:
            self.scoops = max(0, min(CAPACITY, self.scoops + amount))

    def go(self):
        """Enter: set off, or move on to the next day."""
        if self.phase == "plan" and self.spot:
            self.path = self.week.route(self.spot)[0]
            self.day_forecast = self.forecast[0]
            self.phase, self.truck_progress, self.camera_on_truck = "drive", 0.0, False
        elif self.phase == "result":
            if self.week.is_over():
                self.phase, self.path, self.truck_progress, self.facing = "done", [town.DEPOT], 0.0, "down"
            else:
                self.start_day()

    def pan_toward(self, target, seconds):
        """Slide the view toward a map position. Returns True once it has arrived."""
        d_row, d_col = target[0] - self.camera[0], target[1] - self.camera[1]
        distance = (d_row ** 2 + d_col ** 2) ** 0.5
        step = max(distance * PAN_EASE, PAN_MIN_SPEED) * seconds
        if distance <= step or distance < 0.02:
            self.camera = [float(target[0]), float(target[1])]
            return True
        self.camera[0] += d_row / distance * step
        self.camera[1] += d_col / distance * step
        return False

    def update(self, seconds):
        truck = self.truck_position()
        if self.phase == "drive":
            if not self.camera_on_truck:
                # The view may be over at the destination: bring it back before setting off.
                self.camera_on_truck = self.pan_toward(truck, seconds * 2)
                return
            self.truck_progress = min(self.truck_progress + seconds * TRUCK_TILES_PER_SECOND, len(self.path) - 1)
            self.camera = list(self.truck_position())          # locked: the truck stays in the middle
            if self.truck_progress >= len(self.path) - 1:
                self.result = self.week.play(self.spot, self.scoops)
                self.phase = "result"
        elif self.phase == "plan" and self.spot:
            self.pan_toward(town.WHERE[self.spot], seconds)    # show the spot that was picked
        else:
            self.pan_toward(truck, seconds)

    def truck_position(self):
        """Where the truck is, in map tiles (row, col), part-way between tiles while driving."""
        i = min(int(self.truck_progress), len(self.path) - 2)
        if i < 0:
            return self.path[0]
        t = self.truck_progress - i
        (r0, c0), (r1, c1) = self.path[i], self.path[i + 1]
        if (r0, c0) != (r1, c1):
            self.facing = "right" if c1 > c0 else "left" if c1 < c0 else "down" if r1 > r0 else "up"
        return r0 + (r1 - r0) * t, c0 + (c1 - c0) * t


# ---------------------------------------------------------------- drawing

class View:
    """Everything that needs the PyGame window: images, fonts and the drawing code."""

    def __init__(self):
        world = pygame.image.load(ASSETS / "world.png").convert()
        self.world = pygame.transform.scale(world, (world.get_width() * SCALE, world.get_height() * SCALE))
        sheet = pygame.image.load(ASSETS / "sprites.png").convert_alpha()
        cell = ART["sprite_cell"]
        self.sprites = {}
        for i, name in enumerate(ART["sprites"]):
            image = sheet.subsurface(((i % ART["sprite_cols"]) * cell, (i // ART["sprite_cols"]) * cell, cell, cell))
            self.sprites[name] = pygame.transform.scale(image, (cell * SCALE, cell * SCALE))
        self.sprites["truck_left"] = pygame.transform.flip(self.sprites["truck_right"], True, False)
        # Text is drawn without smoothing, so it stays as crisp as the pixel art.
        self.fonts = {"big": pygame.font.SysFont("menlo", 22, bold=True), "mid": pygame.font.SysFont("menlo", 15, bold=True),
                      "small": pygame.font.SysFont("menlo", 13, bold=True), "tiny": pygame.font.SysFont("menlo", 11, bold=True)}

    def write(self, screen, string, pos, font="small", colour=CREAM, right=False, centre=False):
        image = self.fonts[font].render(string, False, colour)
        rect = image.get_rect(topright=pos) if right else image.get_rect(center=pos) if centre else image.get_rect(topleft=pos)
        screen.blit(image, rect)
        return rect

    def box(self, screen, rect, fill=BOX, edge=INK, width=3):
        pygame.draw.rect(screen, edge, rect)
        pygame.draw.rect(screen, fill, pygame.Rect(rect).inflate(-2 * width, -2 * width))

    def stamp(self, screen, name, x, y, flip=False):
        """Draw a sprite standing on the screen point (x, y)."""
        image = self.sprites[name]
        if flip:
            image = pygame.transform.flip(image, True, False)
        screen.blit(image, (x - image.get_width() // 2, y - image.get_height()))

    # ---- the town, scrolled so game.camera is in the middle ----
    def draw_town(self, screen, game):
        row, col = game.camera
        # Top-left corner of the view, in screen pixels measured from the map's own corner.
        cam_x = round((col + 0.5) * TILE) - VIEW_W // 2
        cam_y = round((row + 0.5) * TILE) - VIEW_H // 2
        margin_x, margin_y = ART["margin_x"] * TILE, ART["margin_y"] * TILE
        screen.set_clip(pygame.Rect(0, 0, VIEW_W, VIEW_H))
        screen.blit(self.world, (0, 0), (cam_x + margin_x, cam_y + margin_y, VIEW_W, VIEW_H))

        def on_screen(r, c):
            """Screen position of the middle of a map tile."""
            return round((c + 0.5) * TILE) - cam_x, round((r + 0.5) * TILE) - cam_y

        week, today_shown = game.week, game.phase in ("plan", "drive")
        day = week.today if not week.is_over() else week.monday + timedelta(days=6)

        if today_shown:
            # The route A* found: white dots down the road.
            if game.spot:
                path = week.route(game.spot)[0]
                for (r0, c0), (r1, c1) in zip(path, path[1:]):
                    for k in range(3):
                        x, y = on_screen(r0 + (r1 - r0) * k / 3, c0 + (c1 - c0) * k / 3)
                        pygame.draw.rect(screen, INK, (x - 2 * SCALE, y - 2 * SCALE, 4 * SCALE, 4 * SCALE))
                        pygame.draw.rect(screen, (255, 255, 255), (x - SCALE, y - SCALE, 2 * SCALE, 2 * SCALE))
            # Road works.
            for r, c in town.road_works(day):
                x, y = on_screen(r, c)
                self.stamp(screen, "barrier", x, y + 4 * SCALE)
            # Game-day traffic around the ballpark.
            if is_game_day(day):
                br, bc = town.WHERE["The ballpark"]
                for r in range(br - town.TRAFFIC_RADIUS, br + town.TRAFFIC_RADIUS + 1):
                    for c in range(bc - town.TRAFFIC_RADIUS, bc + town.TRAFFIC_RADIUS + 1):
                        if not is_road(r, c) or (r, c) == (br, bc):
                            continue
                        x, y = on_screen(r, c)
                        kind = (r * 7 + c * 3) % 3
                        if is_road(r, c - 1) or is_road(r, c + 1):
                            self.stamp(screen, f"car_side_{kind}", x - 3 * SCALE, y - SCALE, flip=True)
                            self.stamp(screen, f"car_side_{(kind + 1) % 3}", x + 2 * SCALE, y + 7 * SCALE)
                        else:
                            self.stamp(screen, f"car_front_{kind}", x - 3 * SCALE, y + SCALE)
                            self.stamp(screen, f"car_front_{(kind + 2) % 3}", x + 3 * SCALE, y + 7 * SCALE)

        # Name tags under each place.
        for name, (r, c) in town.WHERE.items():
            x, y = on_screen(r, c)
            if -100 < x < VIEW_W + 100 and -60 < y < VIEW_H + 60:
                label = (f"{SPOT_NAMES.index(name) + 1} " if name in SPOT_NAMES else "") + name
                w = self.fonts["small"].size(label)[0] + 14
                tag = pygame.Rect(x - w // 2, y + TILE // 2 + 4, w, 22)
                self.box(screen, tag, CREAM if name != game.spot else PINK, INK, 3)
                self.write(screen, label, tag.center, "small", INK, centre=True)

        truck_x, truck_y = on_screen(*game.truck_position())
        self.stamp(screen, "truck_" + game.facing, truck_x, truck_y + 5 * SCALE)
        screen.set_clip(None)

    # ---- the minimap ----
    def draw_minimap(self, screen, game, time_ms):
        w, h = town.COLS * MINI, town.ROWS * MINI
        x0, y0 = 15, VIEW_H - h - 15
        pygame.draw.rect(screen, INK, (x0 - 9, y0 - 9, w + 18, h + 18))
        pygame.draw.rect(screen, CREAM, (x0 - 6, y0 - 6, w + 12, h + 12))
        pygame.draw.rect(screen, INK, (x0 - 3, y0 - 3, w + 6, h + 6))
        for r, row in enumerate(town.MAP):
            for c, ch in enumerate(row):
                pygame.draw.rect(screen, MINI_COLOUR.get(ch, MINI_COLOUR["-"]), (x0 + c * MINI, y0 + r * MINI, MINI, MINI))
        if game.phase in ("plan", "drive"):
            if game.spot:
                for r, c in game.week.route(game.spot)[0]:
                    pygame.draw.rect(screen, PINK, (x0 + c * MINI, y0 + r * MINI, MINI, MINI))
            for r, c in town.road_works(game.week.today):
                pygame.draw.rect(screen, ORANGE, (x0 + c * MINI, y0 + r * MINI, MINI, MINI))
        for name, (r, c) in town.WHERE.items():               # an icon for every place
            icon = pygame.Rect(x0 + c * MINI - 5, y0 + r * MINI - 5, 15, 15)
            pygame.draw.rect(screen, CREAM if name == game.spot else INK, icon)
            pygame.draw.rect(screen, PLACE_COLOUR[name], icon.inflate(-6, -6))
            if name in SPOT_NAMES:
                game.buttons["mini " + name] = icon.inflate(8, 8)
        # A white frame around the part of town the main view is showing.
        cam_row, cam_col = game.camera
        seen = pygame.Rect(0, 0, round(VIEW_W / TILE * MINI), round(VIEW_H / TILE * MINI))
        seen.center = (x0 + round((cam_col + 0.5) * MINI), y0 + round((cam_row + 0.5) * MINI))
        pygame.draw.rect(screen, (255, 255, 255), seen.clip(pygame.Rect(x0, y0, w, h)), 2)
        row, col = game.truck_position()                       # the truck: a blinking marker
        x, y = x0 + round(col * MINI) + MINI // 2, y0 + round(row * MINI) + MINI // 2
        pygame.draw.rect(screen, INK, (x - 7, y - 7, 14, 14))
        pygame.draw.rect(screen, (255, 255, 255) if (time_ms // 400) % 2 else PINK, (x - 4, y - 4, 8, 8))

    # ---- the panel on the right ----
    def draw_panel(self, screen, game):
        week = game.week
        x, w = VIEW_W + 16, PANEL_W - 32
        pygame.draw.rect(screen, PANEL, (VIEW_W, 0, PANEL_W, VIEW_H))
        pygame.draw.rect(screen, INK, (VIEW_W, 0, 3, VIEW_H))

        def text(string, y, font="small", colour=CREAM, right=False):
            return self.write(screen, string, (x + w, y) if right else (x, y), font, colour, right=right)

        shown = week.today if not week.is_over() else week.monday + timedelta(days=6)
        if game.phase == "result":
            shown = game.result["date"]
        text("ICE CREAM TRUCK", 12, "big", PINK)
        text(f"{shown:%A, %B %d, %Y}", 44, "small", DIM)
        text(f"${week.profit:,.0f}", 14, "mid", MINT, right=True)

        # --- the week's temperatures: real highs for days gone, forecast for the rest ---
        y = 70
        played = len(week.history)
        planning_day = played if game.phase in ("plan", "drive") else played - 1
        box_w = w // 7
        for d in range(7):
            cell = pygame.Rect(x + d * box_w, y, box_w - 3, 54)
            self.box(screen, cell, BOX, PINK if d == planning_day else INK, 3)
            if d < played:
                temp, colour = week.history[d]["actual_high"], CREAM
            elif game.phase in ("plan", "drive"):
                temp, colour = game.forecast[d - played], CREAM if d == played else DIM
            else:
                temp, colour = None, DIM
            self.write(screen, DAY_NAMES[d], (cell.centerx, cell.y + 14), "tiny", DIM, centre=True)
            self.write(screen, f"{temp:.0f}°" if temp is not None else "?", (cell.centerx, cell.y + 35), "mid", colour, centre=True)
        text("past days: real    today on: my forecast", y + 58, "tiny", DIM)

        y = 150
        go = pygame.Rect(x, VIEW_H - 62, w, 46)
        if game.phase in ("plan", "drive"):
            text("WHERE TO SELL TODAY", y, "small", DIM)
            for i, spot in enumerate(SPOT_NAMES):
                row = pygame.Rect(x - 6, y + 20 + i * 46, w + 12, 43)
                game.buttons[spot] = row
                self.box(screen, row, BOX, PINK if spot == game.spot else INK, 3)
                pygame.draw.rect(screen, PLACE_COLOUR[spot], (row.x + 8, row.y + 8, 9, 27))
                _, reason = crowd(spot, week.today)
                self.write(screen, f"{i + 1} {spot}", (row.x + 24, row.y + 6), "mid", CREAM)
                self.write(screen, reason, (row.x + 24, row.y + 24), "tiny", YELLOW if "game today" in reason else DIM)
                self.write(screen, f"~{expected_demand(spot, week.today, game.forecast[0]):.0f} scoops", (row.right - 10, row.y + 6), "small", CREAM, right=True)
                self.write(screen, f"drive ${week.drive_cost(spot)}", (row.right - 10, row.y + 24), "tiny", DIM, right=True)

            y = 408
            if game.spot:
                text("SCOOPS TO LOAD", y, "small", DIM)
                minus, plus = pygame.Rect(x, y + 22, 42, 38), pygame.Rect(x + w - 42, y + 22, 42, 38)
                game.buttons["minus"], game.buttons["plus"] = minus, plus
                for rect, sign in ((minus, "-"), (plus, "+")):
                    self.box(screen, rect)
                    self.write(screen, sign, rect.center, "big", CREAM, centre=True)
                self.write(screen, str(game.scoops), (x + w // 2, y + 41), "big", CREAM, centre=True)
                text(f"costs ${game.scoops * COST:.0f} to load", y + 66, "tiny", DIM)
                text("unsold scoops melt", y + 66, "tiny", DIM, right=True)
                game.buttons["go"] = go
                driving = game.phase == "drive"
                self.box(screen, go, BOX if driving else PINK)
                self.write(screen, "driving..." if driving else "DRIVE THERE  (Enter)", go.center, "mid", DIM if driving else INK, centre=True)
            else:
                text("Pick a spot: click it here or on", y, "small", CREAM)
                text("the minimap, or press 1-5.", y + 18, "small", CREAM)
                text("Hotter days sell more ice cream.", y + 44, "small", DIM)

        elif game.phase == "result":
            r = game.result
            miss = r["actual_high"] - game.day_forecast
            text(f"AT {r['spot'].upper()}", y, "small", DIM)
            text(f"Real high {r['actual_high']:.0f}°", y + 22, "mid")
            text(f"forecast said {game.day_forecast:.0f}° ({miss:+.0f}°)", y + 44, "small", DIM)
            text(f"{r['demand']} people wanted a scoop", y + 72, "small")
            text(f"you loaded {r['loaded']} and sold {r['sold']}", y + 92, "small")
            lines = [(f"sales   {r['sold']} x ${PRICE:.0f}", f"+${r['sold'] * PRICE:.0f}", MINT),
                     (f"scoops  {r['loaded']} x ${COST:.0f}", f"-${r['loaded'] * COST:.0f}", CREAM),
                     ("driving", f"-${r['driving']:.0f}", CREAM)]
            for i, (left, amount, colour) in enumerate(lines):
                text(left, y + 124 + i * 22, "small", DIM)
                text(amount, y + 124 + i * 22, "small", colour, right=True)
            pygame.draw.rect(screen, INK, (x, y + 194, w, 3))
            text("today", y + 204, "mid")
            text(money(r["profit"]), y + 204, "mid", MINT if r["profit"] >= 0 else RED, right=True)
            note_y = y + 238
            notes = []
            if r["melted"]:
                notes.append((f"{r['melted']} scoops MELTED", f"${r['melted'] * COST:.0f} of scoop cost wasted", RED))
            if r["missed"]:
                notes.append((f"RAN OUT: {r['missed']} left empty-handed", f"${r['missed'] * (PRICE - COST):.0f} of profit missed", ORANGE))
            for title, detail, colour in notes:
                note = pygame.Rect(x - 6, note_y, w + 12, 48)
                self.box(screen, note, BOX, colour, 3)
                self.write(screen, title, (note.x + 12, note.y + 8), "mid", colour)
                self.write(screen, detail, (note.x + 12, note.y + 28), "tiny", DIM)
                note_y += 54
            game.buttons["go"] = go
            self.box(screen, go, PINK)
            self.write(screen, "SEE THE WEEK  (Enter)" if week.is_over() else "NEXT DAY  (Enter)", go.center, "mid", INK, centre=True)

        else:                                # the week is over
            text("THE WEEK", y, "small", DIM)
            for i, r in enumerate(week.history):
                row_y = y + 24 + i * 32
                text(f"{DAY_NAMES[i]}  {r['spot']}", row_y, "small")
                text(money(r["profit"]), row_y, "small", MINT if r["profit"] >= 0 else RED, right=True)
                text(f"{r['actual_high']:.0f}°   melted {r['melted']}   missed {r['missed']}", row_y + 15, "tiny", DIM)
            text("week's profit", y + 262, "mid")
            text(f"${week.profit:,.0f}", y + 262, "mid", MINT if week.profit >= 0 else RED, right=True)
            game.buttons["new"] = go
            self.box(screen, go, PINK)
            self.write(screen, "NEW WEEK  (R)", go.center, "mid", INK, centre=True)

    def draw(self, screen, game, time_ms=0):
        game.buttons = {}                    # clickable areas, rebuilt every frame
        self.draw_town(screen, game)
        self.draw_minimap(screen, game, time_ms)
        self.draw_panel(screen, game)


def click(game, pos):
    for name, rect in game.buttons.items():
        if rect.collidepoint(pos):
            if name.startswith("mini "):
                game.choose(name[5:])
            elif name in SPOT_NAMES:
                game.choose(name)
            elif name == "minus":
                game.change_scoops(-10)
            elif name == "plus":
                game.change_scoops(10)
            elif name == "go":
                game.go()
            elif name == "new":
                game.new_week()
            return


def main():
    monday = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    game = Game(monday)
    pygame.init()
    screen = pygame.display.set_mode(WINDOW)
    pygame.display.set_caption("Ice Cream Truck: Durham")
    view = View()
    clock = pygame.time.Clock()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click(game, event.pos)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    game.new_week()
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    game.go()
                elif pygame.K_1 <= event.key <= pygame.K_5:
                    game.choose(SPOT_NAMES[event.key - pygame.K_1])
                elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    game.change_scoops(10 if event.key == pygame.K_RIGHT else -10)
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    game.change_scoops(50 if event.key == pygame.K_UP else -50)

        game.update(clock.tick(60) / 1000)
        view.draw(screen, game, pygame.time.get_ticks())
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
