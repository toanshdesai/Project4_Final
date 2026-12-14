"""Play the ice cream truck game in a window.

Run:   .venv/bin/python play.py               the title screen (career, quick week, two players, AI Lab)
       .venv/bin/python play.py 2024-07-08    straight into the week starting on that Monday

This file plays ONE week: the trucks, the map and the panel. Everything around
a week (title screen, career, shop, overlays) is in app.py.

Each morning: pick a spot (click it in the list or on the minimap, or press
1-5). A chart shows how today's high turns into sales there. Decide how many
scoops to load (click the chart at the height you want, or left/right
arrows = 10, up/down = 50) and press Enter. A* drives the truck there, then
you see how the day went. The game never fills in the load for you.

While it drives, the truck stays in the middle of the view and the town
scrolls past it. When you pick a spot, the view slides over to show it, and
slides back to the truck when you set off. The minimap in the bottom left
shows the whole town, where the truck is, and where the five spots are.

If you have trained a rival (train_rival.py), a blue truck plays against you
from its own depot. You only find out where it went once you are both driving.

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
from icecream import (Week, SPOT_NAMES, CAPACITY, PRICE, COST, REPEAT_DROP, DRIVE_DOLLARS, all_mondays, crowd,
                      is_game_day)
from rival import MODEL_DIR, load_rival, observe, decode

from uikit import (ART, ASSETS, SCALE, VIEW_W, VIEW_H, PANEL_W, WINDOW, INK, PINK, MINT, CREAM, PANEL, BOX, DIM,
                   YELLOW, RED, ORANGE, BLUE, money)
import uikit
import sales_chart

TILE = ART["tile"] * SCALE              # screen pixels per map tile (64)
MINI = 5                                # minimap pixels per map tile
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TRUCK_TILES_PER_SECOND = 7              # the same speed whatever the destination
PAN_EASE = 5.0                          # how quickly the view slides toward where it is going
PAN_MIN_SPEED = 3.0                     # tiles per second, so a slide never crawls at the end

PLACE_COLOUR = {name: tuple(colour) for name, colour in ART["place_colour"].items()}
MINI_COLOUR = {ch: tuple(colour) for ch, colour in ART["minimap"].items()}

# What the player's truck can do with every upgrade a quick game gives you.
# Career mode starts with less and lets you buy your way up (see career.py).
FULL_KIT = {"capacity": CAPACITY, "salvage": 0.0, "drive_discount": 0.0, "forecast": "model", "gps": True, "radar": False}


def is_road(row, col):
    return 0 <= row < town.ROWS and 0 <= col < town.COLS and (town.MAP[row][col] in "=-" or town.MAP[row][col] in town.PLACES)


class BasicOpponent:
    """The trained rival called "rival", used when no opponent is passed in."""

    def __init__(self):
        self.agent = load_rival("rival")
        info = MODEL_DIR / "rival.json"
        self.forecast = json.loads(info.read_text())["forecast"] if info.exists() else "model"
        self.info = {"key": "model", "name": "The rival", "title": "A trained DQN agent", "text": ""}

    def choose(self, week):
        state = observe(week, self.forecast)
        return decode(week, self.agent.act(state), self.forecast)


class Game:
    """One week being played: whose turn it is, what was picked, where the trucks are.

    opponent    who drives the blue truck: an object with .choose(week) -> (spot, scoops)
                and .info (a dict with at least "name"), or None to play alone.
                Left out, it is the trained rival if there is one.
    mods        the player's kit (see FULL_KIT). Career mode passes a weaker one.
    two_player  True for hot-seat: Player 2 picks for the blue truck after Player 1.
    """

    def __init__(self, monday=None, opponent="default", mods=None, two_player=False, seed=None):
        self.mondays = all_mondays()
        self.buttons = {}
        self.events = []               # things that just happened, for the app to react to: ("day", result) ...
        self.camera = [float(town.DEPOT[0]), float(town.DEPOT[1])]     # the map tile in the middle of the view
        self.mods = dict(FULL_KIT if mods is None else mods)
        self.two_player = two_player
        self.seed = seed
        if opponent == "default":
            opponent = BasicOpponent() if (MODEL_DIR / "rival.npz").exists() else None
        self.opponent = None if two_player else opponent
        self.new_week(monday)

    @property
    def has_rival(self):
        return self.two_player or self.opponent is not None

    @property
    def rival_name(self):
        return "Player 2" if self.two_player else self.opponent.info.get("name", "The rival") if self.opponent else ""

    def new_week(self, monday=None):
        self.week = Week(monday or random.choice(self.mondays), seed=self.seed)
        self.start_day()

    def start_day(self):
        self.phase = "plan"            # plan -> (pass -> plan2, two players only) -> drive -> result (-> done after Sunday)
        self.forecast = self.week.forecast(self.mods["forecast"])
        self.picks = {"you": [None, 0], "rival": [None, 0]}     # [spot, scoops] for each truck
        self.result = None
        self.path = [town.DEPOT]
        self.truck_progress = 0.0      # tiles travelled along the route
        self.facing = "down"
        self.camera_on_truck = False   # True once the view is locked to the truck for the drive
        self.rival_move = None         # the blue truck's (spot, scoops) today, decided when you set off
        self.rival_path = [town.RIVAL_DEPOT]
        self.rival_facing = "down"
        self._paper_routes = {}        # routes without the GPS upgrade, worked out once per day
        self.chart = None              # the sales chart's axes, set when it is drawn, so a click can be read

    # ---- who is choosing, and what their truck can do ----
    @property
    def turn(self):
        """Whose choices the panel is showing: "you" (pink truck) or "rival" (Player 2, blue truck)."""
        return "rival" if self.phase in ("pass", "plan2") else "you"

    @property
    def spot(self):
        return self.picks[self.turn][0]

    @property
    def scoops(self):
        return self.picks[self.turn][1]

    def planning(self):
        return self.phase in ("plan", "plan2")

    def capacity(self, who=None):
        return int(self.mods["capacity"]) if (who or self.turn) == "you" else CAPACITY

    def forecast_for(self, who=None):
        return self.forecast if (who or self.turn) == "you" else self.week.forecast("model")

    def route_for(self, spot, who=None):
        """(path, route cost) for a truck today. Player 1 without the GPS upgrade gets the paper-map route."""
        who = who or self.turn
        if who == "rival":
            path, cost, _ = self.week.route(spot, town.RIVAL_DEPOT)
            return path, cost
        if self.mods["gps"]:
            path, cost, _ = self.week.route(spot)
            return path, cost
        if spot not in self._paper_routes:
            import lab_astar                                   # the "no A*" route lives with the other searches
            costs = town.costs_for(self.week.today, is_game_day(self.week.today))
            self._paper_routes[spot] = lab_astar.paper_map_route(costs, town.DEPOT, town.WHERE[spot])
        return self._paper_routes[spot]

    def drive_dollars(self, spot, who=None):
        who = who or self.turn
        discount = self.mods["drive_discount"] if who == "you" else 0.0
        return round(self.route_for(spot, who)[1] * DRIVE_DOLLARS * (1 - discount))

    # ---- the player's actions ----
    def choose(self, spot):
        if self.planning():
            # The load is the player's bet, so it is never filled in for them.
            # Switching spots keeps whatever they had already loaded.
            self.picks[self.turn] = [spot, min(self.capacity(), self.picks[self.turn][1])]
            self.events.append(("choose", spot))

    def bet_on(self, temp):
        """Load what the picked spot would sell if today's high were `temp`."""
        if self.planning() and self.spot:
            wanted = round(self.week.expected(self.spot, temp) / 10) * 10
            self.change_scoops(wanted - self.scoops)

    def change_scoops(self, amount):
        if self.planning() and self.spot:
            pick = self.picks[self.turn]
            before = pick[1]
            pick[1] = max(0, min(self.capacity(), pick[1] + amount))
            if pick[1] != before:
                self.events.append(("scoops", amount))

    def go(self):
        """Enter: set off, or move on to the next day."""
        if self.planning() and self.spot and self.scoops <= 0:
            self.events.append(("empty", None))                 # an empty truck sells nothing: load first
            return
        if self.phase == "plan" and self.spot:
            if self.two_player:
                self.phase = "pass"                             # the app shows a "pass the laptop" screen
                self.events.append(("pass", None))
                return
            if self.opponent:
                # The rival decides from the same morning information, without seeing your choice.
                self.rival_move = self.opponent.choose(self.week)
            self.set_off()
        elif self.phase == "plan2" and self.spot:
            self.rival_move = tuple(self.picks["rival"])
            self.set_off()
        elif self.phase == "result":
            if self.week.is_over():
                self.phase, self.path, self.truck_progress, self.facing = "done", [town.DEPOT], 0.0, "down"
                self.events.append(("week", None))
            else:
                self.start_day()

    def ready(self):
        """Two players: Player 2 has the laptop now."""
        if self.phase == "pass":
            self.phase = "plan2"
            # Jump the view to the blue depot at once, so Player 2 never sees where Player 1 was looking.
            self.camera = [float(town.RIVAL_DEPOT[0]), float(town.RIVAL_DEPOT[1])]

    def set_off(self):
        spot = self.picks["you"][0]
        self.path = self.route_for(spot, "you")[0]
        self.day_forecast = self.forecast[0]
        if self.rival_move:
            self.rival_path = self.route_for(self.rival_move[0], "rival")[0]
        self.phase, self.truck_progress, self.camera_on_truck = "drive", 0.0, False
        self.events.append(("drive", None))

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
                spot, scoops = self.picks["you"]
                kit = {"capacity": self.mods["capacity"], "salvage": self.mods["salvage"],
                       "driving": self.drive_dollars(spot, "you")}
                self.result = self.week.play(spot, scoops, rival=self.rival_move, mods=kit)
                self.phase = "result"
                self.events.append(("day", self.result))
        elif self.planning() and self.spot:
            self.pan_toward(town.WHERE[self.spot], seconds)    # show the spot that was picked
        elif self.turn == "rival":
            self.pan_toward(town.RIVAL_DEPOT, seconds)         # Player 2 starts from the blue depot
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


    def rival_position(self):
        """Where the rival's truck is. It drives at the same speed as yours."""
        last = len(self.rival_path) - 1
        progress = last if self.phase == "result" else min(self.truck_progress, last) if self.phase == "drive" else 0
        i = min(int(progress), last - 1)
        if i < 0:
            return self.rival_path[0]
        t = progress - i
        (r0, c0), (r1, c1) = self.rival_path[i], self.rival_path[i + 1]
        self.rival_facing = "right" if c1 > c0 else "left" if c1 < c0 else "down" if r1 > r0 else "up"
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
        self.sprites["rival_left"] = pygame.transform.flip(self.sprites["rival_right"], True, False)
        self.to_screen = lambda row, col: (0, 0)     # set every frame by draw_town, for overlays to use
        self.shake = (0, 0)                          # a small offset the effects layer can set for a frame
        self.own_strip = True                        # False when app.py draws the richer temperature strip itself
        self.title = "ICE CREAM TRUCK"               # the heading at the top of the panel

    def write(self, screen, string, pos, font="small", colour=CREAM, right=False, centre=False):
        return uikit.write(screen, string, pos, font, colour, right=right, centre=centre)

    def box(self, screen, rect, fill=BOX, edge=INK, width=3):
        return uikit.box(screen, rect, fill, edge, width)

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
        cam_x = round((col + 0.5) * TILE) - VIEW_W // 2 + self.shake[0]
        cam_y = round((row + 0.5) * TILE) - VIEW_H // 2 + self.shake[1]
        margin_x, margin_y = ART["margin_x"] * TILE, ART["margin_y"] * TILE
        screen.set_clip(pygame.Rect(0, 0, VIEW_W, VIEW_H))
        screen.blit(self.world, (0, 0), (cam_x + margin_x, cam_y + margin_y, VIEW_W, VIEW_H))

        def on_screen(r, c):
            """Screen position of the middle of a map tile."""
            return round((c + 0.5) * TILE) - cam_x, round((r + 0.5) * TILE) - cam_y

        self.to_screen = on_screen
        week, today_shown = game.week, game.phase in ("plan", "pass", "plan2", "drive")
        day = week.today if not week.is_over() else week.monday + timedelta(days=6)

        if today_shown:
            # The route A* found: white dots down the road.
            if game.spot:
                path = game.route_for(game.spot)[0]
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
                w = uikit.font("small").size(label)[0] + 14
                tag = pygame.Rect(x - w // 2, y + TILE // 2 + 4, w, 22)
                accent = BLUE if game.turn == "rival" else PINK
                self.box(screen, tag, CREAM if name != game.spot else accent, INK, 3)
                self.write(screen, label, tag.center, "small", INK, centre=True)

        if game.has_rival:
            rival_x, rival_y = on_screen(*game.rival_position())
            if game.rival_position() == game.truck_position():     # parked at the same spot: stand side by side
                rival_x -= 12 * SCALE
            self.stamp(screen, "rival_" + game.rival_facing, rival_x, rival_y + 5 * SCALE)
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
        self.mini_origin = (x0, y0)
        if game.phase in ("plan", "plan2", "drive"):
            if game.spot:
                for r, c in game.route_for(game.spot)[0]:
                    pygame.draw.rect(screen, BLUE if game.turn == "rival" else PINK, (x0 + c * MINI, y0 + r * MINI, MINI, MINI))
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
        if game.has_rival:                                     # the rival: a steady blue marker
            row, col = game.rival_position()
            x, y = x0 + round(col * MINI) + MINI // 2, y0 + round(row * MINI) + MINI // 2
            pygame.draw.rect(screen, INK, (x - 6, y - 6, 12, 12))
            pygame.draw.rect(screen, BLUE, (x - 3, y - 3, 6, 6))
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
        two = game.two_player
        accent = BLUE if game.turn == "rival" else PINK       # Player 2's turn is drawn in blue
        text("PLAYER 2" if game.turn == "rival" else "PLAYER 1" if two else self.title, 12, "big", accent)
        text(f"{shown:%a, %b %d, %Y}", 44, "small", DIM)
        me, them = ("P1", "P2") if two else ("you", "rival")
        text(f"{me} ${week.profit:,.0f}" if game.has_rival else f"${week.profit:,.0f}", 14, "mid", MINT, right=True)
        if game.has_rival:
            text(f"{them} ${week.rival_profit:,.0f}", 44, "small", BLUE, right=True)

        # --- the week's temperatures: real highs for days gone, forecast for the rest ---
        y = 70
        played = len(week.history)
        before_result = game.phase in ("plan", "pass", "plan2", "drive")
        planning_day = played if before_result else played - 1
        forecast = game.forecast_for()
        box_w = w // 7
        for d in range(7) if self.own_strip else []:
            cell = pygame.Rect(x + d * box_w, y, box_w - 3, 54)
            self.box(screen, cell, BOX, accent if d == planning_day else INK, 3)
            if d < played:
                temp, colour = week.history[d]["actual_high"], CREAM
            elif before_result:
                temp, colour = forecast[d - played], CREAM if d == played else DIM
            else:
                temp, colour = None, DIM
            self.write(screen, DAY_NAMES[d], (cell.centerx, cell.y + 14), "tiny", DIM, centre=True)
            self.write(screen, f"{temp:.0f}°" if temp is not None else "?", (cell.centerx, cell.y + 35), "mid", colour, centre=True)
        self.strip_rect = pygame.Rect(x, 70, w, 54)
        source = {"normal": "the almanac", "same": "yesterday's high", "model": "my ML model",
                  "perfect": "the satellite"}[game.mods["forecast"] if game.turn == "you" else "model"]
        if self.own_strip:
            text(f"past: real   ahead: {source}", y + 58, "tiny", DIM)

        y = 150
        go = pygame.Rect(x, VIEW_H - 62, w, 46)
        miss = sales_chart.usual_miss(game.mods["forecast"] if game.turn == "you" else "model")
        if before_result:
            text("WHERE TO SELL TODAY", y, "small", DIM)
            for i, spot in enumerate(SPOT_NAMES):
                row = pygame.Rect(x - 6, y + 20 + i * 46, w + 12, 43)
                game.buttons[spot] = row
                self.box(screen, row, BOX, accent if spot == game.spot else INK, 3)
                pygame.draw.rect(screen, PLACE_COLOUR[spot], (row.x + 8, row.y + 8, 9, 27))
                _, reason = crowd(spot, week.today)
                colour = YELLOW if "game today" in reason else DIM
                if spot in week.sold_yesterday:            # people who bought yesterday mostly won't today
                    reason, colour = f"truck here yesterday: -{REPEAT_DROP:.0%}", ORANGE
                self.write(screen, f"{i + 1} {spot}", (row.x + 24, row.y + 6), "mid", CREAM)
                self.write(screen, reason, (row.x + 24, row.y + 24), "tiny", colour)
                self.write(screen, sales_chart.range_text(week, spot, forecast[0], miss) + " scoops", (row.right - 10, row.y + 6), "small", CREAM, right=True)
                how = "A* route" if game.turn == "rival" or game.mods["gps"] else "paper map"
                self.write(screen, f"{how} ${game.drive_dollars(spot)}", (row.right - 10, row.y + 24), "tiny", DIM, right=True)

            y = 408
            if game.spot:
                text("SCOOPS TO LOAD", y, "small", DIM)
                minus, plus = pygame.Rect(x, y + 22, 42, 38), pygame.Rect(x + w - 42, y + 22, 42, 38)
                game.buttons["minus"], game.buttons["plus"] = minus, plus
                for rect, sign in ((minus, "-"), (plus, "+")):
                    self.box(screen, rect)
                    self.write(screen, sign, rect.center, "big", CREAM, centre=True)
                self.write(screen, str(game.scoops), (x + w // 2, y + 41), "big", CREAM, centre=True)
                text(f"costs ${game.scoops * COST:.0f}  sells ${PRICE:.0f} each  holds {game.capacity()}", y + 66, "tiny", DIM)
                game.buttons["go"] = go
                off = game.phase == "drive" or game.scoops <= 0
                self.box(screen, go, BOX if off else accent)
                label = ("driving..." if game.phase == "drive" else "LOAD SOME SCOOPS FIRST" if off
                         else "LOCK IT IN  (Enter)" if two else "DRIVE THERE  (Enter)")
                self.write(screen, label, go.center, "mid", DIM if off else INK, centre=True)
            else:
                text("Pick a spot: click it here or on", y, "small", CREAM)
                text("the minimap, or press 1-5.", y + 18, "small", CREAM)
                text("The numbers are what each spot", y + 44, "small", DIM)
                text("would buy if the forecast is off", y + 62, "small", DIM)
                text("by its usual miss, either way.", y + 80, "small", DIM)
                if game.has_rival:
                    text("Same spot as the other truck =", y + 106, "small", BLUE)
                    text("you split the crowd.", y + 124, "small", BLUE)

        elif game.phase == "result":
            r = game.result
            miss = r["actual_high"] - game.day_forecast
            text(f"AT {r['spot'].upper()}", y, "small", DIM)
            text(f"Real high {r['actual_high']:.0f}°", y + 22, "mid")
            text(f"forecast said {game.day_forecast:.0f}° ({miss:+.0f}°)", y + 44, "small", DIM)
            text(f"{r['demand']} scoops wanted at {'the pink' if two else 'your'} truck", y + 72, "small")
            text(f"{'P1' if two else 'you'} loaded {r['loaded']} and sold {r['sold']}", y + 92, "small")
            lines = [(f"sales   {r['sold']} x ${PRICE:.0f}", f"+${r['sold'] * PRICE:.0f}", MINT),
                     (f"scoops  {r['loaded']} x ${COST:.0f}", f"-${r['loaded'] * COST:.0f}", CREAM),
                     ("driving", f"-${r['driving']:.0f}", CREAM)]
            if r.get("saved"):
                lines.append(("cooler saved", f"+${r['saved']:.0f}", MINT))
            for i, (left, amount, colour) in enumerate(lines):
                text(left, y + 124 + i * 22, "small", DIM)
                text(amount, y + 124 + i * 22, "small", colour, right=True)
            total_y = y + 124 + len(lines) * 22 + 4
            pygame.draw.rect(screen, INK, (x, total_y, w, 3))
            text("today", total_y + 10, "mid")
            text(money(r["profit"]), total_y + 10, "mid", MINT if r["profit"] >= 0 else RED, right=True)
            note_y = total_y + 38
            notes = []
            if r["melted"]:
                lost = r["melted"] * COST - r.get("saved", 0)
                notes.append((f"{r['melted']} scoops MELTED", f"${lost:.0f} wasted", RED))
            if r["missed"]:
                notes.append((f"RAN OUT: {r['missed']} left empty-handed", f"${r['missed'] * (PRICE - COST):.0f} of profit missed", ORANGE))
            if r["shared"]:
                notes.append(("BOTH TRUCKS WERE HERE", "you split this spot's customers", BLUE))
            elif r["repeat"]:
                notes.append(("QUIET: A TRUCK WAS HERE YESTERDAY", f"{REPEAT_DROP:.0%} fewer customers than usual", ORANGE))
            for title, detail, colour in notes[:2]:
                note = pygame.Rect(x - 6, note_y, w + 12, 44)
                self.box(screen, note, BOX, colour, 3)
                self.write(screen, title, (note.x + 12, note.y + 7), "small", colour)
                self.write(screen, detail, (note.x + 12, note.y + 25), "tiny", DIM)
                note_y += 48
            if r["rival"]:
                them = r["rival"]
                who = "P2" if two else "rival"
                text(f"{who}: {them['spot']}, sold {them['sold']} of {them['loaded']}", VIEW_H - 84, "tiny", BLUE)
                text(money(them["profit"]), VIEW_H - 84, "tiny", BLUE, right=True)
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
            text("Player 1's week" if two else "your week", y + 256, "mid")
            text(f"${week.profit:,.0f}", y + 256, "mid", MINT if week.profit >= 0 else RED, right=True)
            if game.has_rival:
                text("Player 2's week" if two else f"{game.rival_name}'s week", y + 278, "mid", BLUE)
                text(f"${week.rival_profit:,.0f}", y + 278, "mid", BLUE, right=True)
                ahead = week.profit - week.rival_profit
                winner = ("Player 1" if two else "You") if ahead > 0 else ("Player 2" if two else game.rival_name)
                text("A tie." if ahead == 0 else f"{winner} won the week.", y + 304, "small", CREAM)
            game.buttons["new"] = go
            self.box(screen, go, PINK)
            self.write(screen, "NEW WEEK  (R)", go.center, "mid", INK, centre=True)

    def draw(self, screen, game, time_ms=0):
        game.buttons = {}                    # clickable areas, rebuilt every frame
        self.draw_town(screen, game)
        self.draw_minimap(screen, game, time_ms)
        self.draw_panel(screen, game)
        self.draw_sales_chart(screen, game)

    def draw_sales_chart(self, screen, game):
        """Bottom right of the town view: how the day's high turns into sales at the picked spot."""
        rect = pygame.Rect(VIEW_W - sales_chart.SIZE[0] - 12, VIEW_H - sales_chart.SIZE[1] - 40, *sales_chart.SIZE)
        if game.phase in ("plan", "plan2", "drive") and game.spot:
            plot = sales_chart.draw_plan(screen, rect, game)
            if game.planning():
                game.buttons["chart"] = plot.rect
        elif game.phase == "result":
            sales_chart.draw_result(screen, rect, game)


def click(game, pos):
    for name, rect in game.buttons.items():
        if rect.collidepoint(pos):
            if name.startswith("mini "):
                game.choose(name[5:])
            elif name in SPOT_NAMES:
                game.choose(name)
            elif name == "chart":
                game.change_scoops(sales_chart.clicked_load(game, pos) - game.scoops)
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
    """Start the game. The screens around a week of play (title, career, shop, AI Lab) are in app.py."""
    import app
    app.run(date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None)


if __name__ == "__main__":
    main()
