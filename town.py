"""The map of (a very simplified) Durham, and A* to drive across it.

The map is drawn by hand below, one character per tile. It is not
street-accurate: it keeps the rough layout (Eno River to the north, Duke to
the west, downtown in the middle, Southpoint to the south, and I-85, the
Durham Freeway and I-40 running east-west) and nothing more.

Map key:  = highway   - street   . neighbourhood   T woods   ~ water
          U Duke campus   D Downtown   B The ballpark   E Eno River
          S Southpoint Mall   H Depot (where your truck starts each day)
          R Rival depot (where the rival truck starts)

Every tile has a cost to drive through. Highways are cheap, neighbourhood
streets are slow, woods are very slow, water is impassable. A* finds the
cheapest route, which is often NOT the shortest one: it will go out of its way
to use a highway.

Two things change the costs from day to day, so the best route changes too:
  road works     a few road tiles are closed each day
  game traffic   on home-game days the streets around the ballpark are jammed
"""

import heapq
import random

MAP = [
    "TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
    "TTTT~~~~~~TTTTTTTTTTTTTTTTTTTTTT~~~~~TTTTTTT",
    "TTTT~~~~~~~TTTTT~~~~~~~~~~~TTT~~~~~~~~TTTT~~",
    "~~~~TTTTTT~~~~~~~~~~~~~~~~~~~~~~TTTTT~~~~~~~",
    "~~~~TTTTTTT~~~~~TTTTTETTTTT~~~TTTTTTTT~~~~TT",
    "TTTTTTTTTTTTTT.......-.......TTTTTTTTTTTTTTT",
    "TTTTTTTTTTTTT........-........TTTTTTTTTTTTTT",
    "TT...................-....................TT",
    "============================================",
    "TTTTT.=......-.......-....-.........-.....TT",
    "TTTTT.=......-.......-....-.........-..~~~TT",
    "TTTTT.=......-.......-....-.........-..~~~TT",
    "TTTTT.=-U------------D----H.........-.....TT",
    "TTTTT.=......-.......-....-...-.....-.....TT",
    "TTTTT.=......-.......-....-...-.....-.....TT",
    "============================================",
    "TT....=...............-.......-.....-.....TT",
    "TT....=..............B-.......-TTTT.-.....TT",
    "TT....=...............-.......-TTTT.-.....TT",
    "TT....=...............-R......-TTTT.-.....TT",
    "TT....=------------------------------.....TT",
    "T~~~~.=...............-.......-.....-.....TT",
    "~~~~~.=...TTTT........-.......-.....-.....TT",
    "~~~~~.=...TTTT........-.......-.....-.....TT",
    "T~~~~.=...............-.......-.....-.....TT",
    "============================================",
    "TT....................-.......TTTTTTTTT...TT",
    "TT...................S-.......TTTTTTTTT...TT",
    "TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
    "TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT",
]
ROWS, COLS = len(MAP), len(MAP[0])
assert all(len(row) == COLS for row in MAP), "every map row must be the same length"

# Cost to drive INTO each kind of tile. Water (~) is not listed: you can't.
TILE_COST = {"=": 1, "-": 2, ".": 4, "T": 9}
SPOT_TILE_COST = 2
PLACES = {"U": "Duke campus", "D": "Downtown", "B": "The ballpark", "E": "Eno River",
          "S": "Southpoint Mall", "H": "Depot", "R": "Rival depot"}

WHERE = {PLACES[ch]: (r, c) for r, row in enumerate(MAP) for c, ch in enumerate(row) if ch in PLACES}
DEPOT = WHERE["Depot"]
RIVAL_DEPOT = WHERE["Rival depot"]

ROAD_WORKS_PER_DAY = 5
TRAFFIC_RADIUS = 2          # tiles around the ballpark that jam on game days
TRAFFIC_TIMES = 4           # how many times slower those tiles get


def road_works(day):
    """The road tiles closed on a given date. The same date always gives the same closures."""
    rng = random.Random(day.toordinal())
    near_a_place = {(r + dr, c + dc) for r, c in WHERE.values() for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
    roads = [(r, c) for r in range(ROWS) for c in range(COLS) if MAP[r][c] in "=-" and (r, c) not in near_a_place]
    return set(rng.sample(roads, ROAD_WORKS_PER_DAY))


def costs_for(day, game_day=False):
    """{tile: cost to enter} for one date. Tiles that can't be driven on are left out."""
    closed = road_works(day)
    ballpark = WHERE["The ballpark"]
    costs = {}
    for r in range(ROWS):
        for c in range(COLS):
            ch = MAP[r][c]
            if ch == "~" or (r, c) in closed:
                continue
            cost = SPOT_TILE_COST if ch in PLACES else TILE_COST[ch]
            if game_day and max(abs(r - ballpark[0]), abs(c - ballpark[1])) <= TRAFFIC_RADIUS:
                cost *= TRAFFIC_TIMES
            costs[(r, c)] = cost
    return costs


def manhattan(a, b):
    """Tiles between two cells moving only up/down/left/right.

    The cheapest tile costs 1, so this never overestimates the real cost,
    which is what A* needs from its heuristic to guarantee the cheapest route.
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(costs, start, goal):
    """Cheapest route from start to goal. Returns (path, total cost, tiles explored)."""
    best = {start: 0}                        # g: cheapest known cost to reach each tile
    came_from = {}
    frontier = [(manhattan(start, goal), start)]    # (g + h, tile), smallest first
    done = set()
    while frontier:
        _, tile = heapq.heappop(frontier)
        if tile == goal:
            path = [tile]
            while tile in came_from:
                tile = came_from[tile]
                path.append(tile)
            return path[::-1], best[goal], len(done)
        if tile in done:
            continue
        done.add(tile)
        for d_row, d_col in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nxt = (tile[0] + d_row, tile[1] + d_col)
            if nxt not in costs:
                continue
            g = best[tile] + costs[nxt]
            if g < best.get(nxt, float("inf")):
                best[nxt] = g
                came_from[nxt] = tile
                heapq.heappush(frontier, (g + manhattan(nxt, goal), nxt))
    return None, float("inf"), len(done)
