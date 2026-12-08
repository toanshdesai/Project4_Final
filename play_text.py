"""Play one week of the ice cream truck game in the terminal (no graphics yet).

Run:   .venv/bin/python play_text.py              a random week
       .venv/bin/python play_text.py 2024-07-08   the week starting on that Monday

Each morning: read the forecast, pick a spot (1-5), type how many scoops to load.
"""

import random
import sys
from datetime import date

from icecream import Week, SPOT_NAMES, CAPACITY, PRICE, COST, all_mondays, crowd, expected_demand

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def ask_number(prompt, low, high):
    while True:
        answer = input(prompt).strip()
        if answer.isdigit() and low <= int(answer) <= high:
            return int(answer)
        print(f"  Type a whole number from {low} to {high}.")


def main():
    mondays = all_mondays()
    monday = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else random.choice(mondays)
    if monday not in mondays:
        sys.exit(f"{monday} is not a Monday in the data. Try one between {mondays[0]} and {mondays[-1]}.")
    week = Week(monday)

    print(f"\nICE CREAM TRUCK, DURHAM NC: week of {monday:%B %d, %Y}")
    print(f"Every scoop you load costs ${COST:.0f}. Every scoop you sell brings in ${PRICE:.0f}. The truck holds {CAPACITY}.")
    print(f"Scoops you don't sell MELT: you paid ${COST:.0f} each for them and get nothing back.")
    print(f"Load too few and you run out: each customer you turn away is ${PRICE - COST:.0f} of profit you missed.")

    while not week.is_over():
        today = week.today
        forecast = week.forecast("model")
        print(f"\n--- {DAY_NAMES[week.day_number]} {today:%b %d} ---")
        print("My model's forecast:  " + "   ".join(
            f"{DAY_NAMES[week.day_number + k]} {temp:.0f}°" for k, temp in enumerate(forecast)))
        print(f"\n  {'spot':<18}{'happening there today':<24}{'drive':>7}{'would sell if the forecast is right':>40}")
        for i, spot in enumerate(SPOT_NAMES, 1):
            _, reason = crowd(spot, today)
            guess = expected_demand(spot, today, forecast[0])
            print(f"  {i}. {spot:<15}{reason:<24}{'$' + format(week.drive_cost(spot), '.0f'):>7}{guess:>30.0f} scoops")

        spot = SPOT_NAMES[ask_number("\nWhich spot (1-5)? ", 1, 5) - 1]
        scoops = ask_number(f"How many scoops to load (0-{CAPACITY})? ", 0, CAPACITY)
        r = week.play(spot, scoops)

        print(f"\n  The real high was {r['actual_high']:.0f}° (forecast {forecast[0]:.0f}°).")
        print(f"  {r['demand']} people wanted a scoop at {spot}. You loaded {r['loaded']} and sold {r['sold']}.")
        print(f"    sales        {r['sold']:>4} x ${PRICE:.0f}   +${r['sold'] * PRICE:.0f}")
        print(f"    scoops       {r['loaded']:>4} x ${COST:.0f}   -${r['loaded'] * COST:.0f}")
        print(f"    driving                 -${r['driving']:.0f}")
        if r["melted"]:
            print(f"  {r['melted']} scoops MELTED: ${r['melted'] * COST:.0f} of that scoop cost was wasted.")
        if r["missed"]:
            print(f"  You RAN OUT: {r['missed']} customers left empty-handed, ${r['missed'] * (PRICE - COST):.0f} of profit missed.")
        print(f"  Today: ${r['profit']:+.0f}    Week so far: ${week.profit:+.0f}")

    print(f"\nWeek over. You made ${week.profit:.0f}.\n")


if __name__ == "__main__":
    main()
