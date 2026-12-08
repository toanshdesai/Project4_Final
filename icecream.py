"""The ice cream truck game's rules, with no window and no AI.

One round is one real week in Durham (Monday to Sunday), somewhere between
2022 and 2026. Each morning you see a forecast of the day's high, decide how
many scoops to load and which spot to sell at, and then the day's REAL high
decides how many people want ice cream.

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
        self._routes = {}                    # A* results, worked out once per day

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

    def route(self, spot):
        """Today's cheapest route from the depot to a spot, found by A*. Returns (path, cost, tiles explored)."""
        if self.day_number not in self._routes:
            costs = town.costs_for(self.today, is_game_day(self.today))
            self._routes[self.day_number] = {name: town.astar(costs, town.DEPOT, town.WHERE[name]) for name in SPOT_NAMES}
        return self._routes[self.day_number][spot]

    def drive_cost(self, spot):
        """Dollars to drive to a spot today. It changes with road works and game-day traffic."""
        return round(self.route(spot)[1] * DRIVE_DOLLARS)

    def play(self, spot, scoops):
        """Sell at `spot` today with `scoops` loaded. Returns what happened."""
        scoops = max(0, min(CAPACITY, int(scoops)))
        temp = self.actual()
        demand = round(expected_demand(spot, self.today, temp) * self.rng.uniform(0.85, 1.15))
        sold = min(scoops, demand)
        driving = self.drive_cost(spot)
        profit = sold * PRICE - scoops * COST - driving
        result = {"date": self.today, "spot": spot, "loaded": scoops, "actual_high": temp, "demand": demand,
                  "sold": sold, "melted": scoops - sold, "missed": demand - sold, "driving": driving, "profit": profit}
        self.history.append(result)
        self.profit += profit
        self.day_number += 1
        return result


# ---- a simple planner, used for testing and later as a baseline ----
def best_plan(week, source="model"):
    """The spot and load with the highest expected profit, if today's forecast were exactly right."""
    temp = week.forecast(source)[0]
    plans = []
    for spot in SPOT_NAMES:
        scoops = min(CAPACITY, round(expected_demand(spot, week.today, temp)))
        plans.append((scoops * (PRICE - COST) - week.drive_cost(spot), spot, scoops))
    _, spot, scoops = max(plans)
    return spot, scoops
