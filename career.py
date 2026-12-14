"""Career mode: a 5-week season where money carries over and buys upgrades.

The idea in plain words:
  - A season is 5 real summer weeks from one year. Each week you face a
    smarter rival (the LADDER below).
  - The profit you make each week goes into your bank. Between weeks you
    spend the bank on upgrades.
  - Three of the upgrades are the three algorithms from the course:
        GPS       = A* pathfinding            (Project 1)
        Forecast  = machine learning          (Project 2)
        Radar     = reinforcement learning    (Project 3)
    You start without them and feel what each one is worth when you buy it.
  - Each week gives up to 3 stars. Achievements and a "fresh streak" tip
    reward careful play. The final score goes on a high-score table.

This file is only the rules and the save file. It draws nothing (the screens
are in screens_career.py) and it never changes the game's own rules: the
upgrades are handed to icecream.Week.play() as `mods`, which only touch the
player's truck.

The prices and star targets at the top were tuned with
.studio/tests/career/simulate.py, which plays whole seasons automatically.
"""

import json
import random
from datetime import date
from pathlib import Path

import icecream

SAVE_DIR = Path(__file__).parent / "save"
CAREER_FILE = SAVE_DIR / "career.json"
SCORES_FILE = SAVE_DIR / "scores.json"

# ---- the season ----
LADDER = ["rookie", "planner", "same", "model", "perfect"]     # who you face in week 1, 2, 3, 4, 5
SEASON_WEEKS = 5
STAR_TARGETS = [1000, 1150, 1400, 1500, 1600]    # the third star: make at least this much profit in the week
STAR_BONUS = 250                                 # each star adds this much to the final score
START_BANK = 0

# ---- the fresh streak ----
# Every day in a row with nothing melted pays a tip: $10 on day 1, $20 on day 2 ... up to the cap.
STREAK_TIP = 10
STREAK_TIP_CAP = 50

# With only a paper map you take the route with the fewest tiles, which is
# often slow streets instead of the highway. If the game cannot work out that
# route's real cost, this is the guess: 35% dearer than the A* route.
PAPER_MAP_EXTRA = 0.35

# ---- the upgrades ----
# Tier 0 of each upgrade is what you start with and is free.
# "icon" names a picture in assets/ui.png for each tier.
# "values" is what Career.mods() reads for each tier.
UPGRADES = {
    "gps": {
        "name": "Route finder",
        "concept": "A*",
        "icon": ["icon_gps", "icon_astar"],
        "values": [False, True],
        "tiers": [
            {"name": "Paper map", "cost": 0,
             "text": "Takes the route with the fewest tiles and ignores how slow each road is, so driving costs more."},
            {"name": "A* GPS", "cost": 500,
             "text": "A* search finds the cheapest route, not the shortest: it will take a highway the long way round."},
        ],
    },
    "forecast": {
        "name": "Forecast",
        "concept": "Machine learning",
        "icon": ["icon_almanac", "icon_window", "icon_chip", "icon_satellite"],
        "values": ["normal", "same", "model", "perfect"],
        "tiers": [
            {"name": "Grandpa's almanac", "cost": 0,
             "text": "Guesses the normal high for the date, the same guess every year."},
            {"name": "Look out the window", "cost": 300,
             "text": "Guesses that today will be as hot as yesterday was."},
            {"name": "My ML model", "cost": 700,
             "text": "A machine learning model that learned from years of Durham weather to predict today's high."},
            {"name": "Satellite", "cost": 1500,
             "text": "Tells you today's real high before you load, so the forecast is never wrong."},
        ],
    },
    "radar": {
        "name": "Rival radar",
        "concept": "Reinforcement learning",
        "icon": ["lock", "icon_radar"],
        "values": [False, True],
        "tiers": [
            {"name": "No radar", "cost": 0,
             "text": "You have no idea where the rival is heading."},
            {"name": "Rival radar", "cost": 900,
             "text": "Shows how the rival's neural network, trained by reinforcement learning, scores each spot before you choose."},
        ],
    },
    "freezer": {
        "name": "Freezer",
        "concept": None,
        "icon": ["icon_freezer", "icon_freezer", "icon_freezer", "icon_freezer"],
        "values": [150, 200, 250, 300],
        "tiers": [
            {"name": "150 scoops", "cost": 0, "text": "The truck carries up to 150 scoops."},
            {"name": "200 scoops", "cost": 300, "text": "The truck carries up to 200 scoops, for busier days."},
            {"name": "250 scoops", "cost": 500, "text": "The truck carries up to 250 scoops, the same as the rival."},
            {"name": "300 scoops", "cost": 800, "text": "The truck carries up to 300 scoops, more than the rival can."},
        ],
    },
    "cooler": {
        "name": "Cooler",
        "concept": None,
        "icon": ["icon_cooler", "icon_cooler", "icon_cooler"],
        "values": [0.0, 0.3, 0.6],
        "tiers": [
            {"name": "No cooler", "cost": 0, "text": "Every unsold scoop melts and its cost is lost."},
            {"name": "Ice box", "cost": 400, "text": "Keeps some unsold scoops cold: you get back 30% of what they cost."},
            {"name": "Deep freeze", "cost": 800, "text": "Keeps most unsold scoops cold: you get back 60% of what they cost."},
        ],
    },
    "engine": {
        "name": "Engine",
        "concept": None,
        "icon": ["icon_engine", "icon_engine", "icon_engine"],
        "values": [0.0, 0.25, 0.5],
        "tiers": [
            {"name": "Old engine", "cost": 0, "text": "You pay the full cost of every drive."},
            {"name": "Tuned engine", "cost": 350, "text": "Uses less fuel: every drive costs 25% less."},
            {"name": "Hybrid engine", "cost": 700, "text": "Uses far less fuel: every drive costs 50% less."},
        ],
    },
}
ALGORITHM_KEYS = [key for key, upgrade in UPGRADES.items() if upgrade["concept"]]    # gps, forecast, radar

# ---- the achievements ----
# Each one is earned from something that really happens in play. The checks
# are in Career.record_day(), Career.finish_week() and Career.buy().
ACHIEVEMENTS = {
    "first_profit":  {"name": "In the black",       "text": "Finish a day with a profit."},
    "perfect_day":   {"name": "Not a drop wasted",  "text": "A day with nothing melted and no customer missed."},
    "ballpark":      {"name": "Home run",           "text": "Sell every scoop at the ballpark on a game day."},
    "big_day":       {"name": "Three hundred club", "text": "Make $300 or more in one day."},
    "streak3":       {"name": "Fresh streak",       "text": "Three days in a row with nothing melted."},
    "no_share":      {"name": "Elbow room",         "text": "A whole week without sharing a spot with the rival."},
    "three_stars":   {"name": "Hat trick",          "text": "Earn all three stars in one week."},
    "algorithms":    {"name": "Full stack",         "text": "Own all three algorithms: A* GPS, the ML model and the radar."},
    "beat_rookie":   {"name": "Beginner's luck",    "text": "Out-earn the rookie over a week."},
    "beat_planner":  {"name": "Out-planned",        "text": "Out-earn the planner over a week."},
    "beat_same":     {"name": "Yesterday's news",   "text": "Out-earn the rival that learned from yesterday's weather."},
    "beat_model":    {"name": "Model student",      "text": "Out-earn the rival that learned with the ML forecast."},
    "beat_perfect":  {"name": "Giant killer",       "text": "Out-earn the rival that always knows the real weather."},
    "season":        {"name": "End of summer",      "text": "Finish a whole 5-week season."},
    "ten_stars":     {"name": "Star of Durham",     "text": "Collect 10 or more stars in one season."},
}


def _as_date(value):
    """Accept a date or an ISO string like '2025-06-02'."""
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def pick_weeks(seed=None):
    """Five Mondays from one random year, spread from late May to late August.

    The eligible Mondays are cut into 5 equal stretches and one is picked from
    each, so the season always runs from early summer to late summer.
    """
    rng = random.Random(seed)
    mondays = icecream.all_mondays()
    by_year = {}
    for monday in mondays:
        if (5, 18) <= (monday.month, monday.day) <= (8, 31):
            by_year.setdefault(monday.year, []).append(monday)
    years = [year for year, days in by_year.items() if len(days) >= SEASON_WEEKS]
    if not years:                                   # no summer in the data: just take any 5 weeks in order
        return [day.isoformat() for day in sorted(rng.sample(mondays, SEASON_WEEKS))]
    summer = by_year[rng.choice(sorted(years))]
    stretch = len(summer) / SEASON_WEEKS
    picked = []
    for k in range(SEASON_WEEKS):
        choices = summer[int(k * stretch):int((k + 1) * stretch)]
        picked.append(rng.choice(choices))
    return [day.isoformat() for day in picked]


class Career:
    def __init__(self):
        self.weeks = []                # 5 Monday dates as ISO strings
        self.week_index = 0            # which week is next (5 = the season is over)
        self.bank = START_BANK
        self.levels = {key: 0 for key in UPGRADES}       # the tier you own of each upgrade
        self.stars = []                # stars earned in each finished week
        self.achievements = []         # ids from ACHIEVEMENTS, in the order earned
        self.streak = 0                # days in a row with nothing melted
        self.best_day = 0              # the best single day's profit
        self.totals = {"days": 0, "profit": 0, "sold": 0, "melted": 0, "missed": 0, "tips": 0, "spent": 0}
        self.week_days = 0             # days played so far in the current week
        self.week_shared = 0           # ... and how many of them were shared with the rival
        self.last_unlocked = []        # achievement ids earned by the most recent buy()

    # ---- starting, saving and loading ----
    @staticmethod
    def new(seed=None):
        career = Career()
        career.weeks = pick_weeks(seed)
        return career

    @staticmethod
    def exists():
        return Career.load() is not None

    @staticmethod
    def delete():
        try:
            CAREER_FILE.unlink()
        except OSError:
            pass

    def save(self):
        """Write the career to save/career.json. Returns False (quietly) if the disk refuses."""
        data = {"weeks": self.weeks, "week_index": self.week_index, "bank": self.bank, "levels": self.levels,
                "stars": self.stars, "achievements": self.achievements, "streak": self.streak,
                "best_day": self.best_day, "totals": self.totals,
                "week_days": self.week_days, "week_shared": self.week_shared}
        try:
            SAVE_DIR.mkdir(exist_ok=True)
            CAREER_FILE.write_text(json.dumps(data, indent=1))
            return True
        except OSError:
            return False

    @staticmethod
    def load():
        """The saved career, or None if there is no save or it cannot be read."""
        try:
            data = json.loads(CAREER_FILE.read_text())
            career = Career()
            career.weeks = [_as_date(day).isoformat() for day in data["weeks"]]
            playable = set(icecream.all_mondays())
            if len(career.weeks) != SEASON_WEEKS or any(_as_date(day) not in playable for day in career.weeks):
                return None
            career.week_index = max(0, min(SEASON_WEEKS, int(data["week_index"])))
            career.bank = int(data["bank"])
            for key in UPGRADES:
                top = len(UPGRADES[key]["tiers"]) - 1
                career.levels[key] = max(0, min(top, int(data["levels"].get(key, 0))))
            career.stars = [max(0, min(3, int(n))) for n in data["stars"]][:SEASON_WEEKS]
            career.achievements = [name for name in data["achievements"] if name in ACHIEVEMENTS]
            career.streak = int(data.get("streak", 0))
            career.best_day = int(data.get("best_day", 0))
            for key in career.totals:
                career.totals[key] = int(data.get("totals", {}).get(key, 0))
            career.week_days = int(data.get("week_days", 0))
            career.week_shared = int(data.get("week_shared", 0))
            return career
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    # ---- where we are in the season ----
    def is_finished(self):
        return self.week_index >= SEASON_WEEKS

    def monday(self):
        """The Monday of the current week (the last week, once the season is over)."""
        return _as_date(self.weeks[min(self.week_index, SEASON_WEEKS - 1)])

    def opponent_key(self):
        return LADDER[min(self.week_index, SEASON_WEEKS - 1)]

    def star_target(self):
        """The profit needed this week for the third star."""
        return STAR_TARGETS[min(self.week_index, SEASON_WEEKS - 1)]

    def total_stars(self):
        return sum(self.stars)

    # ---- upgrades ----
    def mods(self):
        """What the upgrades you own do, in the form the game uses."""
        value = {key: UPGRADES[key]["values"][self.levels[key]] for key in UPGRADES}
        return {"capacity": value["freezer"], "salvage": value["cooler"], "drive_discount": value["engine"],
                "forecast": value["forecast"], "gps": value["gps"], "radar": value["radar"]}

    def driving(self, astar_dollars, paper_dollars=None):
        """Dollars the player pays for a drive, to pass to Week.play() as mods["driving"].

        astar_dollars  the cheapest route's cost (Week.drive_cost)
        paper_dollars  the fewest-tiles route's cost, if the game worked it out
        Without the GPS you pay the paper-map price; the engine discount comes off either.
        """
        mods = self.mods()
        dollars = astar_dollars
        if not mods["gps"]:
            dollars = paper_dollars if paper_dollars is not None else astar_dollars * (1 + PAPER_MAP_EXTRA)
        return round(dollars * (1 - mods["drive_discount"]))

    def tier(self, key):
        """The tier dict you own now."""
        return UPGRADES[key]["tiers"][self.levels[key]]

    def next_tier(self, key):
        """The next tier dict to buy, or None when the upgrade is maxed."""
        tiers = UPGRADES[key]["tiers"]
        return tiers[self.levels[key] + 1] if self.levels[key] + 1 < len(tiers) else None

    def can_buy(self, key):
        tier = self.next_tier(key)
        return tier is not None and self.bank >= tier["cost"]

    def buy(self, key):
        """Buy the next tier. Returns True if it happened. New achievements go in self.last_unlocked."""
        self.last_unlocked = []
        if not self.can_buy(key):
            return False
        cost = self.next_tier(key)["cost"]
        self.bank -= cost
        self.totals["spent"] += cost
        self.levels[key] += 1
        # "Own all three algorithms" means the real ones: A* GPS, the ML model (tier 2) and the radar.
        if self.levels["gps"] >= 1 and self.levels["forecast"] >= 2 and self.levels["radar"] >= 1:
            self.last_unlocked = self._earn(["algorithms"])
        self.save()
        return True

    def cheapest_next(self):
        """(key, tier dict, dollars still needed) for the cheapest upgrade not yet bought, or None if all are maxed."""
        choices = [(self.next_tier(key)["cost"], key) for key in UPGRADES if self.next_tier(key)]
        if not choices:
            return None
        cost, key = min(choices)
        return key, self.next_tier(key), max(0, cost - self.bank)

    # ---- achievements ----
    def _earn(self, names):
        """Add any of these achievements not already earned. Returns the new ones."""
        new = [name for name in names if name not in self.achievements]
        self.achievements += new
        return new

    def _achievement_events(self, names):
        return [{"kind": "achievement", "title": "Achievement unlocked: " + ACHIEVEMENTS[name]["name"], "text": ACHIEVEMENTS[name]["text"],
                 "amount": 0, "id": name} for name in names]

    # ---- playing ----
    def record_day(self, result):
        """Call once after each day with the dict from Week.play(). Returns a list of things to show.

        Each event is {"kind": "achievement" | "streak" | "tip", "title", "text", "amount"}.
        Tips are paid straight into the bank here.
        """
        events = []
        day = _as_date(result["date"])
        profit, loaded, sold, melted = result["profit"], result["loaded"], result["sold"], result["melted"]

        self.totals["days"] += 1
        self.totals["profit"] += round(profit)
        self.totals["sold"] += sold
        self.totals["melted"] += melted
        self.totals["missed"] += result["missed"]
        self.best_day = max(self.best_day, round(profit))
        self.week_days += 1
        self.week_shared += 1 if result.get("shared") else 0

        # The fresh streak: nothing melted today. Loading nothing at all doesn't count.
        if melted == 0 and sold > 0:
            self.streak += 1
            tip = min(STREAK_TIP_CAP, STREAK_TIP * self.streak)
            self.bank += tip
            self.totals["tips"] += tip
            if self.streak == 1:
                title, text = f"Fresh tip +${tip}", "Nothing melted today, so happy customers tipped."
            else:
                title, text = f"Fresh streak {self.streak} days: tip +${tip}", "Nothing melted again. Keep it going for bigger tips."
            events.append({"kind": "tip", "title": title, "text": text, "amount": tip})
        else:
            if self.streak >= 2:
                events.append({"kind": "streak", "title": "Fresh streak over",
                               "text": f"It lasted {self.streak} days.", "amount": 0})
            self.streak = 0

        earned = []
        if profit > 0:
            earned.append("first_profit")
        if melted == 0 and result["missed"] == 0 and sold > 0:
            earned.append("perfect_day")
        if result["spot"] == "The ballpark" and icecream.is_game_day(day) and sold == loaded and loaded >= 100:
            earned.append("ballpark")
        if profit >= 300:
            earned.append("big_day")
        if self.streak >= 3:
            earned.append("streak3")
        events += self._achievement_events(self._earn(earned))
        # Not saved here on purpose. The save file only changes when a week ends or
        # something is bought, so quitting mid-week and continuing replays the week
        # from Monday without keeping that week's tips.
        return events

    def finish_week(self, player_profit, rival_profit):
        """Call once when Sunday is done. Works out the stars, banks the profit and moves to the next week."""
        opponent = self.opponent_key()
        target = self.star_target()
        reasons = [
            (f"Make a profit: you made {_dollars(player_profit)}", player_profit > 0),
            (f"Beat the rival: {_dollars(player_profit)} against {_dollars(rival_profit)}", player_profit > rival_profit),
            (f"Reach ${target:,}: you made {_dollars(player_profit)}", player_profit >= target),
        ]
        stars = sum(1 for _, earned in reasons if earned)

        bank_before = self.bank
        self.bank = max(0, self.bank + round(player_profit))      # a losing week costs you, but never below zero
        self.stars.append(stars)
        self.week_index += 1

        earned = []
        if player_profit > rival_profit:
            earned.append("beat_" + opponent)
        if stars == 3:
            earned.append("three_stars")
        if self.week_days >= 7 and self.week_shared == 0:
            earned.append("no_share")
        if self.total_stars() >= 10:
            earned.append("ten_stars")
        if self.is_finished():
            earned.append("season")
        new = self._earn(earned)
        self.week_days, self.week_shared = 0, 0
        self.save()
        return {"stars": stars, "reasons": reasons, "bank_before": bank_before, "bank_after": self.bank,
                "new_achievements": new}

    def kit_value(self):
        """What you have paid for the upgrades you own."""
        return sum(tier["cost"] for key in UPGRADES for tier in UPGRADES[key]["tiers"][:self.levels[key] + 1])

    def score_parts(self):
        """The three parts of the score, as (label, dollars) pairs."""
        return [("Money in the bank", self.bank),
                ("Upgrades on the truck", self.kit_value()),
                (f"{self.total_stars()} stars x ${STAR_BONUS}", STAR_BONUS * self.total_stars())]

    def score(self):
        """The season score: what the business is worth, plus a bonus for every star.

        The upgrades count at the price you paid. Without that, the best way to
        score would be to buy nothing and sit on the money, which is no fun and
        hides the algorithms the game is about.
        """
        return sum(dollars for _, dollars in self.score_parts())


def _dollars(amount):
    """$1,240 or -$40 (no plus sign, unlike uikit.money)."""
    return f"{'-' if amount < 0 else ''}${abs(amount):,.0f}"


# ---- high scores ----
def load_scores():
    """The saved high scores, best first: [{"name", "score", "stars", "date"}]. Empty if there are none."""
    try:
        rows = json.loads(SCORES_FILE.read_text())
        scores = [{"name": str(row["name"])[:10], "score": int(row["score"]), "stars": int(row["stars"]),
                   "date": str(row.get("date", ""))} for row in rows]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return sorted(scores, key=lambda row: -row["score"])[:10]


def add_score(name, score, stars):
    """Add a score, keep the best 10 and save. Returns the new score's rank (1 = best), or None if it missed the table."""
    entry = {"name": (str(name).strip() or "YOU")[:10], "score": int(score), "stars": int(stars),
             "date": date.today().isoformat()}
    scores = load_scores() + [entry]
    scores = sorted(scores, key=lambda row: -row["score"])[:10]     # sorted() keeps ties in order, so older scores stay ahead
    try:
        SAVE_DIR.mkdir(exist_ok=True)
        SCORES_FILE.write_text(json.dumps(scores, indent=1))
    except OSError:
        pass
    for place, row in enumerate(scores):
        if row is entry:
            return place + 1
    return None


def rank_for(score):
    """Where a score would land on the table (1 = best), or None if it would not make the top 10."""
    place = 1 + sum(1 for row in load_scores() if row["score"] >= score)
    return place if place <= 10 else None
