# Project4_Final

This project is a game that asks one question: how much is a weather forecast worth?
You run an ice cream truck in Durham, NC. Every temperature in the game is real, every forecast comes from the
weather model I built in Project 2, the truck drives with A* from Project 1, and the rival truck is a DQN agent
like the one in Project 3. It is written in Python and uses PyGame for graphics and NumPy for the network.

One round is one real week in Durham between 2022 and 2026. Each morning you see a forecast of the day's high,
pick one of five spots and how many scoops to load, and the truck drives there. Then the day's real high decides
how many people want ice cream. A scoop costs $1 to load and sells for $3, and unsold scoops melt.

The game does not tell you how many scoops to load. For the spot you pick, a chart shows how the day's high turns
into sales there, with the forecast and its usual miss marked on it, and the load is your bet against that line.
Once both trucks have set off, the rival's ratings for the five spots are on screen, and after the day the game
shows how far the day was from what its network expected.

## How it works

| Concept                | From      | In this project                                                              |
|------------------------|-----------|------------------------------------------------------------------------------|
| A* pathfinding         | Project 1 | Finds each truck's cheapest route across a 44×30 map of Durham               |
| Machine learning       | Project 2 | A gradient-boosting model forecasts the daily high 1 to 7 days ahead         |
| Reinforcement learning | Project 3 | The rival truck is a DQN agent that learns where to go and how much to load  |

**A\*.** f(n) = g(n) + h(n), with Manhattan distance for h. Every tile has a cost to enter: highway 1, street 2,
neighbourhood 4, woods 9, and water can't be crossed. The cheapest route is often not the shortest, because A* will
go out of its way to use a highway. The route's cost is what you pay to drive.

**The forecast.** The model from Project 2 is retrained on 2000–2021 and run on every day from 2022 on, so the game
plays on days the model never saw. You plan with the forecast and get paid by what really happens.

**The rival.**

| RL concept | In this project                                                                    |
|------------|------------------------------------------------------------------------------------|
| State      | 28 numbers: what each spot should sell, drive costs, where trucks were yesterday   |
| Actions    | 25: one of 5 spots × one of 5 load sizes                                           |
| Reward     | Its own profit that day                                                            |
| Q(s, a)    | Profit from now to Sunday if it takes action `a` and plays well afterwards         |
| Network    | 28 → 64 → 64 → 25, written from scratch in NumPy                                   |
| Policy     | Pick the action with the highest Q (random 5% of the time while training)          |

It practises for 6,000 weeks against a simple planner, with a replay memory and a target network like the DQN in
Project 3.

## Design notes

- The business numbers are invented. The temperatures and forecasts are real, but crowd sizes, prices and how much
each spot cares about weather are my guesses, picked so the spots differ. The dollar amounts mean nothing outside
the game. The comparisons between strategies are what count.
- Project 2's saved model could not be used directly. It had been trained on all the data, including 2022 onward,
so its forecasts for those years were too accurate (3.5°F off instead of 4.1°F). `make_weather_data.py` retrains
it on 2000–2021 only.
- Two rules tie the days together. Trucks at the same spot split its customers, and a spot that had a truck
yesterday has 30% fewer customers today. Without them each day would be a separate decision and there would be
nothing for reinforcement learning to plan.
- The rival trains on weeks from 2022–2024 and is tested on 91 weeks from 2025 on, with no exploring and no learning.
Every rival plays the same weeks with the same luck, so they can be compared week by week.
- The game rules have no PyGame in them (`icecream.py`), so the rival can play thousands of weeks without a window.
- In career mode the best upgrades are the three algorithms. You start with a paper map, an almanac and no idea
what the rival is thinking, and you buy A*, then the ML forecast, then a radar that reads the rival's network.
Upgrades only change the player's truck, so the experiment results are not affected.
- The panel shows each spot's sales as a range (the forecast minus and plus its usual miss) and the load starts at
zero. An earlier version showed one number and filled it in as the load, so a day was one click and Enter.
- After each day the rival's morning estimate is set beside today's profit plus what it now expects from the days
left, counted at 90%. That sum is the Bellman target, and the gap is the error the network was trained on. The
rival does not learn while you play. The radar upgrade shows the same ratings before you choose.
- Without the A* upgrade the truck takes the route with the fewest tiles. On this map that is often also the
cheapest route, so how much worse it is depends on how ties between equally short routes are broken. The rule used
costs about 30% more than A* on average.

## Files

- `play.py` — one week of play: the trucks, the map and the panel
- `app.py` — title screen, the four modes, career flow, AI Lab overlays
- `icecream.py` — the game's rules, with no window and no AI
- `town.py` — the map and A*
- `rival.py` — the rival: what it sees, its network, DQN
- `train_rival.py`, `evaluate_rival.py` — training and testing
- `make_weather_data.py` — runs my Project 2 model to make the forecasts
- `career.py`, `screens_career.py`, `screens_menu.py` — career mode, the shop and the menus
- `lab_astar.py`, `lab_forecast.py`, `lab_rival.py` — the AI Lab: four searches side by side, forecast error, the network's values
- `sales_chart.py` — the chart of temperature against sales, while planning and after the day
- `juice.py`, `uikit.py`, `uisprites.py` — sound and effects, shared drawing code, icons
- `art/src/` — the scripts that draw the pixel art in `assets/`
- `data/`, `models/`, `runs/` — the forecasts, the nine rivals I trained, and the training and evaluation logs
- `RESEARCH_LOG.md` — a dated timeline of what was added and done each day

## To use

Run with Python 3.10+ after installing the libraries (`pip install -r requirements.txt`).

- `python play.py` — the title screen: career, quick week, two players, AI Lab
- `python play.py 2024-07-08` — straight into the week starting on that Monday
- `python train_rival.py` — train a rival (about two minutes). `--forecast same` or `--forecast perfect` changes what it sees
- `python evaluate_rival.py rival rival_same rival_perfect` — test rivals on weeks they never practised on
- `python play_text.py` — a terminal version with no rival

In a week:

- Click a spot in the list or on the minimap, or press `1`–`5`
- Click the chart at the height you want to load. The dashed line is your load
- `←` `→` change the load by 10 scoops, `↑` `↓` by 50. The load starts at zero
- `Enter` — drive there, or go to the next day
- `L` — hide or show the AI Lab overlays. They start on, and each one has a tag saying which project it comes
  from (A*, ML or RL). The blue truck has a tag saying what drives it
- `M` — mute, `Esc` — pause menu

`make_weather_data.py` needs my Project 2 folder next to this one. The art scripts need Node and the codixel skill.
Neither is needed to play.

## Test Results

Average profit per week on the 91 held-out weeks. I trained three rivals for each forecast with different random seeds.

| Rival saw                   | Seed 0 | Seed 1 | Seed 2 |
|-----------------------------|--------|--------|--------|
| Perfect knowledge           | $872   | $878   | $874   |
| My model                    | $859   | $862   | $850   |
| Same as yesterday           | $817   | $834   | $806   |
| Simple planner, no learning | $306   |        |        |
| Random, no learning         | $382   |        |        |

Week by week against the rival that saw my model, on the same weeks with the same luck:

| Rival saw         | Seed 0     | Seed 1     | Seed 2     |
|-------------------|------------|------------|------------|
| Same as yesterday | $41 worse  | $29 worse  | $44 worse  |
| Perfect knowledge | $13 better | $16 better | $24 better |

A better forecast helped a little, every time. My model was worth about $30–45 a week over "same as yesterday",
around 5%, and a perfect forecast would add only $13–24 more. Learning mattered about ten times more than the
forecast: every trained rival made about $850 a week and the planner made $306.

Unexpected: the planner did worse than random. It picks the same "best" spot as its opponent 6.6 days out of 7,
so both trucks split the crowd and melt half their load. The trained rivals share a spot about one day in seven.

Unexpected: after the first run, the rival with the worst forecast went to the mall most (40% of days against 23%
with perfect knowledge), which looked like it had learned to rely less on the weather. In the second run it
reversed (19% against 33%), so it was one network's habit and not an effect of the forecast.

Before this project I tried two others. In the Snake one I predicted that an agent rewarded for staying alive would
just go in circles. It did not: it ate 16.2 apples a game against 18.1 for the normal agent. The day-by-day story is
in `RESEARCH_LOG.md`.

## Limitations

- One opponent. Every rival trained and tested against the same simple planner. Against a person, or another
trained rival, the results could be different.
- The economics are invented, so with different prices or crowds the forecast could matter more or less.
- Three seeds is enough to see that the order repeats, not enough for exact sizes.
- The model only predicts the high, not rain, which would matter a lot to a real ice cream truck.
- The rival is given "expected sales" already worked out from the forecast. It did not have to learn how temperature
turns into demand.
- The rival's values are discounted (later days count 10% less each day), so its number on a Monday is about a
quarter below what it really goes on to earn. The ranking of spots is not affected.
- The best plan repeats. If you only follow the forecast, one seven-day route (Eno, Downtown, Eno, Downtown,
ballpark, Eno, ballpark) is best in 79 of the 248 weeks, which is every summer week, because crowds depend on the
calendar and not on the weather. A forecast miss costs about $13 on a $216 day. Fixing this needs new rules and
retrained rivals.
- Career mode, the AI Lab and the sounds were built in the last two days and tested by scripts, not by people playing.

## AI use

Used Claude chats and Claude Code, did not use FlintK12.

- Claude pitched the first two project ideas (Wildfire and Snake). I dropped both. The idea of a game built around
A* and my weather predictor was mine, and I chose the ice cream truck from three shapes Claude suggested.
- Claude wrote nearly all of the code, drew the pixel art with the codixel skill, and wrote this README and the
research log.
- For career mode, the AI Lab, the menus, the sounds and the UI icons, Claude ran a team of AI sub-agents, one per
part, plus one to test the result.
- I chose the five spots and directed the design: the centred truck and scrolling map, the minimap, the camera pan,
the bigger map, and showing melted scoops as a loss.
- I ran all the training and all the evaluations in the results above.

**Claude:** https://claude.ai/share/3275b172-d7f7-42dd-b1be-aeb55fc5f4cf

Resources: Open-Meteo historical weather API, PyGame, NumPy, scikit-learn (through Project 2), the codixel
pixel-art skill, and my Projects 1, 2 and 3.
