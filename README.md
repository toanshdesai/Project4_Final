# Ice Cream Truck: Durham

**How much is a weather forecast worth?**

A game about running an ice cream truck in Durham, NC, built to answer that question. Every temperature in it is real, every forecast comes from the weather model I built in Project 2, and the rival truck is a reinforcement-learning agent I trained myself.

![The title screen](art/preview/screen_title.png)

> **TO WRITE (my own words):** two or three sentences on why this question interested me. Why weather, why a game, and what I was curious about going in.

## The question, and how it changed

I did not start here. The day-by-day timeline is in [RESEARCH_LOG.md](RESEARCH_LOG.md). In short:

1. **Wildfire** (Nov 30 – Dec 2). A game where you play a wildfire against an AI fire chief, picked from ideas Claude pitched. I dropped it after reading the rubric. **TO WRITE:** why.
2. **Snake** (Dec 2 – Dec 4). "What did my agent really learn?" I predicted an agent rewarded for staying alive would just go in circles. It didn't. I dropped the project anyway because I didn't like it. **TO WRITE:** why.
3. **Ice cream truck** (Dec 4 on). My own idea: a game that uses A* and my Project 2 weather predictor. The question became: if you plan with a forecast and get paid by what really happens, how much does a better forecast earn you?
4. **The question sharpened** (Dec 8 – 10). Once the rival could learn, the question became: how much is a better forecast worth *to a learning agent*, compared with everything else it learns?

> **TO WRITE (my own words):** how A*, machine learning and reinforcement learning changed how I think about AI over the semester, and what I think my role is in how AI gets used. The rubric asks for this directly.

## The game

One round is one real week in Durham, Monday to Sunday, somewhere between 2022 and 2026.

Each morning you see my model's forecast of the day's high. You choose one of five spots to sell at and how many scoops to load. A* drives the truck there. Then the day's **real** high decides how many people want ice cream.

- A scoop costs $1 to load and sells for $3. Unsold scoops melt.
- **Eno River** depends completely on the weather. **Southpoint Mall** barely does. **The ballpark** is huge on home-game days and dead otherwise. **Duke campus** is busy on term-time weekdays. **Downtown** has a weekday lunch crowd.
- If both trucks park at the same spot, they split its customers.
- A spot that had a truck yesterday has 30% fewer customers today.

### What is real and what is invented

| Real | Invented |
|---|---|
| Every daily high temperature (Open-Meteo archive, Durham, 2022–2026) | Crowd sizes at each spot |
| Every forecast (my Project 2 model, trained on 2000–2021 only) | Prices and costs |
| | How much each spot cares about weather |
| | The map (rough layout of Durham, not street-accurate) |

The invented numbers were chosen so the spots differ. They are not measured data, so the dollar amounts mean nothing outside this game. The comparisons between strategies are what count.

### Modes

- **Career.** A five-week season against a ladder of five rivals, from random choices up to my trained rival that saw the real temperature. Money carries over, there is a shop between weeks, and each week has three stars to earn.
- **Quick week.** One week against a rival you pick.
- **Two players.** Hot-seat on one laptop. Player 2 drives the blue truck, and each player picks in secret.
- **AI Lab.** The same game with overlays that show the algorithms working (press `L` in any mode).

### The best upgrades are algorithms

In career mode you start with almost nothing and buy the three course ideas one at a time, so you feel what each is worth because you paid for it.

![The shop](art/preview/screen_shop.png)

| You start with | You can buy | Course idea |
|---|---|---|
| A paper map: the route with the fewest tiles, ignoring how slow each road is | **A\* GPS**: the cheapest route | A* |
| Grandpa's almanac: the normal high for the date | **Look out the window** (same as yesterday), then **my ML model**, then **the satellite** (the real temperature) | Machine learning |
| No idea what the rival is thinking | **Rival radar**: how the rival's network rates each spot, before you choose | Reinforcement learning |

There are also three plain truck parts (a bigger freezer, a cooler that saves some unsold scoops, a cheaper-running engine). Upgrades only ever change the player's truck, never the rival's, so the experiment results below are unaffected. I re-ran the evaluation after adding them and the numbers did not change.

### The AI Lab overlays

![The AI Lab: A* against three other searches, and the forecast with its usual error](art/preview/screen_lab_astar.png)

- **A\*:** when you pick a spot, the search floods out from the depot on the map and minimap before the route appears, next to a table comparing A*, Dijkstra, greedy best-first and breadth-first search on that same trip.
- **Machine learning:** the week's forecast drawn with a band showing how far off that forecast usually is, which widens the further ahead it looks, against the real highs as they come in.
- **Reinforcement learning:** the value the rival's network gives each spot that morning, and after the day, where it actually went. Press `C` for the rival's learning curve from its training log.

## Where A*, machine learning and reinforcement learning are used

| Technique | From | What it does here |
|---|---|---|
| **A\* pathfinding** | Project 1 | Drives each truck from its depot to a spot across a 44×30 map. Highways cost 1 per tile, streets 2, neighbourhoods 4, woods 9, and water can't be crossed, so the cheapest route is often not the shortest. Five road closures a day and game-day traffic around the ballpark change the routes. The route's cost is what you pay to drive. |
| **Machine learning** | Project 2 | A gradient-boosting model forecasts Durham's daily high 1 to 7 days ahead. It is the forecast you see every morning, and one of the things the rival sees. |
| **Reinforcement learning** | Project 3 | The rival truck is a DQN agent with a NumPy network written from scratch. It learns which spot to go to and how much to load by playing thousands of weeks. |

## How to run it

Needs Python 3.10 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Play (the trained rivals are included in `models/`):

```bash
.venv/bin/python play.py
```

That opens the title screen. In a week: pick a spot by clicking it in the list or on the minimap (or press 1–5), set the scoops with the − and + buttons or the arrow keys, and press Enter. `L` turns the AI Lab overlays on and off, `M` mutes the sound, and `Esc` opens the pause menu. To skip the title screen and play one particular week, add its Monday: `play.py 2024-07-08`.

Train a rival yourself (about two minutes):

```bash
.venv/bin/python train_rival.py
```

Test rivals on weeks they never practised on:

```bash
.venv/bin/python evaluate_rival.py rival rival_same rival_perfect
```

There is also a terminal-only version with no rival: `.venv/bin/python play_text.py`.

### Rebuilding the data and the art (not needed to play)

- `make_weather_data.py` rebuilds `data/durham_forecasts.csv`. It needs my Project 2 folder next to this one and Project 2's Python environment.
- `art/src/town_art.js` redraws the map and sprites from `town.py`. It needs Node and the codixel skill.

## Methods

### The forecasts

`make_weather_data.py` trains the Project 2 model (same code, same tuned settings) on 2000–2021 and runs it on every day from 2022-01-01 to 2026-10-07, which is 1,741 days. It saves each forecast next to what really happened, along with two baseline forecasts.

Project 2's saved model file could not be used directly. It had been trained on all the data, including 2022 onward, so its forecasts for those years came out too accurate (3.5°F off for tomorrow instead of 4.1°F). Retraining on 2000–2021 only gives the errors Project 2 reported.

Average error in °F, by days ahead:

| Forecast | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| My model | 4.11 | 5.57 | 6.06 | 6.28 | 6.40 | 6.45 | 6.52 |
| Same as today (persistence) | 5.15 | 7.16 | 7.86 | 8.39 | 8.71 | 8.65 | 8.64 |
| Normal for the date (climatology) | 6.44 | 6.43 | 6.44 | 6.43 | 6.43 | 6.44 | 6.44 |

### The rival

- **State:** 28 numbers describing the morning, the same information the player has on screen: what each spot should sell today and tomorrow, the rival's drive cost to each, where each truck sold yesterday, the forecast for today and tomorrow, and days left in the week.
- **Actions:** 25, which is 5 spots × 5 load sizes (0.5 to 1.5 times what the forecast suggests the spot will sell).
- **Reward:** the rival's own profit that day.
- **Learning:** DQN with a 28→64→64→25 network, replay memory of 50,000 mornings, a target network copied every 500 steps, discount 0.9, and exploration falling from 100% to 5% over the first 60% of training. Each rival trains for 6,000 weeks.
- **Opponent during training:** a simple planner that picks the best spot for today's forecast and loads exactly what the forecast suggests. It takes a random spot 15% of the time so the rival does not just memorise one opponent's habits.

### Keeping the test honest

- The rival practises only on the 157 weeks from 2022 to 2024. The 91 weeks from January 2025 on are held back for testing.
- In testing there is no exploration and no learning.
- Every rival plays the same 91 weeks with the same random luck against the same opponent, so they can be compared week by week.
- Two fixed strategies play from the rival's depot as baselines: random, and the simple planner.

### The experiment

Train rivals that differ only in the forecast they see: my model, "same as yesterday", or perfect knowledge of the real temperature. Then repeat the whole thing with three different random seeds, to check that a result is not one lucky training run.

## Results

All numbers are from my own runs. The raw output is in `runs/`.

Average profit per week on the 91 held-out weeks:

| Rival saw | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|
| Perfect knowledge | $872 | $878 | $874 |
| My model | $859 | $862 | $850 |
| Same as yesterday | $817 | $834 | $806 |
| *Simple planner (no learning)* | $306 | | |
| *Random (no learning)* | $382 | | |

Week by week against the rival that saw my model (same weeks, same luck):

| Rival saw | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|
| Same as yesterday | $41 worse (±7) | $29 worse (±7) | $44 worse (±9) |
| Perfect knowledge | $13 better (±6) | $16 better (±7) | $24 better (±7) |

### What I can claim

- **A better forecast helps a little, every time.** The order was the same in all three runs: perfect knowledge, then my model, then "same as yesterday".
- **My model is worth about $30–45 a week** to the agent over "same as yesterday", roughly 4–5%.
- **A perfect forecast would add only about $13–24 more.** My model already captures most of what a forecast can give this agent.
- **Learning matters about ten times more than the forecast.** Every trained rival makes around $850 a week. The simple planner makes $306.

### Unexpected results

- **The planner did worse than random.** It picks the same "best" spot as its opponent 6.6 days out of 7, so both trucks split the crowd and each melts half its load. The trained rivals share a spot about one day in seven.
- **A pattern that turned out to be noise.** After the first run, the rival with the worst forecast went to the weather-proof mall most (40% of days, against 23% with perfect knowledge). It looked like the agent had learned to rely less on weather when its forecast was bad. In the second run the pattern reversed (19% against 33%). It was one network's habit, not an effect of the forecast.
- **A pattern that half held.** The rival with perfect knowledge went to the Eno River, the most weather-dependent spot, most often in all three runs (12%, 17%, 16%). But between my model and "same as yesterday" the order was not consistent.

> **TO WRITE (my own words):** what I expected before running the experiment, and what surprised me.

### Limitations

- **One opponent.** Every rival trained and tested against the same simple planner. Against a human, or another trained rival, the results could differ.
- **Invented economics.** The business numbers are my guesses. With different prices or crowds the forecast could matter more or less.
- **Three seeds** is enough to see that the order repeats, not enough for precise sizes.
- **Temperature only.** The model predicts the high, not rain, which would matter a lot to a real ice cream truck.
- **The rival is handed "expected sales"** already worked out from the forecast, the same table the player sees. It did not have to learn how temperature turns into demand.
- **The career mode and AI Lab were built in the last two days by AI sub-agents** and tested by scripts, not by people playing. The upgrade prices and star targets were balanced against a simulated player. The sounds were checked by their numbers, not by ear.
- **The paper map is only as bad as its tie-breaking.** On this grid the cheapest route is usually also one of the shortest, so how much worse "fewest tiles" is depends on which of the equally short routes it picks. The rule used (west-most first, which drives along the main street and then turns) costs about 30% more than A* on average: nothing extra to Downtown, about $16 a day extra to Southpoint.
- **The rival's "value by Sunday" is discounted.** The network was trained with later days counting 10% less each day, so on a Monday its number is about a quarter below the plain total it goes on to earn. The ranking of spots is not affected.
- **I added two rules for the rival's sake** (sharing a spot, and the repeat-visit drop) so that one day's choice affects the next. Without them each day would be a separate decision.

## Files

| File | What it is |
|---|---|
| `play.py` | One week of play: the trucks, the map and the panel |
| `app.py` | Everything around a week: title screen, modes, career flow, AI Lab overlays |
| `career.py`, `screens_career.py` | Career mode: upgrades, stars, achievements, saves, and its screens |
| `screens_menu.py` | Title screen, rival select, help, pause, two-player hand-over |
| `lab_astar.py` | Four search methods side by side, the paper-map route, and the search animation |
| `lab_forecast.py` | How far off each forecast usually is, and the forecast charts |
| `lab_rival.py` | The five rivals, and reading the network's values |
| `juice.py` | Sound (synthesised in code, no audio files) and visual effects |
| `uikit.py`, `uisprites.py` | Shared colours, fonts and drawing helpers; UI icon loader |
| `play_text.py` | Terminal version, no rival |
| `icecream.py` | The game's rules, with no window and no AI |
| `town.py` | The map and A* |
| `rival.py` | The rival: what it sees, its network, DQN |
| `train_rival.py`, `evaluate_rival.py` | Training and testing |
| `make_weather_data.py` | Runs my Project 2 model to make the forecasts |
| `data/durham_forecasts.csv` | Real highs and forecasts, 2022–2026 |
| `models/` | The nine rivals I trained |
| `runs/` | Training logs and evaluation results |
| `art/src/town_art.js`, `art/src/ui_art.js`, `assets/` | The pixel art and the scripts that draw it |
| `RESEARCH_LOG.md` | A dated timeline of what was added and done each day |

## AI use and other resources

I used Claude (Anthropic) throughout, in a claude.ai chat and then in Claude Code. This section says specifically what it did and what I did.

**What Claude did**

- Pitched project ideas on Nov 30 and Dec 2. I picked from them twice (Wildfire, then Snake) and dropped both.
- After I proposed a game using A* and my weather predictor, suggested three shapes it could take. I chose the ice cream truck.
- Wrote nearly all of the code in this repository: the rules, the map and A*, the rival's network and DQN, the training and evaluation scripts, and the game window.
- Drew the pixel art using the codixel skill.
- Proposed the two rules that link the trucks and the days (sharing a spot, and the repeat-visit drop).
- Explained each result as I produced it, including pointing out when a pattern was not supported. It also made a claim about the mall after one run that the second run showed was wrong.
- Drafted the factual sections of this README and wrote the research log, a dated timeline compiled from our session record.
- On Dec 13–14, at my request to "become an entire game company", ran a team of AI sub-agents, each given one role and its own files: career mode and shop, menus, the A* lab, the forecast lab, the rival lab, sound and effects, UI pixel art, and a QA reviewer. Claude wrote their shared brief, restructured `play.py`, wrote `app.py` to join their work, and tested the result by script. Every file listed under "Modes" and "AI Lab" above came from that, and none of it was written by me.

**What I did**

- Came up with the idea of building a game around A* and my Project 2 weather predictor.
- Chose the five Durham spots.
- Directed the design: the centred truck with a scrolling map, the minimap and its icons, the camera pan to a clicked destination, the bigger map and zoom, clearer labels, and showing melted scoops as an explicit loss.
- Built the weather model in Project 2 that every forecast comes from.
- Ran all the training and all the evaluations in the results above.
- Wrote the reflective sections marked in this README.

> **TO WRITE (my own words):** how much of the code I can explain line by line, and what I did to understand the parts I didn't write.

**Conversations**

- claude.ai chat, Nov 30 (brainstorming): https://claude.ai/share/3275b172-d7f7-42dd-b1be-aeb55fc5f4cf
- Claude Code session, Nov 30 – Dec 10 (everything else): **TO ADD:** an export or link

**Other resources**

- [Open-Meteo](https://open-meteo.com/) historical weather API: the source of the Durham weather data, downloaded in Project 2.
- [PyGame](https://www.pygame.org/) for the window and [NumPy](https://numpy.org/) for the network.
- scikit-learn, through Project 2's code, to train the forecasting model.
- The codixel pixel-art skill for Claude Code, used to make the art.
- My own Project 1 (A*), Project 2 (weather model) and Project 3 (NumPy DQN), which this project builds on.

> **TO CONFIRM (only I can say this):** a sentence stating whether I shared code with classmates or used any of theirs, as the Honor Code asks.
