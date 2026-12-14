# Research log

A timeline of what was added and what got done on each day. Compiled by Claude from the record of our sessions.

## November 30

- Brainstormed project ideas with Claude in a claude.ai chat. Turned down the first two rounds (genre clones such as a lane battler, a tower defense and a racing game).
- Picked Wildfire from the third round: you play a wildfire, an AI fire chief fights it.
- Moved to Claude Code.
- Added the fire simulation: a terrain grid of water, grass and forest, with fire spreading by fuel, wind and humidity.
- Added a playable PyGame window: click to drop a spark, watch it spread.

## December 2

**Wildfire**

- Supplied a pixel-art wildfire image as a style reference. Added pixel art for the map: pine forest, animated flames, firelight, ash and embers.
- Added an ignition predictor: features for each cell, a data-collection script, and a training script comparing a baseline, logistic regression and gradient boosting.
- Ran the data collection and training. Gradient boosting scored 80.8% accuracy against 72.4% for the baseline.
- Added fire crews that drive with A*, avoid cells predicted to burn, and cut firebreaks.
- Measured the crews: they cut the average burn from 81% of the map to 56%.
- The rubric arrived. Dropped Wildfire and removed its files.

**Snake**

- Chose a research question instead of a build: train an agent on a small game, then test what it really learned.
- Chose Snake as the game.
- Added the Snake game with levels generated from a seed number, and a keyboard-play window.
- Wrote down two predictions before training anything: an agent rewarded for staying alive will just go in circles, and an agent trained on levels 1–20 will do badly on level 50.
- Added pixel art for the snake, apple and walls, from a reference image.
- Added the agent (DQN with a NumPy network), two reward rules, and training, evaluation and watch scripts.
- Trained an agent on each reward rule and evaluated both on the same 20 games.
- Result: the agent rewarded for staying alive did not circle. It ate 16.2 apples a game and lasted 141 steps, against 18.1 apples and 137 steps for the normal agent. The first prediction was wrong.
- First commit: "Created snake game, first game idea".

## December 4

- Dropped Snake and removed its files.
- Came up with a new direction: a game that uses A* and my Project 2 weather predictor, with reinforcement learning if possible.
- Chose the ice cream truck game from three possible shapes.
- Chose the five selling spots: Duke campus, Downtown, the ballpark, Eno River and Southpoint Mall.
- Added `make_weather_data.py`. It runs my Project 2 model over every day from 2022 to 2026 and saves each forecast next to the real temperature.
- Found that Project 2's saved model had been trained on all the data, so its forecasts for 2022 onward were too accurate (3.5° off instead of 4.1°). Fixed by retraining on 2000–2021 only.
- Added the game rules (`icecream.py`) and a terminal version.
- Played the terminal version. Relabelled a confusing column, and made melted and missed scoops show as explicit dollar losses.
- Added the map of Durham and A* driving (`town.py`), with daily road works and game-day traffic.
- Added a game window.
- Replaced the flat-colour window with pixel art. Added a minimap, and a camera that keeps the truck centred while the map scrolls.
- Expanded the map from 28×18 to 44×30 tiles, zoomed in, and made the camera pan to a destination when it is clicked.
- First check of the research question with a simple planner: a better forecast earned a few percent more.

## December 8

- Committed the game: "Game created and finalized, first steps staged".
- Added the rival truck: a DQN agent with a NumPy network (`rival.py`), its own depot, and blue truck art.
- Added two rules: trucks at the same spot split the customers, and a spot that had a truck yesterday has 30% fewer.
- Added `train_rival.py` (trains on 2022–2024 weeks) and `evaluate_rival.py` (tests on 2025–2026 weeks against random and planner baselines).
- Trained the rival and evaluated it: $859 a week, against $306 for the planner and $382 for random.
- Unexpected: the planner did worse than random, because it picks the same spot as its opponent 6.6 days out of 7.
- Trained two more rivals, one seeing "same as yesterday" and one seeing the real temperature.
- First comparison: $872 with perfect knowledge, $859 with my model, $817 with "same as yesterday".

## December 10

- Added a week-by-week comparison to the evaluation script. Against the rival using my model: $41 a week worse for "same as yesterday", $13 better for perfect knowledge.
- Trained two more rivals for each forecast with different random seeds, nine rivals in all.
- The profit order held in all three seeds.
- A pattern from the first run (the worst-forecast rival parking at the mall most) reversed in the second run. It was noise.
- The rival with perfect knowledge went to the Eno River most often in all three seeds.
- Added the README, this log, `requirements.txt` and `.gitignore`.

## December 13

- Decided to turn the game into a full product.
- Saved a backup of the project.
- Added player-only upgrade hooks to the rules. Re-ran the evaluation: the rival results were unchanged ($859).
- Restructured `play.py` for selectable opponents, player upgrades and two-player turns.
- Added `uikit.py` (shared colours, fonts and drawing helpers).
- Claude ran seven AI sub-agents in parallel from one shared brief, one per role: career and shop, menus, A* lab, forecast lab, rival lab, sound and effects, UI art.

## December 14

- Added career mode (`career.py`, `screens_career.py`): a five-week season, six upgrades, three stars a week, 15 achievements, saves and high scores.
- Added the title screen, rival select, help, pause and two-player hand-over screens (`screens_menu.py`).
- Added the A* lab (`lab_astar.py`): A*, Dijkstra, greedy and breadth-first search side by side, the paper-map route, and a search animation.
- Added the forecast lab (`lab_forecast.py`): how far off each forecast usually is, and the forecast charts.
- Added the rival lab (`lab_rival.py`): five named rivals, and a panel showing the value the network gives each spot.
- Added sound and effects (`juice.py`) and the UI icons and logo (`uisprites.py`, `assets/ui.png`).
- Added `app.py`, which joins the modes together: career, quick week, two players and AI Lab.
- Tested every mode end to end by script, plus about 15,000 random inputs. No crashes.
- An AI QA reviewer found six problems. Fixed all six: a career money exploit, a two-player leak, a free radar, a wrong A* panel without the GPS, result lines that did not add up with a cooler, and overstated wording.
- Updated the README for the new modes.
- Checked the presentation slide by slide and fixed title boxes and a wrapped line.
- Played the game and found three problems: small text looked bold and squashed, I could not see how temperature became sales, and every day felt like click and Enter.
- Measured it: one seven-day route is the best plan in 79 of 248 weeks, and a forecast miss costs about $13 on a $216 day. The game was filling in the load for me.
- Made small text regular weight.
- Added `sales_chart.py`: a chart of temperature against sales for the picked spot, with the forecast, its usual miss and my load on it. The panel now shows a range for each spot and the load starts at zero.
- The rival's ratings now show in every mode once both trucks set off. After the day a box shows how far the day was from what its network expected (today's profit plus what it expects next, against its morning estimate).
- Did not change the rules in `icecream.py`, so the rival results still stand. Re-ran the scripted play-through and random-input test: no crashes.
- Still could not tell where A*, ML and RL were in the game. Turned the AI Lab overlays on by default, added a tag to each one naming its project, a tag over the blue truck ("RL agent"), and "A* route" on each spot's drive cost.
- Had two AI reviewers look at the concept and the execution.
