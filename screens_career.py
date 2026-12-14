"""The career mode's screens: week intro, upgrade shop, week end, season end, achievements.

The idea in plain words: each screen is a small class with the same three
methods, so the main loop can drive any of them the same way:

    handle(event)    look at one PyGame event; return an action if the player
                     chose something (a string such as "start", or a tuple such
                     as ("buy", "gps")), otherwise None
    update(seconds)  move the animations on
    draw(screen)     draw the whole 1240x576 window

The screens only SHOW the career (career.py holds the rules and the numbers).
The one thing to know: the shop does not take your money itself. It returns
("buy", key) and the main loop calls career.buy(key). (Make the shop with
ShopScreen(career, buys=True) if you want it to do the buying itself.)

The three upgrades that are algorithms from the course carry a coloured tag
(A*, MACHINE LEARNING, REINFORCEMENT LEARNING) wherever they appear.

Pictures come from uisprites.get(name, scale). That module, or any single
picture, may be missing: then a plain shape is drawn instead.
"""

from datetime import timedelta

import pygame

from uikit import *
import career as rules

try:
    import uisprites
except Exception:                       # the sprite module is optional
    uisprites = None

WIDTH, HEIGHT = WINDOW                  # 1240 x 576
HEADER_H = 84                           # the dark title bar at the top
FOOTER_Y = 522                          # where the bottom row of buttons sits
ENTER_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)

# One colour per course concept, used for the tags on the upgrade cards.
CONCEPT_COLOUR = {"A*": ORANGE, "Machine learning": MINT, "Reinforcement learning": BLUE}
PLAIN_TAG = "TRUCK PART"                # the tag on upgrades that are not an algorithm


# ---------------------------------------------------------------- small helpers

def sprite(name, scale=2):
    """A UI picture, or None if it (or the whole sprite module) is missing."""
    if uisprites is None:
        return None
    try:
        return uisprites.get(name, scale)
    except Exception:
        return None


def draw_icon(screen, name, centre, scale=3):
    """Draw a UI picture centred on a point. Without the picture: a plain square with its first letter."""
    image = sprite(name, scale)
    if image is not None:
        return screen.blit(image, image.get_rect(center=centre))
    side = 16 * scale
    rect = box(screen, pygame.Rect(0, 0, side, side).move(centre[0] - side // 2, centre[1] - side // 2), PANEL)
    letter = name.replace("icon_", "")[:1].upper()
    write(screen, letter, rect.center, "big" if scale >= 3 else "small", DIM, centre=True)
    return rect


def draw_star(screen, centre, full, scale=3):
    """A star, gold if `full`, dark if not. Without the picture: a plain diamond."""
    image = sprite("star_full" if full else "star_empty", scale)
    if image is not None:
        return screen.blit(image, image.get_rect(center=centre))
    r = 7 * scale
    x, y = centre
    pygame.draw.polygon(screen, INK, [(x, y - r), (x + r, y), (x, y + r), (x - r, y)])
    r -= 3
    pygame.draw.polygon(screen, YELLOW if full else BOX, [(x, y - r), (x + r, y), (x, y + r), (x - r, y)])
    return pygame.Rect(x - r, y - r, 2 * r, 2 * r)


def draw_stars(screen, left, centre_y, earned, scale=2, total=3):
    """A row of stars, the first `earned` of them gold. Returns the x just after the row."""
    step = 16 * scale + 2
    for i in range(total):
        draw_star(screen, (left + step // 2 + i * step, centre_y), i < earned, scale)
    return left + total * step


def header(screen, title, note=""):
    """The plain background and dark title bar every career screen starts with."""
    screen.fill(PANEL)
    pygame.draw.rect(screen, INK, (0, 0, WIDTH, HEADER_H))
    pygame.draw.rect(screen, PINK, (0, HEADER_H, WIDTH, 3))
    title_rect = write(screen, title, (32, 18), "huge", PINK)
    if note:
        write(screen, note, (title_rect.right + 28, 38), "mid", CREAM)


def draw_bank(screen, amount, label="IN THE BANK"):
    """The bank balance, large, at the right of the title bar."""
    number = write(screen, dollars(amount), (WIDTH - 32, 18), "huge", YELLOW, right=True)
    coin = draw_icon(screen, "coin", (number.left - 34, 42), 3)
    write(screen, label, (coin.left - 12, 36), "small", DIM, right=True)


def dollars(amount):
    """$1,240 or -$40 (uikit.money always adds a plus sign, which is wrong for a balance)."""
    return f"{'-' if amount < 0 else ''}${abs(amount):,.0f}"


def date_range(monday):
    """'Mon 9 Jun to Sun 15 Jun 2025'."""
    sunday = monday + timedelta(days=6)
    return f"Mon {monday.day} {monday.strftime('%b')} to Sun {sunday.day} {sunday.strftime('%b')} {sunday.year}"


def concept_tag(screen, concept, pos, size="tiny"):
    """The coloured tag that marks an upgrade as one of the course's algorithms. Returns its rect."""
    label = concept.upper() if concept else PLAIN_TAG
    width, height = font(size).size(label)
    rect = pygame.Rect(pos[0], pos[1], width + 14, height + 6)
    if concept:
        box(screen, rect, CONCEPT_COLOUR[concept], INK, 2)
        write(screen, label, rect.center, size, INK, centre=True)
    else:
        box(screen, rect, PANEL, INK, 2)
        write(screen, label, rect.center, size, DIM, centre=True)
    return rect


def clicked(event, buttons):
    """The name of the button a left click landed on, or None."""
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        for name, rect in buttons.items():
            if rect.collidepoint(event.pos):
                return name
    return None


def fit_size(string, sizes, width):
    """The first font size in `sizes` at which the text fits in `width` pixels (the last one if none do)."""
    for size in sizes:
        if font(size).size(string)[0] <= width:
            return size
    return sizes[-1]


# ---------------------------------------------------------------- week intro

class WeekIntroScreen:
    """Before a week starts: who you face, what the stars need, and the truck you have.

    opponent: {"key", "name", "title", "text"} from the main loop.
    Actions: "start" (Enter, Space or the START button), "menu" (Esc or the MENU button).
    """

    def __init__(self, career, opponent):
        self.career = career
        self.opponent = opponent
        self.buttons = {}
        self.time = 0.0

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in ENTER_KEYS or event.key == pygame.K_SPACE:
                return "start"
            if event.key == pygame.K_ESCAPE:
                return "menu"
        return clicked(event, self.buttons)

    def update(self, seconds):
        self.time += seconds

    def draw_ladder(self, screen):
        """Five boxes, one per week: stars for the weeks done, a marker on this one."""
        career = self.career
        width, gap = 228, 12
        for i in range(rules.SEASON_WEEKS):
            rect = pygame.Rect(32 + i * (width + gap), 100, width, 44)
            now = i == career.week_index
            box(screen, rect, BOX if i <= career.week_index else PANEL, PINK if now else INK)
            write(screen, f"WEEK {i + 1}", (rect.x + 14, rect.y + 14), "small", CREAM if i <= career.week_index else DIM)
            if i < len(career.stars):
                draw_stars(screen, rect.right - 116, rect.centery, career.stars[i], 2)
            elif now:
                write(screen, "THIS WEEK", (rect.right - 14, rect.y + 14), "small", PINK, right=True)
            else:
                write(screen, f"target {dollars(rules.STAR_TARGETS[i])}", (rect.right - 14, rect.y + 15), "tiny", DIM, right=True)

    def draw_rival(self, screen, rect):
        opponent = self.opponent
        box(screen, rect)
        pygame.draw.rect(screen, BLUE, (rect.x + 3, rect.y + 3, 8, rect.h - 6))       # blue, like the rival's truck
        x, width = rect.x + 28, rect.w - 46
        write(screen, "YOU ARE UP AGAINST", (x, rect.y + 16), "small", BLUE)
        name = str(opponent.get("name", "The rival"))
        y = write(screen, name, (x, rect.y + 38), fit_size(name, ["huge", "big"], width), CREAM).bottom + 4
        if opponent.get("title"):
            y = write_wrapped(screen, opponent["title"], (x, y), "mid", BLUE, width) + 6
        write_wrapped(screen, opponent.get("text", ""), (x, y), "small", CREAM, width, 5)

    def draw_targets(self, screen, rect):
        box(screen, rect)
        x = rect.x + 20
        write(screen, "THREE STARS TO EARN", (x, rect.y + 16), "small", YELLOW)
        name = str(self.opponent.get("name", "the rival"))
        rows = [("Make a profit", "End the week with more than $0."),
                (f"Beat {name}", "Earn more than the blue truck does over the week."),
                (f"Earn {dollars(self.career.star_target())} or more", "The target rises every week.")]
        for i, (title, text) in enumerate(rows):
            y = rect.y + 42 + i * 50
            draw_star(screen, (x + 20, y + 22), True, 2)
            write(screen, title, (x + 52, y), fit_size(title, ["big", "mid"], rect.w - 92), CREAM)
            write(screen, text, (x + 52, y + 26), "small", DIM)

    def draw_kit(self, screen):
        """Your truck: the six upgrades as a row of small cards."""
        career = self.career
        write(screen, "YOUR TRUCK", (32, 368), "small", PINK)
        width, gap = 188, 10
        for i, (key, upgrade) in enumerate(rules.UPGRADES.items()):
            level = career.levels[key]
            rect = pygame.Rect(32 + i * (width + gap), 390, width, 118)
            box(screen, rect)
            draw_icon(screen, upgrade["icon"][level], (rect.x + 36, rect.y + 36), 3)
            write(screen, upgrade["name"].upper(), (rect.x + 70, rect.y + 14), "small", DIM)
            top = len(upgrade["tiers"]) - 1
            write(screen, f"level {level} of {top}", (rect.x + 70, rect.y + 34), "tiny", MINT if level else DIM)
            tier_name = career.tier(key)["name"]
            write(screen, tier_name, (rect.x + 12, rect.y + 66), fit_size(tier_name, ["mid", "small"], width - 24), CREAM)
            concept_tag(screen, upgrade["concept"], (rect.x + 12, rect.y + 88))

    def draw(self, screen):
        career = self.career
        header(screen, f"WEEK {min(career.week_index + 1, rules.SEASON_WEEKS)} OF {rules.SEASON_WEEKS}", date_range(career.monday()))
        draw_bank(screen, career.bank)
        self.draw_ladder(screen)
        self.draw_rival(screen, pygame.Rect(32, 156, 640, 200))
        self.draw_targets(screen, pygame.Rect(684, 156, 524, 200))
        self.draw_kit(screen)
        self.buttons = {
            "menu": button(screen, (32, FOOTER_Y, 150, 42), "MENU", BOX, CREAM),
            "start": button(screen, (WIDTH - 32 - 260, FOOTER_Y, 260, 42), "START THE WEEK", PINK),
        }
        write(screen, "Enter: start     Esc: menu", (WIDTH // 2, FOOTER_Y + 21), "small", DIM, centre=True)


# ---------------------------------------------------------------- the shop

class ShopScreen:
    """Spend the bank on upgrades: six cards in a 3 x 2 grid.

    Actions: ("buy", key) when the player asks for an upgrade they can afford,
             "continue" to leave.
    The main loop calls career.buy(key). With buys=True the screen calls it
    itself (and still returns the action, so a sound can be played).

    Keys: arrows move between cards (down from the bottom row reaches CONTINUE),
    1 to 6 jump to a card, Enter buys the chosen card or presses CONTINUE,
    C or Esc continues. Mouse: click a card to choose it, click its button to buy.
    """

    COLUMNS, CARD_W, CARD_H, GAP = 3, 384, 204, 12
    CONTINUE = 6                        # the position after the six cards

    def __init__(self, career, buys=False):
        self.career = career
        self.buys = buys
        self.keys = list(rules.UPGRADES)
        self.selected = 0
        self.buttons = {}               # "buy_gps" ... and "continue"
        self.time = 0.0
        self.flash = {}                 # {key: seconds left} for a card that was just bought
        self.shake = 0.0                # seconds left of the "can't buy" wobble
        self.message = ""
        self.seen_levels = dict(career.levels)

    def card(self, i):
        left = (WIDTH - self.COLUMNS * self.CARD_W - (self.COLUMNS - 1) * self.GAP) // 2
        return pygame.Rect(left + (i % self.COLUMNS) * (self.CARD_W + self.GAP),
                           98 + (i // self.COLUMNS) * (self.CARD_H + 8), self.CARD_W, self.CARD_H)

    def why_not(self, key):
        """The reason an upgrade can't be bought, or '' if it can."""
        tier = self.career.next_tier(key)
        if tier is None:
            return "FULLY UPGRADED"
        if self.career.bank < tier["cost"]:
            return f"NEED {dollars(tier['cost'] - self.career.bank)} MORE"
        return ""

    def try_buy(self, key):
        reason = self.why_not(key)
        if reason:
            self.shake = 0.3
            self.message = "Already fully upgraded." if self.career.next_tier(key) is None else "Not enough in the bank for that yet."
            return None
        if self.buys:
            self.career.buy(key)
        return ("buy", key)

    def move(self, dx, dy):
        if self.selected == self.CONTINUE:
            if dy < 0:
                self.selected = len(self.keys) - 1
            return
        column, row = self.selected % self.COLUMNS, self.selected // self.COLUMNS
        if dy > 0 and row == 1:
            self.selected = self.CONTINUE
            return
        column = max(0, min(self.COLUMNS - 1, column + dx))
        row = max(0, min(1, row + dy))
        self.selected = row * self.COLUMNS + column

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_c, pygame.K_ESCAPE):
                return "continue"
            if event.key in ENTER_KEYS or event.key == pygame.K_SPACE:
                if self.selected == self.CONTINUE:
                    return "continue"
                return self.try_buy(self.keys[self.selected])
            moves = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
            if event.key in moves:
                self.move(*moves[event.key])
            elif pygame.K_1 <= event.key <= pygame.K_6:
                self.selected = event.key - pygame.K_1
        name = clicked(event, self.buttons)
        if name == "continue":
            return "continue"
        if name is not None:
            self.selected = self.keys.index(name[4:])           # "buy_gps" -> "gps"
            return self.try_buy(name[4:])
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i in range(len(self.keys)):
                if self.card(i).collidepoint(event.pos):
                    self.selected = i
        return None

    def update(self, seconds):
        self.time += seconds
        self.shake = max(0.0, self.shake - seconds)
        self.flash = {key: left - seconds for key, left in self.flash.items() if left > seconds}
        # Notice a purchase, whoever made it, so the card can flash.
        for key, level in self.career.levels.items():
            if level != self.seen_levels.get(key):
                self.flash[key] = 0.6
                self.message = f"Bought: {self.career.tier(key)['name']}"
        self.seen_levels = dict(self.career.levels)

    def draw_card(self, screen, i, key):
        career, upgrade = self.career, rules.UPGRADES[key]
        rect = self.card(i)
        chosen = i == self.selected
        if chosen and self.shake > 0:                           # a quick wobble says "no"
            rect = rect.move(4 if int(self.shake * 30) % 2 else -4, 0)
        level, next_tier, reason = career.levels[key], career.next_tier(key), self.why_not(key)
        concept = upgrade["concept"]
        edge, edge_width = (YELLOW, 4) if chosen else (INK, 3)
        if key in self.flash and int(self.flash[key] * 12) % 2:  # just bought: the edge blinks mint
            edge, edge_width = MINT, 7
        box(screen, rect, BOX, edge, edge_width)
        x, y, width = rect.x + 14, rect.y + 12, rect.w - 28
        if concept:                                             # a stripe in the concept's colour down the left edge
            pygame.draw.rect(screen, CONCEPT_COLOUR[concept], (rect.x + 4, rect.y + 4, 6, rect.h - 8))
            x, width = x + 6, width - 6

        # top: the picture, the name, the concept tag, and what you have now
        slot = box(screen, (x, y, 58, 58), PANEL, INK, 2)
        draw_icon(screen, upgrade["icon"][level], slot.center, 3)
        write(screen, upgrade["name"].upper(), (x + 70, y - 5), "big", CREAM)
        concept_tag(screen, concept, (x + 70, y + 21), "small")
        write(screen, f"Now: {career.tier(key)['name']}", (x + 70, y + 46), "small", DIM)
        write(screen, str(i + 1), (rect.right - 14, y - 2), "small", YELLOW if chosen else DIM, right=True)
        # one square per tier you can buy, filled for the ones you own
        tiers = len(upgrade["tiers"]) - 1
        for t in range(tiers):
            pip = pygame.Rect(rect.right - 14 - (tiers - t) * 16, y + 48, 12, 12)
            pygame.draw.rect(screen, INK, pip)
            pygame.draw.rect(screen, MINT if t < level else PANEL, pip.inflate(-4, -4))

        # middle: what the next tier is, what it costs and what it does
        y += 64
        pygame.draw.rect(screen, INK, (x, y, width, 2))
        y += 6
        if next_tier is None:
            write(screen, "YOU HAVE THE BEST", (x, y), "mid", MINT)
            write_wrapped(screen, career.tier(key)["text"], (x, y + 22), "small", CREAM, width, 3)
        else:
            write(screen, "NEXT", (x, y + 3), "tiny", DIM)
            write(screen, next_tier["name"], (x + 38, y), "mid", CREAM)
            write(screen, dollars(next_tier["cost"]), (x + width, y), "mid", RED if reason else YELLOW, right=True)
            write_wrapped(screen, next_tier["text"], (x, y + 22), "small", CREAM, width, 3)

        # bottom: the button, or the reason there isn't one
        label = reason or f"BUY FOR {dollars(next_tier['cost'])}"
        self.buttons["buy_" + key] = button(screen, (x, rect.bottom - 12 - 30, width, 30), label, PINK, INK, "mid", enabled=not reason)

    def draw(self, screen):
        career = self.career
        week = min(career.week_index + 1, rules.SEASON_WEEKS)
        note = "Season over" if career.is_finished() else f"Next: week {week} of {rules.SEASON_WEEKS}"
        header(screen, "UPGRADE SHOP", note)
        draw_bank(screen, career.bank)
        self.buttons = {}
        for i, key in enumerate(self.keys):
            self.draw_card(screen, i, key)
        on_continue = self.selected == self.CONTINUE
        rect = pygame.Rect(WIDTH - 32 - 240, FOOTER_Y, 240, 42)
        if on_continue:
            pygame.draw.rect(screen, YELLOW, rect.inflate(8, 8))
        self.buttons["continue"] = button(screen, rect, "CONTINUE", MINT)
        write(screen, "Arrows or 1-6: choose     Enter: buy     C: continue", (32, FOOTER_Y + 4), "small", DIM)
        write(screen, self.message or "Each algorithm you buy changes what you can see and do next week.",
              (32, FOOTER_Y + 24), "small", MINT if self.message.startswith("Bought") else CREAM if self.message else DIM)


# ---------------------------------------------------------------- week end

class WeekEndScreen:
    """After Sunday: the stars one at a time, you against the rival, and the bank counting up.

    summary:     what career.finish_week() returned
    week_result: {"player_profit", "rival_profit", "opponent_name", "days": week.history}
    Action: "shop" (Enter, Space or the button). The first press skips the animation.
    After the last week the button reads SEE FINAL SCORE but the action is still "shop".
    """

    STAR_TIMES = (0.5, 1.2, 1.9)        # when each star's verdict appears, in seconds
    BANK_START, BANK_SECONDS = 2.6, 1.2
    DONE = BANK_START + BANK_SECONDS + 0.2
    DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    def __init__(self, career, summary, week_result):
        self.career = career
        self.summary = summary
        self.result = week_result
        self.buttons = {}
        self.time = 0.0
        self.week_number = max(1, career.week_index)            # finish_week has already moved on by one

    def handle(self, event):
        pressed = clicked(event, self.buttons) == "shop"
        if event.type == pygame.KEYDOWN and (event.key in ENTER_KEYS or event.key == pygame.K_SPACE):
            pressed = True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.time < self.DONE:
            pressed = True                                      # a click anywhere skips the animation
        if not pressed:
            return None
        if self.time < self.DONE:
            self.time = self.DONE
            return None
        return "shop"

    def update(self, seconds):
        self.time += seconds

    def draw_stars_panel(self, screen, rect):
        box(screen, rect)
        reasons = self.summary["reasons"]
        shown = sum(1 for moment in self.STAR_TIMES if self.time >= moment)
        earned_so_far = 0
        for i, (text, earned) in enumerate(reasons):
            visible = i < shown
            if visible and earned:
                earned_so_far += 1
            # the big star: it pops (one size larger) for a moment when it lands
            popping = visible and earned and self.time - self.STAR_TIMES[i] < 0.15
            centre = (rect.centerx + (i - 1) * 120, rect.y + 66)
            draw_star(screen, centre, visible and earned, 6 if popping else 5)
            # the reason underneath
            y = rect.y + 136 + i * 50
            if not visible:
                continue
            draw_star(screen, (rect.x + 34, y + 16), earned, 2)
            write(screen, "EARNED" if earned else "MISSED", (rect.x + 60, y), "small", YELLOW if earned else RED)
            write(screen, text, (rect.x + 60, y + 17), fit_size(text, ["small", "tiny"], rect.w - 80), CREAM if earned else DIM)
        if shown == len(reasons):
            y = rect.y + 292
            pygame.draw.rect(screen, INK, (rect.x + 20, y, rect.w - 40, 2))
            verdict = ["No stars this week.", "One star.", "Two stars.", "All three stars!"][self.summary["stars"]]
            write(screen, verdict, (rect.x + 20, y + 12), "big", YELLOW if self.summary["stars"] else DIM)
            new = [rules.ACHIEVEMENTS[name]["name"] for name in self.summary.get("new_achievements", []) if name in rules.ACHIEVEMENTS]
            if new and self.time >= self.BANK_START:
                trophy = draw_icon(screen, "trophy", (rect.x + 36, y + 66), 2)
                write(screen, "ACHIEVEMENT UNLOCKED" if len(new) == 1 else "ACHIEVEMENTS UNLOCKED", (trophy.right + 10, y + 50), "small", YELLOW)
                write_wrapped(screen, ", ".join(new), (trophy.right + 10, y + 68), "small", CREAM, rect.w - 90, 3)

    def draw_totals(self, screen, rect):
        """You against the rival: two bars, then every day of the week."""
        box(screen, rect)
        result = self.result
        mine, theirs = result["player_profit"], result["rival_profit"]
        longest = max(abs(mine), abs(theirs), 1)
        name = str(result.get("opponent_name") or "Rival")
        x, width = rect.x + 20, rect.w - 40
        for i, (label, amount, colour) in enumerate((("YOU", mine, PINK), (name.upper()[:14], theirs, BLUE))):
            y = rect.y + 16 + i * 34
            write(screen, label, (x, y + 4), "small", colour)
            bar(screen, (x + 126, y, width - 126 - 96, 24), max(0, amount) / longest, colour)
            write(screen, dollars(amount), (x + width, y + 2), "mid", CREAM, right=True)

        days = result.get("days") or []
        y = rect.y + 92
        pygame.draw.rect(screen, INK, (x, y, width, 2))
        write(screen, "DAY BY DAY", (x, y + 10), "tiny", DIM)
        column = (width - 56) // 7
        write(screen, "you", (x, y + 46), "tiny", PINK)
        write(screen, "rival", (x, y + 64), "tiny", BLUE)
        for d, day in enumerate(days[:7]):
            cx = x + 56 + d * column + column // 2
            write(screen, self.DAY_NAMES[d], (cx, y + 32), "tiny", DIM, centre=True)
            their_day = day["rival"]["profit"] if day.get("rival") else None
            won = their_day is None or day["profit"] > their_day
            write(screen, money(day["profit"]), (cx, y + 51), "small", CREAM if won else DIM, centre=True)
            if their_day is not None:
                write(screen, money(their_day), (cx, y + 69), "small", DIM if won else CREAM, centre=True)

    def draw_bank_panel(self, screen, rect):
        box(screen, rect)
        summary = self.summary
        before, after = summary["bank_before"], summary["bank_after"]
        share = max(0.0, min(1.0, (self.time - self.BANK_START) / self.BANK_SECONDS))
        showing = round(before + (after - before) * share)
        x = rect.x + 20
        write(screen, "BANK", (x, rect.y + 14), "small", DIM)
        draw_icon(screen, "coin", (x + 24, rect.y + 62), 3)
        number = write(screen, dollars(showing), (x + 58, rect.y + 36), "huge", YELLOW)
        if share > 0:
            change = f"{money(after - before)} this week"
            if after == 0 and before + self.result["player_profit"] < -1:    # a loss bigger than the bank: it stops at zero
                change = "the bank cannot go below $0"
            write(screen, change, (number.right + 18, rect.y + 54), "mid", MINT if after > before else RED if after < before else DIM)

        # the hook for next week: what is the cheapest thing you could buy?
        if share >= 1:
            y = rect.y + 96
            if self.career.is_finished():
                write(screen, "That was the last week. Time for the final score.", (x, y), "small", CREAM)
                return
            teaser = self.career.cheapest_next()
            if teaser is None:
                write(screen, "Your truck has every upgrade there is.", (x, y), "small", MINT)
                return
            key, tier, short = teaser
            what = f"{tier['name']} ({rules.UPGRADES[key]['name']}, {dollars(tier['cost'])})"
            if short == 0:
                write(screen, "IN THE SHOP: you can afford", (x, y), "small", MINT)
            else:
                write(screen, f"IN THE SHOP: {dollars(short)} short of", (x, y), "small", ORANGE)
            write(screen, what, (x, y + 20), fit_size(what, ["mid", "small"], rect.w - 40), CREAM)

    def draw(self, screen):
        name = str(self.result.get("opponent_name") or "the rival")
        header(screen, f"WEEK {self.week_number} RESULTS", f"against {name}")
        total = sum(self.career.stars)
        write(screen, f"{total} of {3 * rules.SEASON_WEEKS} stars so far", (WIDTH - 32, 38), "mid", YELLOW, right=True)
        self.draw_stars_panel(screen, pygame.Rect(32, 100, 520, 410))
        self.draw_totals(screen, pygame.Rect(564, 100, 644, 188))
        self.draw_bank_panel(screen, pygame.Rect(564, 300, 644, 210))
        done = self.time >= self.DONE
        label = "SEE FINAL SCORE" if self.career.is_finished() else "TO THE SHOP"
        self.buttons = {"shop": button(screen, (WIDTH - 32 - 260, FOOTER_Y, 260, 42), label, PINK, enabled=done)}
        write(screen, "Enter: continue" if done else "Enter: skip", (32, FOOTER_Y + 14), "small", DIM)


# ---------------------------------------------------------------- season end

class SeasonEndScreen:
    """The end of the season: final score, stars, achievements and your name for the high-score table.

    rank: where this score lands on the table (1 = best), or None if it misses the top 10.
    Actions: ("save_score", name) when Enter is pressed (the main loop calls career.add_score),
             then "menu" on the next Enter, Esc or click.
    Typing: letters, digits and space (up to 10), Backspace deletes. The name starts as "YOU".
    """

    NAME_LENGTH = 10

    def __init__(self, career, rank=None):
        self.career = career
        self.rank = rank
        self.name = "YOU"
        self.untouched = True           # the first key typed replaces the "YOU" that is there to begin with
        self.saved = False
        self.buttons = {}
        self.time = 0.0
        self.scores = rules.load_scores()

    def handle(self, event):
        if self.saved:
            if event.type == pygame.KEYDOWN and (event.key in ENTER_KEYS or event.key in (pygame.K_ESCAPE, pygame.K_SPACE)):
                return "menu"
            return "menu" if clicked(event, self.buttons) == "menu" else None
        if event.type == pygame.KEYDOWN:
            if event.key in ENTER_KEYS:
                return self.save()
            if event.key == pygame.K_BACKSPACE:
                self.name = "" if self.untouched else self.name[:-1]
                self.untouched = False
            elif event.unicode and (event.unicode.isalnum() or event.unicode == " ") and event.unicode.isascii():
                if self.untouched:
                    self.name = ""
                self.untouched = False
                if len(self.name) < self.NAME_LENGTH:
                    self.name += event.unicode.upper()
        if clicked(event, self.buttons) == "save":
            return self.save()
        return None

    def save(self):
        self.saved = True
        self.name = self.name.strip() or "YOU"
        return ("save_score", self.name)

    def update(self, seconds):
        self.time += seconds

    def draw_score(self, screen, rect):
        career = self.career
        box(screen, rect)
        x, width = rect.x + 20, rect.w - 40
        write(screen, "FINAL SCORE", (x, rect.y + 14), "small", DIM)
        write(screen, f"{career.score():,}", (x, rect.y + 32), "huge", YELLOW)
        y = rect.y + 86
        for label, amount in career.score_parts():
            write(screen, label, (x, y), "small", CREAM)
            write(screen, dollars(amount), (x + width, y), "small", CREAM, right=True)
            y += 20
        pygame.draw.rect(screen, INK, (x, y + 4, width, 2))

        # the five weeks and their stars
        y += 16
        column = width // rules.SEASON_WEEKS
        for i in range(rules.SEASON_WEEKS):
            cx = x + i * column + column // 2
            write(screen, f"WEEK {i + 1}", (cx, y + 6), "tiny", DIM, centre=True)
            earned = career.stars[i] if i < len(career.stars) else 0
            draw_stars(screen, cx - 51, y + 30, earned, 2)
        y += 56
        pygame.draw.rect(screen, INK, (x, y, width, 2))

        # achievements, as a wrapped list of names
        y += 12
        got = [rules.ACHIEVEMENTS[name]["name"] for name in career.achievements if name in rules.ACHIEVEMENTS]
        trophy = draw_icon(screen, "trophy", (x + 16, y + 14), 2)
        write(screen, f"ACHIEVEMENTS  {len(got)} of {len(rules.ACHIEVEMENTS)}", (trophy.right + 10, y + 6), "small", YELLOW)
        write_wrapped(screen, ", ".join(got) if got else "None this season.", (x, y + 36), "small", CREAM if got else DIM, width, 4)
        write(screen, f"Best day {dollars(career.best_day)}     Scoops sold {career.totals['sold']:,}     Melted {career.totals['melted']:,}",
              (x, rect.bottom - 26), "tiny", DIM)

    def draw_table(self, screen, rect):
        """The high scores with this season's row slotted in where it lands."""
        box(screen, rect)
        x, width = rect.x + 20, rect.w - 40
        write(screen, "HIGH SCORES", (x, rect.y + 14), "small", DIM)
        mine = {"name": self.name, "score": self.career.score(), "stars": self.career.total_stars(), "me": True}
        if self.saved:
            rows = [dict(row) for row in rules.load_scores()]
            for row in rows:                    # find the row that was just saved, to light it up
                if row["name"] == self.name and row["score"] == mine["score"]:
                    row["me"] = True
                    break
        else:
            rows = [dict(row) for row in self.scores]
            place = sum(1 for row in rows if row["score"] >= mine["score"])
            rows.insert(place, mine)
        for i, row in enumerate(rows[:8]):
            y = rect.y + 40 + i * 26
            is_me = row.get("me", False)
            if is_me:
                pygame.draw.rect(screen, INK, (x - 8, y - 4, width + 16, 25))
            colour = YELLOW if is_me else CREAM
            write(screen, f"{i + 1}.", (x + 24, y), "mid", colour if is_me else DIM, right=True)
            name = row["name"]
            if is_me and not self.saved and int(self.time * 2.5) % 2 == 0:
                name += "_"                     # the blinking cursor
            write(screen, name, (x + 40, y), "mid", colour)
            draw_star(screen, (x + width - 150, y + 9), True, 1)
            write(screen, str(row["stars"]), (x + width - 136, y), "mid", colour)
            write(screen, f"{row['score']:,}", (x + width, y), "mid", colour, right=True)
        if len(rows) > 8 and not any(row.get("me") for row in rows[:8]):
            write(screen, "Not in the top 8 this time.", (x, rect.y + 40 + 8 * 26), "small", DIM)

    def draw(self, screen):
        career = self.career
        header(screen, "SEASON OVER", f"{career.total_stars()} of {3 * rules.SEASON_WEEKS} stars")
        if self.rank == 1:
            write(screen, "NEW HIGH SCORE", (WIDTH - 32, 34), "big", YELLOW, right=True)
        elif self.rank is not None and self.rank <= 10:
            write(screen, f"Number {self.rank} on the table", (WIDTH - 32, 34), "big", MINT, right=True)
        self.draw_score(screen, pygame.Rect(32, 100, 600, 410))
        self.draw_table(screen, pygame.Rect(644, 100, 564, 262))

        # the name entry
        entry = box(screen, (644, 374, 564, 136))
        x = entry.x + 20
        if self.saved:
            write(screen, "SAVED", (x, entry.y + 16), "small", MINT)
            write(screen, f"Well played, {self.name}.", (x, entry.y + 40), "big", CREAM)
            write(screen, "Start a new career from the menu to beat it.", (x, entry.y + 76), "small", DIM)
            self.buttons = {"menu": button(screen, (WIDTH - 32 - 260, FOOTER_Y, 260, 42), "BACK TO MENU", PINK)}
            write(screen, "Enter: menu", (32, FOOTER_Y + 14), "small", DIM)
        else:
            write(screen, "TYPE YOUR NAME", (x, entry.y + 16), "small", PINK)
            field = box(screen, (x, entry.y + 42, 310, 56), PANEL, YELLOW)
            cursor = "_" if int(self.time * 2.5) % 2 == 0 else " "
            write(screen, self.name + cursor, (field.x + 16, field.y + 5), "huge", CREAM if not self.untouched else DIM)
            write(screen, f"Up to {self.NAME_LENGTH} characters.", (field.right + 18, field.y + 8), "small", DIM)
            write(screen, "Backspace deletes.", (field.right + 18, field.y + 28), "small", DIM)
            self.buttons = {"save": button(screen, (WIDTH - 32 - 260, FOOTER_Y, 260, 42), "SAVE MY SCORE", PINK)}
            write(screen, "Enter: save", (32, FOOTER_Y + 14), "small", DIM)


# ---------------------------------------------------------------- achievements

class AchievementsScreen:
    """Every achievement in a 5 x 3 grid: the earned ones bright, the rest dim but readable.

    career: a Career, or None when there is no save (then nothing is earned).
    Action: "back" (Esc, Enter, Space or the BACK button).
    """

    COLUMNS, CARD_W, CARD_H, GAP = 5, 226, 130, 10

    def __init__(self, career=None):
        self.earned = list(career.achievements) if career is not None else []
        self.has_career = career is not None
        self.buttons = {}
        self.time = 0.0

    def handle(self, event):
        if event.type == pygame.KEYDOWN and (event.key in ENTER_KEYS or event.key in (pygame.K_ESCAPE, pygame.K_SPACE)):
            return "back"
        return "back" if clicked(event, self.buttons) == "back" else None

    def update(self, seconds):
        self.time += seconds

    def draw(self, screen):
        names = list(rules.ACHIEVEMENTS)
        count = sum(1 for name in names if name in self.earned)
        header(screen, "ACHIEVEMENTS", f"{count} of {len(names)} earned")
        if not self.has_career:
            write(screen, "No career in progress: start one to earn these.", (WIDTH - 32, 38), "mid", DIM, right=True)
        left = (WIDTH - self.COLUMNS * self.CARD_W - (self.COLUMNS - 1) * self.GAP) // 2
        for i, name in enumerate(names):
            entry = rules.ACHIEVEMENTS[name]
            got = name in self.earned
            rect = pygame.Rect(left + (i % self.COLUMNS) * (self.CARD_W + self.GAP),
                               100 + (i // self.COLUMNS) * (self.CARD_H + 8), self.CARD_W, self.CARD_H)
            box(screen, rect, BOX if got else PANEL, YELLOW if got else INK)
            draw_icon(screen, "trophy" if got else "lock", (rect.x + 30, rect.y + 32), 2)
            title_width = rect.w - 64
            lines = wrap(entry["name"], "small", title_width)
            y = rect.y + (22 if len(lines) == 1 else 14)
            for line in lines[:2]:
                y = write(screen, line, (rect.x + 54, y), "small", YELLOW if got else CREAM).bottom + 1
            write(screen, "EARNED" if got else "NOT YET", (rect.x + 14, rect.y + 58), "tiny", MINT if got else DIM)
            write_wrapped(screen, entry["text"], (rect.x + 14, rect.y + 76), "tiny", CREAM if got else DIM, rect.w - 28, 3)
        self.buttons = {"back": button(screen, (32, FOOTER_Y, 150, 42), "BACK", PINK)}
        write(screen, "Enter or Esc: back", (200, FOOTER_Y + 14), "small", DIM)


# ---------------------------------------------------------------- toast

class Toast:
    """A small banner that slides in at the top centre of the town view (the left 900 px).

    Toast(title, text, colour); update(seconds) returns False once it has finished
    (about 2.5 seconds); draw(screen) draws only the banner.
    """

    SECONDS = 2.5
    SLIDE = 0.25                        # seconds to slide in, and to slide out
    WIDTH_PX, HEIGHT_PX = 460, 56

    def __init__(self, title, text="", colour=YELLOW):
        self.title, self.text, self.colour = str(title), str(text), colour
        self.time = 0.0

    def update(self, seconds):
        self.time += seconds
        return self.time < self.SECONDS

    def draw(self, screen):
        if self.time >= self.SECONDS:
            return
        # 0 = hidden above the window, 1 = fully in
        shown = min(1.0, self.time / self.SLIDE, (self.SECONDS - self.time) / self.SLIDE)
        y = round(-self.HEIGHT_PX + (self.HEIGHT_PX + 12) * shown)
        rect = pygame.Rect((VIEW_W - self.WIDTH_PX) // 2, y, self.WIDTH_PX, self.HEIGHT_PX)
        box(screen, rect, INK, self.colour)
        pygame.draw.rect(screen, self.colour, (rect.x + 3, rect.y + 3, 8, rect.h - 6))
        width = rect.w - 36
        title = self.title.upper()
        write(screen, title, (rect.x + 22, rect.y + 8), fit_size(title, ["mid", "small", "tiny"], width), self.colour)
        write(screen, self.text, (rect.x + 22, rect.y + 31), fit_size(self.text, ["small", "tiny"], width), CREAM)
