"""Test rivals on weeks they never practised on (2025 onward), with no exploring and no learning.

Run:   .venv/bin/python evaluate_rival.py                     tests the rival called "rival"
       .venv/bin/python evaluate_rival.py rival rival_same     tests several, side by side

Every rival plays the same weeks, with the same luck, against the same
opponent (the simple planner using my model's forecast). Two fixed strategies
are always included for comparison, both playing from the rival's depot:

  random    any spot, any load
  planner   best spot for today's forecast, full load, ignoring the other truck

Prints a table and adds the rows to runs/rival_evaluations.csv. If you name
more than one rival, it also compares each of them with the first one WEEK BY
WEEK. Because they all play the same weeks with the same luck, the difference
on each week is a much sharper test than comparing two averages.
"""

import argparse
import csv
import json
import random
import statistics
from pathlib import Path

import town
from icecream import Week, SPOT_NAMES, best_plan
from rival import load_rival, observe, decode, ACTIONS
from train_rival import test_weeks


SHORT = ["Duke", "Downtown", "Ballpark", "Eno", "Mall"]       # the five spots, in the game's order


def play_weeks(choose, weeks):
    """Play every week with `choose(week) -> (spot, scoops)` as the rival. Returns one row per week."""
    rows = []
    for i, monday in enumerate(weeks):
        week = Week(monday, seed=i)                       # same seed for every rival: same luck
        shared, spots = 0, []
        while not week.is_over():
            rival_move = choose(week)
            result = week.play(*best_plan(week, "model"), rival=rival_move)
            shared += result["shared"]
            spots.append(rival_move[0])
        rows.append({"rival": week.rival_profit, "planner": week.profit, "shared": shared, "spots": spots})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*", default=["rival"])
    args = parser.parse_args()
    weeks = test_weeks()
    print(f"Testing on {len(weeks)} weeks from {weeks[0]} to {weeks[-1]} that no rival practised on.\n")

    rng = random.Random(0)
    contenders = {
        "random": lambda week: decode(week, rng.randrange(ACTIONS)),
        "planner": lambda week: best_plan(week, "model", town.RIVAL_DEPOT),
    }
    for name in args.names:
        agent = load_rival(name)
        if agent is None:
            print(f"(no trained rival called '{name}' in models/, skipping)")
            continue
        info = json.loads(Path(f"models/{name}.json").read_text())
        source = info["forecast"]
        contenders[name] = lambda week, agent=agent, source=source: decode(week, agent.act(observe(week, source)), source)

    print(f"{'rival':<14}{'its profit':>11}{'+/-':>6}{'opponent':>10}{'same spot':>11}   where it went")
    out, weekly = [], {}
    for name, choose in contenders.items():
        rows = play_weeks(choose, weeks)
        profit = weekly[name] = [r["rival"] for r in rows]
        mean = statistics.mean(profit)
        # Standard error: how much the average would wobble with a different set of weeks.
        wobble = statistics.stdev(profit) / len(profit) ** 0.5
        opponent = statistics.mean(r["planner"] for r in rows)
        shared = statistics.mean(r["shared"] for r in rows)
        visits = [s for r in rows for s in r["spots"]]
        share = "  ".join(f"{short} {visits.count(spot) / len(visits):.0%}" for spot, short in zip(SPOT_NAMES, SHORT))
        print(f"{name:<14}{'$' + format(mean, '.0f'):>11}{wobble:>6.0f}{'$' + format(opponent, '.0f'):>10}{shared:>9.1f}/7   {share}")
        out.append([name, len(weeks), round(mean, 1), round(wobble, 1), round(opponent, 1), round(shared, 2)])

    Path("runs").mkdir(exist_ok=True)
    log = Path("runs/rival_evaluations.csv")
    is_new = not log.exists()
    with open(log, "a", newline="") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["rival", "weeks", "mean_weekly_profit", "standard_error", "opponent_mean_profit", "shared_days_per_week"])
        writer.writerows(out)
    print("\nProfits are dollars per week. +/- is the standard error of that average.")

    trained = [name for name in args.names if name in weekly]
    if len(trained) > 1:
        first = trained[0]
        print(f"\nWeek by week against '{first}' (same weeks, same luck):")
        for name in trained[1:]:
            gaps = [a - b for a, b in zip(weekly[name], weekly[first])]
            mean = statistics.mean(gaps)
            wobble = statistics.stdev(gaps) / len(gaps) ** 0.5
            won = sum(g > 0 for g in gaps)
            # A gap more than about twice its +/- is unlikely to be luck in which weeks were played.
            verdict = "clear" if abs(mean) > 2 * wobble else "could be luck"
            print(f"  {name:<16}{'+' if mean >= 0 else '-'}${abs(mean):.0f} a week (+/- {wobble:.0f}), "
                  f"ahead in {won} of {len(gaps)} weeks: {verdict}")


if __name__ == "__main__":
    main()
