"""The ice cream truck game's rules, with no window and no AI.

One round is one real week in Durham (Monday to Sunday), somewhere between
2022 and 2026. Each morning you see a forecast of the day's high, decide how
many scoops to load and which spot to sell at, and then the day's REAL high
decides how many people want ice cream.

There can be a second truck, the rival. It makes the same two choices from its
own depot. Two rules tie the trucks, and the days, together:
  sharing   if both trucks park at the same spot, they split its customers
  repeats   a spot that had a truck yesterday has fewer customers today
            (people who bought ice cream yesterday mostly don't want it again)

What is real and what is invented:
  REAL      every temperature, and every forecast (from my Project 2 model;
            see make_weather_data.py)
  INVENTED  everything about the business: crowds, prices and costs below.
            These are my own guesses about Durham, chosen to make the spots
            differ, not measured data.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

import town

# ---- the business (all invented; change these to change the game) ----
PRICE = 3.0          # dollars per scoop sold
COST = 1.0           # dollars per scoop loaded. Unsold scoops melt: the money is gone.
CAPACITY = 250       # the most scoops the truck can carry
DRIVE_DOLLARS = 0.6  # dollars per unit of A* route cost (covers the trip there and back)
REPEAT_DROP = 0.3    # a spot that had a truck yesterday has 30% fewer customers today

# Each spot: how much the people there care about the weather
# (0 = not at all, 1 = completely). Where each spot is, and how far, is in town.py.
SPOTS = {
    "Duke campus":    {"weather": 0.60},
    "Downtown":       {"weather": 0.50},
    "The ballpark":   {"weather": 0.70},
    "Eno River":      {"weather": 1.00},
    "Southpoint Mall": {"weather": 0.15},
}
SPOT_NAMES = list(SPOTS)


def crowd(spot, day):
    """How many people are at a spot on a given date, before weather. Returns (people, reason)."""
    weekend = day.weekday() >= 5
    if spot == "Duke campus":
        in_term = day.month >= 9 or day.month <= 4
        if in_term and not weekend:
            return 150, "classes in session"
        return 40, "weekend" if in_term else "summer break"
    if spot == "Downtown":
        return (60, "weekend") if weekend else (130, "weekday lunch crowd")
    if spot == "The ballpark":
        game_day = 4 <= day.month <= 9 and day.weekday() >= 4      # Fri-Sun, April to September
        return (220, "home game today") if game_day else (20, "no game")
    if spot == "Eno River":
        return (160, "weekend") if weekend else (120, "weekday")
    if spot == "Southpoint Mall":
        return (140, "weekend shoppers") if weekend else (90, "weekday")
    raise KeyError(spot)


def appetite(temp):
    """How much people want ice cream at a given high, from almost 0 (cold) to 1.3 (very hot).

    A straight line: 0.05 at 42 deg F or below, 1.0 at 85, capped at 1.3 from 98 up.
    """
    return max(0.05, min(1.3, (temp - 40) / 45))


def expected_demand(spot, day, temp):
    """Scoops people would buy at a spot if the high is `temp`, before random luck."""
    people, _ = crowd(spot, day)
    weather = SPOTS[spot]["weather"]
    # A weather-proof spot (weather near 0) sells about the same whatever the temperature.
    return people * ((1 - weather) * 0.6 + weather * appetite(temp))


def is_game_day(day):
    return crowd("The ballpark", day)[0] > 100


# ---- the weather ----
def load_weather(path=Path(__file__).parent / "data" / "durham_forecasts.csv"):
    """{date: row}, where a row has the real high and the forecasts MADE that evening."""
    with open(path) as f:
        return {date.fromisoformat(row["date"]): {k: float(v) for k, v in row.items() if k != "date" and v != ""}
                for row in csv.DictReader(f)}


WEATHER = load_weather()
FORECASTERS = {"model": "my Project 2 model", "same": "same as yesterday",
               "normal": "normal for the date", "perfect": "perfect knowledge"}


def all_mondays():
    """Every Monday whose whole week (and the day before) is in the data."""
    first, last = min(WEATHER), max(WEATHER)
    day = first + timedelta(days=(7 - first.weekday()) % 7 or 7)
    mondays = []
    while day + timedelta(days=6) <= last:
        if all(day + timedelta(days=k) in WEATHER for k in range(-1, 7)):
            mondays.append(day)
        day += timedelta(days=7)
    return mondays


class Week:
    def __init__(self, monday, seed=None):
        self.monday = monday
        self.rng = random.Random(seed)       # the luck in each day's sales
        self.day_number = 0                  # 0 = Monday ... 6 = Sunday
        self.profit = 0.0
        self.history = []
        self.rival_profit = 0.0
        self.sold_yesterday = {}             # {spot: who sold there yesterday}, e.g. {"Downtown": {"you"}}
        self._routes = {}                    # A* results, worked out once per day and per depot

    @property
    def today(self):
        return self.monday + timedelta(days=self.day_number)

    def is_over(self):
        return self.day_number >= 7

    def actual(self, days_ahead=0):
        return WEATHER[self.today + timedelta(days=days_ahead)]["actual"]

    def forecast(self, source="model"):
        """This morning's forecast for today and the days left in the week.

        It was made yesterday evening, so today is 1 day ahead, tomorrow 2, and so on.
        """
        days_left = 7 - self.day_number
        if source == "perfect":
            return [self.actual(k) for k in range(days_left)]
        made = WEATHER[self.today - timedelta(days=1)]
        return [made[f"{source}_d{k + 1}"] for k in range(days_left)]

    def route(self, spot, depot=town.DEPOT):
        """Today's cheapest route from a depot to a spot, found by A*. Returns (path, cost, tiles explored)."""
        key = (self.day_number, depot)
        if key not in self._routes:
            costs = town.costs_for(self.today, is_game_day(self.today))
            self._routes[key] = {name: town.astar(costs, depot, town.WHERE[name]) for name in SPOT_NAMES}
        return self._routes[key][spot]

    def drive_cost(self, spot, depot=town.DEPOT):
        """Dollars to drive to a spot today. It changes with road works and game-day traffic."""
        return round(self.route(spot, depot)[1] * DRIVE_DOLLARS)

    def expected(self, spot, temp):
        """Scoops the whole spot would buy today if the high is `temp`, counting the repeat-visit drop."""
        repeat = 1 - REPEAT_DROP if spot in self.sold_yesterday else 1
        return expected_demand(spot, self.today, temp) * repeat

    def play(self, spot, scoops, rival=None, mods=None):
        """Sell at `spot` today with `scoops` loaded. `rival` is the other truck's (spot, scoops), if there is one.

        `mods` are the player's upgrades in career mode. They only ever change
        the player's side, never the rival's, so the rival experiments stay valid:
          capacity   the most scoops the player's truck holds (default CAPACITY)
          salvage    share of the cost of unsold scoops that is saved, 0 to 1 (default 0: they all melt)
          driving    dollars the player pays to drive today (default: the A* route cost)

        Returns what happened to you, with the rival's day under the key "rival".
        """
        mods = mods or {}
        scoops = max(0, min(int(mods.get("capacity", CAPACITY)), int(scoops)))
        temp = self.actual()
        demand = round(self.expected(spot, temp) * self.rng.uniform(0.85, 1.15))
        shared = rival is not None and rival[0] == spot
        mine = demand

        rival_result = None
        if rival is not None:
            r_spot, r_scoops = rival[0], max(0, min(CAPACITY, int(rival[1])))
            if shared:
                # Half the customers walk up to each truck. If one truck runs out,
                # its leftover customers try the other one.
                mine, theirs = demand - demand // 2, demand // 2
                mine += max(0, theirs - r_scoops)
                theirs += max(0, (demand - demand // 2) - scoops)
            else:
                theirs = round(self.expected(r_spot, temp) * self.rng.uniform(0.85, 1.15))
            r_sold = min(r_scoops, theirs)
            r_driving = self.drive_cost(r_spot, town.RIVAL_DEPOT)
            r_profit = r_sold * PRICE - r_scoops * COST - r_driving
            rival_result = {"spot": r_spot, "loaded": r_scoops, "demand": theirs, "sold": r_sold, "melted": r_scoops - r_sold,
                            "missed": theirs - r_sold, "driving": r_driving, "profit": r_profit}
            self.rival_profit += r_profit

        sold = min(scoops, mine)
        driving = mods["driving"] if mods.get("driving") is not None else self.drive_cost(spot)
        saved = round((scoops - sold) * COST * mods.get("salvage", 0.0))
        profit = sold * PRICE - scoops * COST - driving + saved
        result = {"date": self.today, "spot": spot, "loaded": scoops, "actual_high": temp, "demand": mine,
                  "sold": sold, "melted": scoops - sold, "missed": mine - sold, "driving": driving, "saved": saved, "profit": profit,
                  "shared": shared, "repeat": spot in self.sold_yesterday, "rival": rival_result}
        self.history.append(result)
        self.profit += profit

        self.sold_yesterday = {spot: {"you"}}
        if rival is not None:
            self.sold_yesterday.setdefault(rival[0], set()).add("rival")
        self.day_number += 1
        return result


# ---- a simple planner, used for testing and later as a baseline ----
def best_plan(week, source="model", depot=town.DEPOT):
    """The spot and load with the highest expected profit, if today's forecast were exactly right.

    It only thinks about today and takes no notice of the other truck. This is
    the simple, fixed strategy the learning rival is measured against.
    """
    temp = week.forecast(source)[0]
    plans = []
    for spot in SPOT_NAMES:
        scoops = min(CAPACITY, round(week.expected(spot, temp)))
        plans.append((scoops * (PRICE - COST) - week.drive_cost(spot, depot), spot, scoops))
    _, spot, scoops = max(plans)
    return spot, scoops
