"""The screens around the game: title, opponent select, high scores, help, pass-the-keyboard and pause.

The idea in plain words: each screen is a small class with the same three
methods, so the main loop can drive any of them the same way:

    handle(event)    look at one PyGame event; return an action if the player
                     chose something (a string such as "quick", or a tuple such
                     as ("opponent", "rookie")), otherwise None
    update(seconds)  move the animations on
    draw(screen)     draw the whole 1240x576 window (PauseMenu only draws on top)

None of these screens knows anything about the game rules. They only show
choices and report which one was picked; the main loop decides what happens.

Pictures come from uisprites.get(name, scale). That module, or any single
picture in it, may be missing: then a plain box or plain text is drawn instead.
"""

import math

import pygame

from uikit import *

try:
    import uisprites
except Exception:                       # the sprite module is optional
    uisprites = None

try:
    from icecream import PRICE, COST, REPEAT_DROP
except Exception:                       # the help text still works without the game rules file
    PRICE, COST, REPEAT_DROP = 3.0, 1.0, 0.3

WIDTH, HEIGHT = WINDOW                  # 1240 x 576
SELECT_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)


# ---------------------------------------------------------------- small helpers

def sprite(name, scale=2):
    """A UI picture, or None if it (or the whole sprite module) is missing."""
    if uisprites is None:
        return None
    try:
        return uisprites.get(name, scale)
    except Exception:
        return None


def write_large(screen, string, pos, size, colour, times=2, centre=False, shadow=True):
    """Text bigger than the biggest font: draw it, then enlarge every pixel `times` times.

    Enlarging by a whole number keeps the letters as crisp as the pixel art.
    A dark copy underneath (the shadow) keeps it readable over the town.
    """
    def enlarged(text_colour):
        image = font(size).render(str(string), False, text_colour)
        return pygame.transform.scale(image, (image.get_width() * times, image.get_height() * times))

    image = enlarged(colour)
    rect = image.get_rect(center=pos) if centre else image.get_rect(topleft=pos)
    if shadow:
        screen.blit(enlarged(INK), rect.move(times * 2, times * 2))
    screen.blit(image, rect)
    return rect


def fits(string, size, width, times=1):
    """Would this text, enlarged `times` times, fit in `width` pixels?"""
    return font(size).size(str(string))[0] * times <= width


def dark_layer(screen, rect, alpha):
    """Darken part of the screen: a see-through ink-coloured sheet laid over it."""
    rect = pygame.Rect(rect)
    sheet = pygame.Surface(rect.size, pygame.SRCALPHA)
    sheet.fill((INK[0] // 2, INK[1] // 2, INK[2] // 2, alpha))
    screen.blit(sheet, rect)


def marker(screen, x, y, colour=PINK, size=14):
    """The small arrow that points at the highlighted choice (its tip is on the right)."""
    points = [(x, y - size // 2), (x + size, y), (x, y + size // 2)]
    pygame.draw.polygon(screen, INK, [(px + 3, py + 3) for px, py in points])
    pygame.draw.polygon(screen, colour, points)


def pips(screen, x, centre_y, filled, total=5, dim=False):
    """Difficulty as a row of stars (or plain squares if the star pictures are missing)."""
    for i in range(total):
        image = sprite("star_full" if i < filled else "star_empty", 2)
        if image is not None:
            if dim:
                image = image.copy()
                image.set_alpha(110)
            screen.blit(image, image.get_rect(midleft=(x, centre_y)))
            x += image.get_width() + 4
        else:
            square = pygame.Rect(x, centre_y - 8, 16, 16)
            pygame.draw.rect(screen, INK, square)
            if i < filled:
                pygame.draw.rect(screen, DIM if dim else YELLOW, square.inflate(-6, -6))
            x += 22


def heading(screen, title, hint=""):
    """The plain background and title bar shared by the full-window screens."""
    screen.fill(PANEL)
    pygame.draw.rect(screen, INK, (0, 0, WIDTH, 84))
    pygame.draw.rect(screen, PINK, (0, 84, WIDTH, 3))
    write(screen, title, (48, 18), "huge", PINK)
    if hint:
        write(screen, hint, (WIDTH - 48, 36), "mid", DIM, right=True)


class MenuList:
    """A column of choices. It remembers which one is highlighted and turns
    arrow keys, Enter and the mouse into "the player picked number i"."""

    def __init__(self, count, x, y, width, row_height):
        self.count, self.index = count, 0
        self.x, self.y, self.width, self.row_height = x, y, width, row_height

    def rect(self, i):
        return pygame.Rect(self.x, self.y + i * self.row_height, self.width, self.row_height)

    def row_under(self, pos):
        for i in range(self.count):
            if self.rect(i).collidepoint(pos):
                return i
        return None

    def handle(self, event):
        """Returns the number of the row that was picked, or None."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.index = (self.index - 1) % self.count      # wraps round at the ends
            elif event.key == pygame.K_DOWN:
                self.index = (self.index + 1) % self.count
            elif event.key in SELECT_KEYS:
                return self.index
        elif event.type == pygame.MOUSEMOTION:
            row = self.row_under(event.pos)
            if row is not None:
                self.index = row
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            row = self.row_under(event.pos)
            if row is not None:
                self.index = row
                return row
        return None


# ---------------------------------------------------------------- title screen

class TitleScreen:
    """The first screen: the logo and the main menu, over the town slowly sliding past.

    Actions: "career_new", "career_continue", "quick", "two_player", "lab",
    "scores", "achievements", "help", "quit".
    """

    LEFT = 64                 # everything lines up on this left edge
    MENU_TOP = 184
    ROW = 37

    def __init__(self, world_surface, has_save=False):
        self.world = world_surface
        self.time = 0.0
        # (action, label, one-line description)
        self.items = []
        if has_save:
            self.items.append(("career_continue", "CONTINUE CAREER", "Carry on your saved season from the start of its current week."))
            self.items.append(("career_new", "NEW CAREER", "Start a fresh five-week season. This replaces your saved one."))
        else:
            self.items.append(("career_new", "CAREER", "Five weeks, five different rivals, from random choices to trained networks. Earn money, buy upgrades."))
        self.items += [
            ("quick", "QUICK WEEK", "One week of real Durham weather against a rival you pick."),
            ("two_player", "TWO PLAYERS", "Take turns on one keyboard. Player 2 drives the blue truck."),
            ("lab", "AI LAB", "Watch the algorithms work: A* searching the map, the rival's network thinking."),
            ("scores", "HIGH SCORES", "The best seasons played on this computer."),
            ("achievements", "ACHIEVEMENTS", "Badges you have earned, and the ones still to get."),
            ("help", "HOW TO PLAY", "The rules in three short pages."),
            ("quit", "QUIT", "Close the game."),
        ]
        self.menu = MenuList(len(self.items), self.LEFT - 34, self.MENU_TOP, 420, self.ROW)

    def handle(self, event):
        picked = self.menu.handle(event)
        return self.items[picked][0] if picked is not None else None

    def update(self, seconds):
        self.time += seconds

    def draw_town(self, screen):
        """The town behind everything, drifting slowly round a loop."""
        if self.world is None or self.world.get_width() < WIDTH or self.world.get_height() < HEIGHT:
            screen.fill(PANEL)
            return
        spare_x = self.world.get_width() - WIDTH
        spare_y = self.world.get_height() - HEIGHT
        # Two slow waves of different lengths, so the view wanders instead of going back and forth.
        x = round(spare_x * (0.5 + 0.35 * math.sin(self.time * 0.05)))
        y = round(spare_y * (0.5 + 0.30 * math.sin(self.time * 0.037 + 1.0)))
        screen.blit(self.world, (0, 0), (x, y, WIDTH, HEIGHT))

    def draw_logo(self, screen):
        """The logo picture, or the game's name in big letters. Returns the y just below it."""
        for scale in (4, 3, 2, 1):                  # the biggest size that fits the space
            logo = sprite("logo", scale)
            if logo is not None and logo.get_width() <= 700 and logo.get_height() <= 116:
                screen.blit(logo, (self.LEFT, 18))
                return 18 + logo.get_height() + 10
        name = write_large(screen, "ICE CREAM TRUCK", (self.LEFT, 18), "huge", PINK, times=2)
        write_large(screen, "D U R H A M", (self.LEFT + 4, name.bottom - 12), "big", CREAM, times=1)
        return name.bottom + 22

    def draw(self, screen):
        self.draw_town(screen)
        dark_layer(screen, (0, 0, WIDTH, HEIGHT), 150)                  # the whole town, dimmed
        dark_layer(screen, (0, 0, 520, HEIGHT - 44), 170)               # darker still behind the menu column
        pygame.draw.rect(screen, INK, (520, 0, 3, HEIGHT - 44))

        below_logo = self.draw_logo(screen)
        write(screen, "The best upgrades are algorithms.", (self.LEFT + 4, below_logo), "big", MINT)

        # ---- the menu: one clean column ----
        for i, (action, label, text) in enumerate(self.items):
            row = self.menu.rect(i)
            chosen = i == self.menu.index
            if chosen:
                bob = round(3 * math.sin(self.time * 5))                # the marker rocks gently
                marker(screen, row.x + 6 + bob, row.centery)
            write(screen, label, (self.LEFT, row.centery - 13), "big", PINK if chosen else CREAM)

        # ---- what the highlighted choice does ----
        action, label, text = self.items[self.menu.index]
        note = box(screen, (572, 344, 620, 168), PANEL)
        write(screen, label, (note.x + 22, note.y + 16), "big", PINK)
        write_wrapped(screen, text, (note.x + 22, note.y + 56), "big", CREAM, note.w - 44, line_gap=4)
        write(screen, "Up / Down: choose     Enter: select", (note.x + 22, note.bottom - 28), "small", DIM)

        # ---- the footer: the three things the course covered ----
        strip = pygame.Rect(0, HEIGHT - 44, WIDTH, 44)
        pygame.draw.rect(screen, INK, strip)
        parts = [("icon_astar", "A* pathfinding"), ("icon_thermo", "machine learning"), ("icon_brain", "reinforcement learning")]
        x = self.LEFT
        for i, (icon_name, words) in enumerate(parts):
            icon = sprite(icon_name, 2)
            if icon is not None:
                screen.blit(icon, icon.get_rect(midleft=(x, strip.centery)))
                x += icon.get_width() + 8
            x = write(screen, words, (x, strip.centery - 9), "mid", DIM).right
            if i < len(parts) - 1:
                x = write(screen, "  /  ", (x, strip.centery - 9), "mid", BOX).right


# ---------------------------------------------------------------- opponent select

class OpponentSelect:
    """Pick a rival for Quick Week or the AI Lab: five cards in a row, easiest on the left.

    roster: a list of dicts {"key", "name", "title", "text", "available", "difficulty"}.
    Actions: ("opponent", key) or "back". A rival that is not trained yet can be
    looked at but not picked.
    """

    CARD_W, CARD_H, GAP, TOP = 216, 236, 16, 112

    def __init__(self, roster, heading_text="CHOOSE YOUR RIVAL"):
        self.roster = list(roster)
        self.heading_text = heading_text
        self.time = 0.0
        # Start on the first rival that can actually be played.
        self.index = 0
        for i, rival in enumerate(self.roster):
            if rival.get("available", True):
                self.index = i
                break

    def card(self, i):
        total = len(self.roster) * self.CARD_W + (len(self.roster) - 1) * self.GAP
        left = (WIDTH - total) // 2
        return pygame.Rect(left + i * (self.CARD_W + self.GAP), self.TOP, self.CARD_W, self.CARD_H)

    def card_under(self, pos):
        for i in range(len(self.roster)):
            if self.card(i).collidepoint(pos):
                return i
        return None

    def pick(self):
        """The action for choosing the highlighted rival, or None if it cannot be played."""
        if not self.roster:
            return None
        rival = self.roster[self.index]
        return ("opponent", rival["key"]) if rival.get("available", True) else None

    def handle(self, event):
        count = len(self.roster)
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "back"
            if count == 0:
                return None
            if event.key == pygame.K_LEFT:
                self.index = (self.index - 1) % count
            elif event.key == pygame.K_RIGHT:
                self.index = (self.index + 1) % count
            elif pygame.K_1 <= event.key <= pygame.K_9 and event.key - pygame.K_1 < count:
                self.index = event.key - pygame.K_1             # a number key moves the highlight
            elif event.key in SELECT_KEYS:
                return self.pick()
        elif event.type == pygame.MOUSEMOTION:
            i = self.card_under(event.pos)
            if i is not None:
                self.index = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            i = self.card_under(event.pos)
            if i is not None:
                self.index = i
                return self.pick()
        return None

    def update(self, seconds):
        self.time += seconds

    def draw(self, screen):
        heading(screen, self.heading_text, "Left / Right or 1-5     Enter: play     Esc: back")
        for i, rival in enumerate(self.roster):
            rect = self.card(i)
            chosen = i == self.index
            available = rival.get("available", True)
            if chosen:
                rect = rect.move(0, -6)                                  # the highlighted card lifts a little
                marker_y = rect.bottom + 14 + round(2 * math.sin(self.time * 5))
                pygame.draw.polygon(screen, PINK, [(rect.centerx - 10, marker_y + 12), (rect.centerx + 10, marker_y + 12), (rect.centerx, marker_y)])
            box(screen, rect, BOX if available else PANEL, PINK if chosen else INK)
            name_colour = CREAM if available else DIM
            write(screen, str(i + 1), (rect.x + 14, rect.y + 12), "big", PINK if chosen else DIM)
            write(screen, "LEVEL", (rect.right - 14, rect.y + 12), "tiny", DIM, right=True)
            write(screen, f"{rival.get('difficulty', 0)} of 5", (rect.right - 14, rect.y + 26), "tiny", DIM, right=True)
            # The name: big if it fits the card, otherwise one size down.
            name = str(rival.get("name", rival.get("key", "?"))).upper()
            size = "big" if fits(name, "big", rect.w - 28) else "mid"
            y = rect.y + 54
            for line in wrap(name, size, rect.w - 28):
                y = write(screen, line, (rect.x + 14, y), size, name_colour).bottom + 2
            y = write_wrapped(screen, rival.get("title", ""), (rect.x + 14, y + 6), "small", DIM, rect.w - 28)
            pips(screen, rect.x + 14, rect.bottom - 58, rival.get("difficulty", 0), dim=not available)
            if available:
                write(screen, "READY", (rect.x + 14, rect.bottom - 32), "small", MINT)
            else:
                lock = sprite("lock", 2)
                x = rect.x + 14
                if lock is not None:
                    screen.blit(lock, lock.get_rect(midleft=(x, rect.bottom - 24)))
                    x += lock.get_width() + 6
                write(screen, "not trained yet", (x, rect.bottom - 32), "small", ORANGE)

        if not self.roster:
            write(screen, "No rivals to show.", (WIDTH // 2, 240), "big", DIM, centre=True)
            return
        # ---- the highlighted rival, described in full ----
        rival = self.roster[self.index]
        available = rival.get("available", True)
        note = box(screen, (48, 388, WIDTH - 96, 168), INK, PINK)
        write(screen, str(rival.get("name", "")).upper(), (note.x + 24, note.y + 18), "big", PINK)
        write(screen, rival.get("title", ""), (note.right - 24, note.y + 24), "mid", DIM, right=True)
        y = write_wrapped(screen, rival.get("text", ""), (note.x + 24, note.y + 56), "big", CREAM, note.w - 48, line_gap=4)
        if available:
            write(screen, "Press Enter to play against this rival.", (note.x + 24, note.bottom - 32), "small", MINT)
        else:
            write(screen, "Not trained yet: train this rival first (see train_rival.py), then come back.", (note.x + 24, note.bottom - 32), "small", ORANGE)


# ---------------------------------------------------------------- high scores

class ScoresScreen:
    """The high-score table. scores: a list of {"name", "score", "stars", "date"}, best first.

    Action: "back" (Esc, Enter or a click).
    """

    ROWS_SHOWN = 8
    COLUMNS = {"rank": 150, "name": 250, "stars": 640, "score": 900, "date": 1090}    # x of each column

    def __init__(self, scores, unit="$"):
        self.scores = list(scores)[:self.ROWS_SHOWN]
        self.unit = unit                # what is written in front of the score
        self.time = 0.0

    def handle(self, event):
        if event.type == pygame.KEYDOWN and (event.key == pygame.K_ESCAPE or event.key in SELECT_KEYS):
            return "back"
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return "back"
        return None

    def update(self, seconds):
        self.time += seconds

    def draw(self, screen):
        heading(screen, "HIGH SCORES", "Esc or Enter: back")
        if not self.scores:
            trophy = sprite("trophy", 4)
            if trophy is not None:
                screen.blit(trophy, trophy.get_rect(center=(WIDTH // 2, 210)))
            write(screen, "NO SCORES YET", (WIDTH // 2, 290), "huge", CREAM, centre=True)
            write(screen, "Finish a career and your name goes here.", (WIDTH // 2, 344), "big", DIM, centre=True)
            write(screen, "The first one is always a record.", (WIDTH // 2, 380), "mid", MINT, centre=True)
            return

        col = self.COLUMNS
        write(screen, "RANK", (col["rank"], 108), "small", DIM, centre=True)
        write(screen, "NAME", (col["name"], 100), "small", DIM)
        write(screen, "STARS", (col["stars"], 100), "small", DIM)
        write(screen, "SCORE", (col["score"], 100), "small", DIM, right=True)
        write(screen, "DATE", (col["date"], 100), "small", DIM, right=True)
        medals = ["medal_gold", "medal_silver", "medal_bronze"]
        medal_colours = [YELLOW, CREAM, ORANGE]
        for i, entry in enumerate(self.scores):
            row = pygame.Rect(96, 126 + i * 54, WIDTH - 192, 48)
            box(screen, row, BOX, PINK if i == 0 else INK)
            mid = row.centery
            medal = sprite(medals[i], 2) if i < 3 else None
            if medal is not None:
                screen.blit(medal, medal.get_rect(center=(col["rank"], mid)))
            else:
                write(screen, str(i + 1), (col["rank"], mid), "big", medal_colours[i] if i < 3 else DIM, centre=True)
            write(screen, str(entry.get("name", "?"))[:22], (col["name"], mid - 13), "big", CREAM)
            star = sprite("star_full", 2)
            x = col["stars"]
            if star is not None:
                screen.blit(star, star.get_rect(midleft=(x, mid)))
                x += star.get_width() + 8
                write(screen, f"x {entry.get('stars', 0)}", (x, mid - 13), "big", YELLOW)
            else:
                write(screen, f"{entry.get('stars', 0)} stars", (x, mid - 13), "big", YELLOW)
            score = entry.get("score", 0)
            try:
                score_text = f"{self.unit}{score:,.0f}"
            except (TypeError, ValueError):
                score_text = str(score)
            write(screen, score_text, (col["score"], mid - 13), "big", MINT, right=True)
            write(screen, str(entry.get("date", "")), (col["date"], mid - 9), "mid", DIM, right=True)


# ---------------------------------------------------------------- how to play

class HelpScreen:
    """How to play, in three pages of big plain sentences. Left/Right turn the page.

    Action: "back" (Esc, or Enter).
    """

    def __init__(self):
        self.page = 0
        self.time = 0.0
        drop = f"{REPEAT_DROP:.0%}"
        # Each page: a title, then blocks of (coloured label, label colour, sentence, picture name, upgrade name).
        self.pages = [
            ("HOW A DAY GOES", [
                ("1  FORECAST", MINT, "Each morning you see a forecast of today's high. Hotter days sell more ice cream.", None, ""),
                ("2  CHOOSE", PINK, f"Pick one of five spots and how many scoops to load. A scoop costs ${COST:.0f} and sells for ${PRICE:.0f}.", None, ""),
                ("3  DRIVE", CREAM, "Your truck drives there. Then the REAL temperature decides how many people buy.", None, ""),
                ("MELTED", RED, "Scoops you loaded but did not sell. You paid for them and they are gone.", None, ""),
                ("RAN OUT", ORANGE, "Customers came but the truck was empty. That is profit you missed.", None, ""),
            ]),
            ("TWO RULES TO REMEMBER", [
                ("SHARING SPLITS", BLUE, "If you and the rival park at the same spot, you split its customers. You only learn where the rival went once you are both driving.", None, ""),
                ("YESTERDAY'S SPOT", ORANGE, f"A spot that had a truck yesterday has {drop} fewer customers today. That counts for either truck.", None, ""),
                ("SO THINK AHEAD", MINT, "The best spot today is not just the hottest one. Guess where the other truck will go, and remember where trucks were yesterday.", None, ""),
            ]),
            ("THREE ALGORITHMS, THREE UPGRADES", [
                ("A* PATHFINDING", PINK, "Finds the cheapest route to your spot. You start with a paper map. Buy the A* GPS to drive the cheapest route.", "icon_astar", "Upgrade: A* GPS"),
                ("MACHINE LEARNING", MINT, "A model trained on real Durham weather makes the forecast. You start with grandpa's almanac. Buy better forecasts: your ML model, then the satellite.", "icon_thermo", "Upgrade: My ML model"),
                ("REINFORCEMENT LEARNING", BLUE, "Three of the five rivals are neural networks that learned by playing. Buy the Rival radar to see how it rates each spot before you choose.", "icon_brain", "Upgrade: Rival radar"),
            ]),
        ]

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE or event.key in SELECT_KEYS:
                return "back"
            if event.key == pygame.K_RIGHT:
                self.page = min(self.page + 1, len(self.pages) - 1)
            elif event.key == pygame.K_LEFT:
                self.page = max(self.page - 1, 0)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # Clicking the right half turns forward, the left half turns back.
            step = 1 if event.pos[0] >= WIDTH // 2 else -1
            self.page = max(0, min(len(self.pages) - 1, self.page + step))
        return None

    def update(self, seconds):
        self.time += seconds

    def draw(self, screen):
        title, blocks = self.pages[self.page]
        heading(screen, title, "Left / Right: turn page     Esc: back")
        label_x, text_x, text_w = 64, 400, WIDTH - 400 - 64
        # Space the blocks evenly down the page, whatever their number.
        top, bottom = 108, HEIGHT - 52
        slot = (bottom - top) // len(blocks)
        for i, (label, colour, sentence, picture, upgrade) in enumerate(blocks):
            y = top + i * slot
            pygame.draw.rect(screen, colour, (label_x - 16, y + 4, 6, slot - 20))    # a coloured bar ties label to text
            x = label_x
            icon = sprite(picture, 2) if picture else None
            write(screen, label, (x, y + 2), "big", colour)
            if upgrade:
                write(screen, upgrade, (x, y + 36), "mid", YELLOW)
            if icon is not None:
                screen.blit(icon, (x, y + 64))
            write_wrapped(screen, sentence, (text_x, y + 2), "big", CREAM, text_w, line_gap=4)

        # ---- which page this is ----
        for i in range(len(self.pages)):
            dot = pygame.Rect(0, 0, 16, 16)
            dot.center = (WIDTH // 2 + (i - (len(self.pages) - 1) / 2) * 30, HEIGHT - 26)
            pygame.draw.rect(screen, INK, dot)
            pygame.draw.rect(screen, PINK if i == self.page else BOX, dot.inflate(-6, -6))
        write(screen, f"page {self.page + 1} of {len(self.pages)}", (WIDTH - 64, HEIGHT - 34), "small", DIM, right=True)
        if self.page < len(self.pages) - 1:
            write(screen, "next: Right arrow", (64, HEIGHT - 34), "small", DIM)
        else:
            write(screen, "The best upgrades are algorithms.", (64, HEIGHT - 34), "small", MINT)


# ---------------------------------------------------------------- pass the keyboard

class PassScreen:
    """Two-player hot-seat: covers the WHOLE window so the next player cannot see the last choice.

    Action: "ready" (Enter or Space).
    """

    def __init__(self, player_name, colour, message=""):
        self.player_name, self.colour, self.message = str(player_name), tuple(colour), str(message)
        self.time = 0.0

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key in SELECT_KEYS:
            return "ready"
        return None

    def update(self, seconds):
        self.time += seconds

    def draw(self, screen):
        screen.fill(INK)                                         # nothing of the game shows through
        pygame.draw.rect(screen, self.colour, (0, 0, WIDTH, 18))
        pygame.draw.rect(screen, self.colour, (0, HEIGHT - 18, WIDTH, 18))
        line = f"{self.player_name.upper()}, YOUR TURN"
        times = 2 if fits(line, "huge", WIDTH - 120, 2) else 1
        write_large(screen, line, (WIDTH // 2, 170), "huge", self.colour, times=times, centre=True, shadow=False)
        y = 262
        for text_line in wrap(self.message, "big", WIDTH - 240):
            y = write(screen, text_line, (WIDTH // 2, y), "big", CREAM, centre=True).bottom + 22
        prompt = box(screen, (WIDTH // 2 - 330, 396, 660, 100), PANEL, self.colour)
        if (self.time * 1.5) % 1.0 < 0.75:                       # a slow blink draws the eye
            write(screen, "PRESS ENTER", (prompt.centerx, prompt.y + 32), "big", self.colour, centre=True)
        write(screen, "when the other player isn't looking", (prompt.centerx, prompt.y + 66), "big", CREAM, centre=True)


# ---------------------------------------------------------------- pause

class PauseMenu:
    """A small box in the middle, drawn ON TOP of the running game (it does not clear the screen).

    Actions: "resume", "toggle_sound", "toggle_lab", "menu". Esc also resumes.
    The menu flips its own ON/OFF labels when toggled; the main loop should
    flip the real setting when it receives the action.
    """

    BOX_W, BOX_H = 480, 300

    def __init__(self, sound_on=True, lab_on=False):
        self.sound_on, self.lab_on = bool(sound_on), bool(lab_on)
        self.time = 0.0
        self.actions = ["resume", "toggle_sound", "toggle_lab", "menu"]
        self.frame = pygame.Rect(0, 0, self.BOX_W, self.BOX_H)
        self.frame.center = (WIDTH // 2, HEIGHT // 2)
        self.menu = MenuList(len(self.actions), self.frame.x + 24, self.frame.y + 84, self.BOX_W - 48, 46)

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "resume"
        picked = self.menu.handle(event)
        if picked is None:
            return None
        action = self.actions[picked]
        if action == "toggle_sound":
            self.sound_on = not self.sound_on
        elif action == "toggle_lab":
            self.lab_on = not self.lab_on
        return action

    def update(self, seconds):
        self.time += seconds

    def draw(self, screen):
        dark_layer(screen, (0, 0, WIDTH, HEIGHT), 170)
        box(screen, self.frame, PANEL, INK, 6)
        pygame.draw.rect(screen, PINK, (self.frame.x + 6, self.frame.y + 6, self.frame.w - 12, 3))
        write(screen, "PAUSED", (self.frame.centerx, self.frame.y + 44), "huge", PINK, centre=True)
        rows = [("RESUME", None), ("SOUND", self.sound_on), ("AI LAB OVERLAYS", self.lab_on), ("QUIT TO MENU", None)]
        for i, (label, state) in enumerate(rows):
            row = self.menu.rect(i).inflate(0, -6)
            chosen = i == self.menu.index
            box(screen, row, BOX, PINK if chosen else INK)
            if chosen:
                marker(screen, row.x + 14 + round(2 * math.sin(self.time * 5)), row.centery, size=12)
            write(screen, label, (row.x + 40, row.centery - 9), "mid", PINK if chosen else CREAM)
            if state is not None:
                if i == 1:
                    icon = sprite("sound_on" if state else "sound_off", 2)
                    if icon is not None:
                        screen.blit(icon, icon.get_rect(midright=(row.right - 70, row.centery)))
                write(screen, "ON" if state else "OFF", (row.right - 18, row.centery - 9), "mid", MINT if state else DIM, right=True)
