"""Train the rival truck.

Run:   .venv/bin/python train_rival.py
       .venv/bin/python train_rival.py --name rival_same --forecast same

  --name      what to call this rival (files are saved under this name; the game loads "rival")
  --forecast  which forecast the rival sees while learning:
              model (my Project 2 model), same (same as yesterday),
              normal (normal for the date) or perfect (the real temperature)
  --weeks     how many weeks to practise for                  (default 6000)
  --gamma     how much later days count, 0 to 1                (default 0.9)

The rival practises on weeks from 2022-2024 only. Weeks from 2025 on are kept
back, so evaluate_rival.py can test it on weather it has never played.

Its practice opponent is the simple planner from icecream.py (best spot for
today's forecast, ignoring the other truck), which sometimes picks a spot at
random so the rival doesn't just memorise one opponent's habits.

Saves: models/<name>.npz   the trained network
       runs/<name>.csv     one line per practice week, for graphs and the write-up
"""

import argparse
import csv
import json
import random
import time
from datetime import date
from pathlib import Path

import numpy as np

from icecream import Week, SPOT_NAMES, FORECASTERS, all_mondays, best_plan
from rival import Agent, observe, decode

TEST_FROM = date(2025, 1, 1)          # weeks from here on are never used for training
OPPONENT_RANDOM = 0.15                # how often the practice opponent picks a random spot


def training_weeks():
    return [m for m in all_mondays() if m < TEST_FROM]


def test_weeks():
    return [m for m in all_mondays() if m >= TEST_FROM]


def opponent_move(week, rng, wander=OPPONENT_RANDOM):
    """The practice opponent: the simple planner, with an occasional random spot."""
    spot, scoops = best_plan(week, "model")
    if rng.random() < wander:
        spot = rng.choice(SPOT_NAMES)
        scoops = round(week.expected(spot, week.forecast("model")[0]))
    return spot, scoops


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="rival")
    parser.add_argument("--forecast", default="model", choices=FORECASTERS)
    parser.add_argument("--weeks", type=int, default=6000)
    parser.add_argument("--gamma", type=float, default=0.9)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    weeks = training_weeks()
    agent = Agent(seed=args.seed, gamma=args.gamma)
    rng = random.Random(args.seed)
    Path("models").mkdir(exist_ok=True)
    Path("runs").mkdir(exist_ok=True)

    print(f"Training '{args.name}': forecast = {FORECASTERS[args.forecast]}, gamma = {args.gamma}")
    print(f"Practising on {len(weeks)} real weeks from {weeks[0]} to {weeks[-1]}, {args.weeks} rounds.")
    print(f"{'week':>6}{'explore':>9}{'rival $':>9}{'planner $':>11}{'same spot':>11}   (averages over the last 250 weeks)")

    rows, recent, started = [], [], time.time()
    for episode in range(1, args.weeks + 1):
        # Explore a lot at first, then less: epsilon falls from 1 to 0.05 over the first 60% of weeks.
        epsilon = max(0.05, 1 - episode / (0.6 * args.weeks))
        week = Week(rng.choice(weeks), seed=rng.randrange(1_000_000))
        state, shared_days = observe(week, args.forecast), 0

        while not week.is_over():
            action = agent.act(state, epsilon)
            result = week.play(*opponent_move(week, rng), rival=decode(week, action, args.forecast))
            reward = result["rival"]["profit"] / 100
            shared_days += result["shared"]
            over = week.is_over()
            next_state = state if over else observe(week, args.forecast)
            agent.remember(state, action, reward, next_state, over)
            agent.learn()
            state = next_state

        row = {"week": episode, "epsilon": round(epsilon, 3), "monday": week.monday.isoformat(),
               "rival_profit": week.rival_profit, "planner_profit": week.profit, "shared_days": shared_days}
        rows.append(row)
        recent = (recent + [row])[-250:]
        if episode % 250 == 0:
            mean = lambda key: sum(r[key] for r in recent) / len(recent)
            print(f"{episode:>6}{epsilon:>9.2f}{mean('rival_profit'):>9.0f}{mean('planner_profit'):>11.0f}{mean('shared_days'):>9.1f}/7")

    agent.net.save(f"models/{args.name}.npz")
    with open(f"runs/{args.name}.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    Path(f"models/{args.name}.json").write_text(json.dumps(vars(args)))
    print(f"Done in {time.time() - started:.0f}s. Saved models/{args.name}.npz and runs/{args.name}.csv")


if __name__ == "__main__":
    main()
