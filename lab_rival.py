"""The rivals as characters, and a window into what the trained ones are thinking.

Three ideas live in this file:

1. THE ROSTER. Five opponents, easiest first. Two use no learning at all
   (random choices, and the simple planner from icecream.py). Three are the
   DQN networks I trained in train_rival.py, one for each forecast they were
   allowed to see while practising.

2. READING THE NETWORK'S MIND. A trained rival is a network that takes this
   morning's 28 numbers and gives back 25 Q-values, one for every action
   (5 spots x 5 load sizes). A Q-value is the network's own estimate of the
   profit it will make FROM NOW TO SUNDAY if it takes that action today and
   plays well afterwards, in units of $100. The rival simply takes the action
   with the highest Q-value. So if we show the best Q-value for every spot we
   are showing exactly what the rival is weighing up, before it moves.

   One honest detail: while learning, later days were counted a little less
   than today (gamma = 0.9, so tomorrow counts 90%, the day after 81%, ...).
   A Q-value is therefore a bit lower than the plain sum of the dollars the
   rival will really earn by Sunday. It is a rating to compare spots with,
   not a promise about today's takings.

3. DRAWING IT. Bars for the Q-values, a deliberately vague "radar" version
   for the in-game upgrade, a card for each character, and the learning
   curve from training.

Nothing here trains or changes a model. It only loads them and asks questions.
"""

import csv
import json
import random
from pathlib import Path

import numpy as np
import pygame

import rival
import town
from icecream import SPOT_NAMES, PRICE, COST, CAPACITY, best_plan
from uikit import *

RUNS_DIR = Path(__file__).parent / "runs"

# ---------------------------------------------------------------- the roster

ROSTER = [
    {"key": "rookie", "name": "Dizzy", "title": "Random choices",
     "text": "Picks any of the five spots and any load size at random. No plan and no learning.",
     "kind": "random", "model": None, "forecast": "model", "difficulty": 1},
    {"key": "planner", "name": "Clockwork", "title": "Fixed rules, no learning",
     "text": "Always drives to the spot that should pay best today and loads what the forecast says. "
             "It never thinks about tomorrow or about you.",
     "kind": "planner", "model": None, "forecast": "model", "difficulty": 2},
    {"key": "same", "name": "Echo", "title": "DQN trained with yesterday's weather",
     "text": "A neural network that practised for 6,000 weeks. Its only forecast is 'the same as "
             "yesterday', so sudden weather changes fool it.",
     "kind": "network", "model": "rival_same", "forecast": "same", "difficulty": 3},
    {"key": "model", "name": "Boost", "title": "DQN trained with my ML model's forecast",
     "text": "A neural network that practised for 6,000 weeks while reading the forecast from my "
             "Project 2 gradient-boosting model.",
     "kind": "network", "model": "rival", "forecast": "model", "difficulty": 4},
    {"key": "perfect", "name": "Oracle", "title": "DQN trained with the real temperature",
     "text": "A neural network that practised for 6,000 weeks and is told today's real high. "
             "Its weather is never wrong. Its guesses about you can be.",
     "kind": "network", "model": "rival_perfect", "forecast": "perfect", "difficulty": 5},
]

# Short names for the five spots: for labels, and for the middle of a sentence.
SHORT = {"Duke campus": "Duke", "Downtown": "Downtown", "The ballpark": "Ballpark",
         "Eno River": "Eno", "Southpoint Mall": "Mall"}
IN_A_SENTENCE = {"Duke campus": "Duke", "Downtown": "Downtown", "The ballpark": "the ballpark",
                 "Eno River": "the Eno", "Southpoint Mall": "the mall"}
RADAR_LABEL = {"Duke campus": "Duke", "Downtown": "Dtown", "The ballpark": "Ball",
               "Eno River": "Eno", "Southpoint Mall": "Mall"}
SPOT_COLOUR = {spot: tuple(ART["place_colour"].get(spot, CREAM)) for spot in SPOT_NAMES}

CLOSE_CALL = 15                 # dollars: two spots rated this close are "too close to call"
RADAR_STEPS = [15, 40, 90]      # dollars behind the favourite at which a radar bar drops a step


def roster_entry(key):
    """The roster dict for an opponent key."""
    for entry in ROSTER:
        if entry["key"] == key:
            return entry
    raise KeyError(key)


def available(key):
    """Can this opponent be played as itself? Network opponents need their trained file in models/."""
    entry = roster_entry(key)
    if entry["kind"] != "network":
        return True
    return (rival.MODEL_DIR / f"{entry['model']}.npz").exists()


def roster_for_menu():
    """The roster, each entry with an extra "available" field, for the opponent-select screen."""
    return [dict(entry, available=available(entry["key"])) for entry in ROSTER]


class Opponent:
    """One rival, ready to play the blue truck.

    Opponent(key, seed=0)
      .info       its roster dict
      .kind       how it really decides: "random", "planner" or "network"
      .fallback   True if it should be a network but the model file is missing
                  (it then plays like the planner)
      .choose(week) -> (spot, scoops) for this morning
    """

    def __init__(self, key, seed=0):
        self.info = roster_entry(key)
        self.key = key
        self.kind = self.info["kind"]
        self.source = self.info["forecast"]         # which forecast it looks at
        self.gamma = 0.9                            # how much later days counted while it trained
        self.rng = random.Random(seed)              # only the rookie uses this
        self.agent = None
        self.fallback = False
        self.last_expected = None                   # what the network expected when it last chose (dollars)

        if self.kind == "network":
            self.agent = self._load(self.info["model"])
            if self.agent is None:
                self.fallback = True
                self.kind = "planner"
                self.source = "model"

    def _load(self, stem):
        """The trained network, or None if anything about its files is missing or broken."""
        try:
            agent = rival.load_rival(stem)
            notes = rival.MODEL_DIR / f"{stem}.json"
            if agent is not None and notes.exists():
                saved = json.loads(notes.read_text())
                # Use the forecast it was really trained with: a network only makes
                # sense when it is shown the same kind of numbers it practised on.
                self.source = saved.get("forecast", self.source)
                self.gamma = saved.get("gamma", self.gamma)
            return agent
        except Exception:
            return None

    def q_values(self, week):
        """The network's 25 Q-values for this morning (units of $100), or None if this rival has no network."""
        if self.agent is None:
            return None
        state = rival.observe(week, self.source)
        return self.agent.net.forward(state[None, :])[0]

    def choose(self, week):
        """This morning's (spot, scoops) for the blue truck. It never sees the player's choice."""
        self.last_expected = None
        if self.kind == "network":
            q = self.q_values(week)
            action = int(np.argmax(q))              # the trained rival always takes its highest Q-value
            self.last_expected = float(q[action]) * 100
            return rival.decode(week, action, self.source)
        if self.kind == "planner":
            return best_plan(week, self.source, town.RIVAL_DEPOT)
        return rival.decode(week, self.rng.randrange(rival.ACTIONS), self.source)


# ------------------------------------------------- reading the network's mind

def thoughts(opponent, week):
    """How the opponent rates each of the five spots this morning, best first.

    Returns a list of five dicts (or None for the rookie, which has no ratings):
      spot        the spot's name
      value       dollars. For a network: what it expects to make from now to
                  Sunday if it goes there with its best load (best Q x 100).
                  For the planner: its expected profit for today only.
      load        the load multiplier it would use there (1.0 = what the forecast says)
      scoops      that load in scoops
      today_only  False for a network, True for the planner
      behind      dollars behind the first choice (0 for the first choice itself)
      days_left   days left in the week counting today (1 on Sunday)

    Call it in the morning, before week.play(). Use gap(result) for the
    distance between the first and second choice.
    """
    days_left = 7 - week.day_number
    rows = []

    if opponent.kind == "network":
        q = opponent.q_values(week).reshape(len(SPOT_NAMES), len(rival.LOADS))   # one row per spot
        for i, spot in enumerate(SPOT_NAMES):
            best_load = int(np.argmax(q[i]))
            action = i * len(rival.LOADS) + best_load
            rows.append({"spot": spot, "value": float(q[i, best_load]) * 100, "load": rival.LOADS[best_load],
                         "scoops": rival.decode(week, action, opponent.source)[1], "today_only": False})
    elif opponent.kind == "planner":
        # The same sum best_plan() does: sell what the forecast says, pay for the drive.
        temp = week.forecast(opponent.source)[0]
        for spot in SPOT_NAMES:
            scoops = min(CAPACITY, round(week.expected(spot, temp)))
            value = scoops * (PRICE - COST) - week.drive_cost(spot, town.RIVAL_DEPOT)
            rows.append({"spot": spot, "value": float(value), "load": 1.0, "scoops": scoops, "today_only": True})
    else:
        return None

    rows.sort(key=lambda row: row["value"], reverse=True)
    for row in rows:
        row["behind"] = rows[0]["value"] - row["value"]
        row["days_left"] = days_left
    return rows


def gap(thoughts_list):
    """Dollars between the first and second choice. Small means it was a close call."""
    if not thoughts_list or len(thoughts_list) < 2:
        return None
    return thoughts_list[1]["behind"]


def dollars(amount):
    """$412 or -$40, with no plus sign."""
    return f"{'-' if amount < -0.5 else ''}${abs(amount):,.0f}"


def load_words(load):
    """A load multiplier in plain words."""
    if load < 1:
        return "a small load: playing safe"
    if load > 1:
        return "a big load: a gamble"
    return "a normal load"


def explain(thoughts_list, chosen_spot=None):
    """One plain, true sentence about the ratings, built only from the numbers in them."""
    if not thoughts_list:
        return "Nothing to read here: this rival picks at random."
    first, second = thoughts_list[0], thoughts_list[1]
    top, runner_up = IN_A_SENTENCE[first["spot"]], IN_A_SENTENCE[second["spot"]]
    close = second["behind"] < CLOSE_CALL

    if first["today_only"]:
        if close:
            text = f"A close call: {top} and {runner_up} are within {dollars(max(1, second['behind']))} for today."
        else:
            text = (f"The planner expects {top} to pay best today ({dollars(first['value'])}), "
                    f"{dollars(second['behind'])} more than {runner_up}.")
    else:
        span = "for today, the last day" if first["days_left"] <= 1 else "to Sunday, later days discounted"
        if close:
            text = (f"A close call: the network rates {top} and {runner_up} within "
                    f"{dollars(max(1, second['behind']))} of each other, near {dollars(first['value'])} {span}.")
        else:
            text = (f"The network likes {top} most ({dollars(first['value'])} {span}), "
                    f"{dollars(second['behind'])} ahead of {runner_up}, with {load_words(first['load'])}.")

    if chosen_spot is not None and chosen_spot != first["spot"]:
        text += f" It went to {IN_A_SENTENCE.get(chosen_spot, chosen_spot)} instead."
    return text


def prediction_check(opponent, week, result_rival):
    """After the day: set what the network expected beside what really happened.

    Call it AFTER week.play(), with the rival's part of the result (result["rival"]).

    The network never predicts today's takings on their own. Its Q-value is
    for today AND every day left, so comparing it straight with today's profit
    would be comparing a week with a day. This returns both numbers, clearly
    named, and a sentence that keeps them apart:

      expected_rest_of_week   what the network expected this morning, from today to Sunday
                              (None if this rival has no network)
      actual_today            what the rival really made today
      expected_from_tomorrow  what the network expects NOW for the days still left
                              (None on Sunday or without a network)
      target                  today's real profit plus what it now expects from the days left,
                              later days counted at gamma. This is the Bellman target the
                              network was trained toward (None without a network)
      surprise                target minus expected_rest_of_week: how much better (+) or worse (-)
                              the day went than the network thought. In training this gap is the
                              error the network learns from (None without a network)
      last_day                True if today was Sunday. Only then is the morning's
                              estimate about today alone, so only then may the two
                              numbers be compared directly.
      sentence                plain words for the screen
    """
    actual = float(result_rival["profit"]) if result_rival else 0.0
    expected = opponent.last_expected if opponent.kind == "network" else None
    last_day = week.is_over()
    answer = {"expected_rest_of_week": expected, "actual_today": actual, "expected_from_tomorrow": None,
              "last_day": last_day, "target": None, "surprise": None}

    if expected is None:
        answer["sentence"] = f"The rival made {dollars(actual)} today."
    elif last_day:
        answer["target"], answer["surprise"] = actual, actual - expected
        answer["sentence"] = (f"Sunday is the last day, so its estimate was for today alone: "
                              f"it expected {dollars(expected)} and made {dollars(actual)}.")
    else:
        still_to_come = float(opponent.q_values(week).max()) * 100
        answer["expected_from_tomorrow"] = still_to_come
        target = actual + opponent.gamma * still_to_come
        answer["target"], answer["surprise"] = target, target - expected
        answer["sentence"] = (f"It expected {dollars(expected)} from today to Sunday. It made {dollars(actual)} today "
                              f"and now expects {dollars(still_to_come)} more (counted at {opponent.gamma:.0%}): "
                              f"{dollars(target)} in all.")
    return answer


# -------------------------------------------------------------------- drawing

def draw_thoughts(screen, rect, thoughts_list, chosen=None, title=None):
    """The rival's ratings as five bars, best first (made for about 308 x 170).

    Every bar starts at $0, so bars of nearly the same length really do mean
    the network sees little difference between those spots. `chosen` is the
    spot the rival went to, outlined once it is known. `title` defaults to
    "INSIDE THE RIVAL'S NETWORK" (or "THE RIVAL'S PLAN FOR TODAY" for the planner).
    """
    rect = box(screen, rect)
    left, width = rect.x + 8, rect.w - 16
    if title is None:
        planner = bool(thoughts_list) and thoughts_list[0]["today_only"]
        title = "THE RIVAL'S PLAN FOR TODAY" if planner else "INSIDE THE RIVAL'S NETWORK"
    write(screen, title, (left, rect.y + 7), "tiny", MINT)

    if not thoughts_list:
        write_wrapped(screen, explain(thoughts_list), (left, rect.y + 30), "tiny", DIM, width)
        return rect

    # Columns: spot name | bar | dollars | load.
    tiny = font("tiny")
    name_w = tiny.size("Downtown")[0] + 6
    value_w = tiny.size("-$999")[0] + 6
    load_w = tiny.size("x0.75 load")[0] + 8
    bar_x = left + name_w
    bar_w = width - name_w - value_w - load_w
    # The scale runs from the lowest value (or $0) to the highest (or $0), so a loss draws to the left of zero.
    low = min(0.0, min(row["value"] for row in thoughts_list))
    high = max(1.0, max(row["value"] for row in thoughts_list))
    zero_x = bar_x + round(bar_w * (0 - low) / (high - low))

    row_h = 16
    for i, row in enumerate(thoughts_list):
        y = rect.y + 24 + i * row_h
        write(screen, SHORT[row["spot"]], (left, y + 1), "tiny", CREAM)
        pygame.draw.rect(screen, INK, (bar_x, y, bar_w, row_h - 4))
        length = max(2, round(bar_w * abs(row["value"]) / (high - low)))
        start = zero_x if row["value"] >= 0 else zero_x - length
        pygame.draw.rect(screen, SPOT_COLOUR[row["spot"]], (start, y + 2, length, row_h - 8))
        if low < 0:
            pygame.draw.line(screen, DIM, (zero_x, y), (zero_x, y + row_h - 5))            # the $0 line
        write(screen, dollars(row["value"]), (bar_x + bar_w + value_w - 2, y + 1), "tiny", CREAM, right=True)
        write(screen, f"x{row['load']:g} load", (left + width, y + 1), "tiny", DIM, right=True)
        if chosen == row["spot"]:
            pygame.draw.rect(screen, YELLOW, (left - 3, y - 2, width + 6, row_h), 2)

    write_wrapped(screen, explain(thoughts_list, chosen), (left, rect.y + 26 + 5 * row_h), "tiny", CREAM, width, line_gap=1)
    return rect


def draw_check(screen, rect, check, result, name="The rival"):
    """After the day, under the ratings: did the rival meet you, and was its network right?

    `check` comes from prediction_check() and `result` is the player's day (week.play's answer).
    """
    rect = box(screen, rect)
    left, width = rect.x + 8, rect.w - 16
    write(screen, "WAS IT RIGHT?", (left, rect.y + 7), "tiny", MINT)
    their_spot = IN_A_SENTENCE.get(result["rival"]["spot"], result["rival"]["spot"])
    if result["shared"]:
        write(screen, f"{name} picked your spot. You split it.", (left, rect.y + 22), "tiny", BLUE)
    else:
        write(screen, f"{name} went to {their_spot}, not your spot.", (left, rect.y + 22), "tiny", BLUE)
    surprise = check.get("surprise")
    if surprise is None:
        verdict, colour = "No network here, so nothing to check.", DIM
    elif abs(surprise) < CLOSE_CALL:
        verdict, colour = "The day went about as its network expected.", CREAM
    else:
        verdict = f"{dollars(abs(surprise))} {'better' if surprise > 0 else 'worse'} than its network expected."
        colour = MINT if surprise > 0 else RED
    write(screen, verdict, (left, rect.y + 37), "tiny", colour)
    write_wrapped(screen, check["sentence"], (left, rect.y + 54), "tiny", CREAM, width, line_gap=1)
    return rect


def radar_level(row):
    """How tall a spot's radar bar is, 1 to 4. Spots within a few dollars of the favourite share the top step."""
    return 4 - sum(row["behind"] >= step for step in RADAR_STEPS)


def radar_hint(thoughts_list):
    """A few words for the radar: which way the rival leans, without the numbers."""
    if not thoughts_list:
        return "no pattern: it guesses"
    if thoughts_list[1]["behind"] < CLOSE_CALL:
        return "too close to call"
    return "leaning " + SHORT[thoughts_list[0]["spot"]]


def draw_radar(screen, rect, thoughts_list):
    """The "Rival radar" upgrade, shown before the player chooses (made for about 308 x 92).

    It is vague on purpose. Bars have only four heights and the spots stay in
    their usual order, so when two spots are nearly level the radar cannot
    tell the player which one the rival will pick.
    """
    rect = box(screen, rect)
    left, width = rect.x + 8, rect.w - 16
    write(screen, "RIVAL RADAR", (left, rect.y + 8), "tiny", MINT)
    write(screen, radar_hint(thoughts_list), (left + width, rect.y + 6), "small", YELLOW, right=True)
    if not thoughts_list:
        write_wrapped(screen, "This rival has no ratings to pick up.", (left, rect.y + 40), "tiny", DIM, width)
        return rect

    by_spot = {row["spot"]: row for row in thoughts_list}
    column = width // len(SPOT_NAMES)
    floor = rect.bottom - 24                    # the line the bars stand on
    tallest = floor - (rect.y + 28)
    for i, spot in enumerate(SPOT_NAMES):
        x = left + i * column
        height = round(tallest * radar_level(by_spot[spot]) / 4)
        pygame.draw.rect(screen, INK, (x + 8, floor - tallest, column - 16, tallest))
        pygame.draw.rect(screen, SPOT_COLOUR[spot], (x + 10, floor - height, column - 20, height))
        write(screen, RADAR_LABEL[spot], (x + column // 2, rect.bottom - 13), "tiny", CREAM, centre=True)
    return rect


def draw_opponent_card(screen, rect, info, big=False):
    """A character card: name, what it is, difficulty pips and how it decides.

    About 300 x 150 small, 560 x 200 big. `info` is a roster dict. If it has
    "available": False (from roster_for_menu) the card says the model is missing.
    """
    rect = box(screen, rect)
    pad = 16 if big else 10
    left, width = rect.x + pad, rect.w - 2 * pad
    name_size, title_size, text_size, pip = ("huge", "mid", "small", 16) if big else ("big", "tiny", "tiny", 10)

    name = write(screen, info["name"], (left, rect.y + pad - 2), name_size, CREAM)
    # Difficulty: five squares in the top right corner, filled up to the opponent's level.
    for i in range(5):
        x = rect.right - pad - (5 - i) * (pip + 4) + 4
        pygame.draw.rect(screen, INK, (x, rect.y + pad, pip, pip))
        if i < info["difficulty"]:
            pygame.draw.rect(screen, YELLOW, (x + 2, rect.y + pad + 2, pip - 4, pip - 4))
    write(screen, "difficulty", (rect.right - pad, rect.y + pad + pip + 3), "tiny", DIM, right=True)

    colour = {"random": ORANGE, "planner": MINT, "network": BLUE}.get(info["kind"], MINT)
    y = write_wrapped(screen, info["title"], (left, name.bottom + (6 if big else 4)), title_size, colour, width, line_gap=2)
    y = write_wrapped(screen, info["text"], (left, y + (8 if big else 4)), text_size, CREAM, width, line_gap=2)
    if info.get("available") is False:
        write_wrapped(screen, f"Not trained yet: plays like {roster_entry('planner')['name']}.",
                      (left, y + 2), text_size, ORANGE, width)
    return rect


_curves = {}        # training logs already read, so the file is not opened again on every frame


def learning_curve(model_stem, window=250):
    """Read runs/<stem>.csv and smooth it. Returns None if the file is missing or unreadable.

    Otherwise a dict:
      weeks      the training week of each point
      profit     the rival's weekly profit, averaged over the `window` weeks up to that point
      epsilon    the exploration rate at that point (1 = every move random, 0.05 = almost none)
      sentence   one plain sentence about what the curve shows
    """
    if model_stem in _curves:
        return _curves[model_stem]
    curve = None
    try:
        with open(RUNS_DIR / f"{model_stem}.csv") as f:
            rows = list(csv.DictReader(f))
        profit = [float(row["rival_profit"]) for row in rows]
        epsilon = [float(row["epsilon"]) for row in rows]
        window = max(1, min(window, len(profit) // 4))
        # A single week is mostly luck and weather, so each point is the mean of the last `window` weeks.
        running = np.cumsum([0.0] + profit)
        smooth = [(running[i + 1] - running[i + 1 - window]) / window for i in range(window - 1, len(profit))]
        start, end = round(smooth[0], -1), round(smooth[-1], -1)
        if end > start * 1.1:
            sentence = (f"It started by guessing (about {dollars(start)} a week) and reached "
                        f"about {dollars(end)} as it explored less.")
        else:
            sentence = f"Its profit moved from about {dollars(start)} to about {dollars(end)} a week: practice changed little."
        curve = {"weeks": list(range(window, len(profit) + 1)), "profit": smooth,
                 "epsilon": epsilon[window - 1:], "sentence": sentence, "total_weeks": len(profit), "window": window}
    except Exception:
        curve = None
    _curves[model_stem] = curve
    return curve


def draw_learning_curve(screen, rect, model_stem):
    """The AI Lab's training graph (made for about 560 x 220).

    Blue line: the rival's weekly profit while it was training, smoothed.
    Faint line: epsilon, the share of its moves that were random. As epsilon
    falls the rival stops trying things and starts using what it has learned.
    """
    rect = box(screen, rect)
    left, width = rect.x + 10, rect.w - 20
    write(screen, "HOW IT LEARNED", (left, rect.y + 8), "tiny", MINT)
    curve = learning_curve(model_stem)
    if curve is None:
        write_wrapped(screen, f"No training log found (runs/{model_stem}.csv). Run train_rival.py to make one.",
                      (left, rect.y + 34), "small", DIM, width)
        return rect

    write(screen, "random moves", (left + width, rect.y + 8), "tiny", DIM, right=True)
    profit_label = write(screen, f"profit a week ({curve['window']}-week average)",
                         (left + width - 110, rect.y + 8), "tiny", BLUE, right=True)
    pygame.draw.rect(screen, BLUE, (profit_label.x - 14, rect.y + 12, 10, 4))
    pygame.draw.rect(screen, DIM, (left + width - 98, rect.y + 13, 10, 2))

    # The plot area, with room on the left for dollar labels and below for the sentence.
    plot = pygame.Rect(left + 42, rect.y + 28, width - 42 - 34, rect.h - 28 - 62)
    pygame.draw.rect(screen, INK, plot)
    top = max(100, int(np.ceil(max(curve["profit"]) / 100.0)) * 100)       # a round number of dollars at the top
    bottom = min(0, int(np.floor(min(curve["profit"]) / 100.0)) * 100)

    def at(week, share):
        """Pixel for a training week and a height from 0 (bottom of the plot) to 1 (top)."""
        return (plot.x + round((plot.w - 1) * week / curve["total_weeks"]), plot.bottom - 1 - round((plot.h - 1) * share))

    for amount in range(bottom, top + 1, max(100, (top - bottom) // 4 // 100 * 100)):      # faint dollar lines
        y = at(0, (amount - bottom) / (top - bottom))[1]
        pygame.draw.line(screen, BOX, (plot.x, y), (plot.right - 1, y))
        write(screen, dollars(amount), (plot.x - 5, y - 6), "tiny", DIM, right=True)
    write(screen, "100%", (plot.right + 4, plot.y - 1), "tiny", DIM)
    write(screen, "0%", (plot.right + 4, plot.bottom - 12), "tiny", DIM)

    epsilon_line = [at(week, eps) for week, eps in zip(curve["weeks"], curve["epsilon"])]
    profit_line = [at(week, (value - bottom) / (top - bottom)) for week, value in zip(curve["weeks"], curve["profit"])]
    if len(profit_line) > 1:
        pygame.draw.lines(screen, DIM, False, epsilon_line, 1)
        pygame.draw.lines(screen, BLUE, False, profit_line, 2)

    write(screen, "practice week 1", (plot.x, plot.bottom + 3), "tiny", DIM)
    write(screen, f"week {curve['total_weeks']:,}", (plot.right, plot.bottom + 3), "tiny", DIM, right=True)
    write_wrapped(screen, curve["sentence"], (left, plot.bottom + 22), "small", CREAM, width, line_gap=2)
    return rect
