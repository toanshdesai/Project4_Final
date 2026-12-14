"""A* made visible: four ways to search the map, and a way to watch them work.

The truck has to get from the depot to a spot across a map where every tile
has a cost to drive into (highway 1, street 2, neighbourhood 4, woods 9).
All four searches below work the same way:

    keep a "frontier" of tiles we know how to reach but have not looked at yet;
    take the most promising tile off the frontier ("expand" it);
    add its neighbours to the frontier;
    repeat until the tile we take off is the goal.

The ONLY thing that differs between them is what "most promising" means.
That is the function `score` below: four lines, one per method.
(`tie_break`, just under it, only settles which of two equal scores goes first.)

    astar      cost so far + a guess of the cost still to go   (cheapest route, little searching)
    dijkstra   cost so far                                      (cheapest route, lots of searching)
    greedy     only the guess of the cost still to go           (very little searching, not the cheapest)
    bfs        number of tiles so far, ignoring what they cost  (fewest tiles, not the cheapest)

The game uses this in three places:
  - "Paper map" (before the player buys A*): the truck takes the BFS route, the
    one a person would draw by counting squares on a map, and pays its real cost.
  - The AI Lab: `SearchAnimation` replays a search on the map, tile by tile.
  - The stats panel and the result screen: `draw_stats` and `route_story` turn
    the numbers into one true sentence.

Nothing here changes the game's rules: `search(..., "astar")` gives the same
route cost as `town.astar`.
"""

import heapq

import pygame

import town
from icecream import DRIVE_DOLLARS
from uikit import *

METHODS = ["astar", "dijkstra", "greedy", "bfs"]
METHOD_NAMES = {"astar": "A*", "dijkstra": "Dijkstra", "greedy": "Greedy", "bfs": "BFS"}

NEIGHBOURS = ((-1, 0), (1, 0), (0, -1), (0, 1))     # up, down, left, right


# ---------------------------------------------------------------- searching

def score(method, cost_so_far, tiles_so_far, tile, goal):
    """How promising a tile on the frontier is. The smallest score is expanded next.

    THIS is the one place where the four methods differ.
    """
    guess_to_go = town.manhattan(tile, goal)        # the heuristic: never more than the real cost
    if method == "astar":
        return cost_so_far + guess_to_go
    if method == "dijkstra":
        return cost_so_far
    if method == "greedy":
        return guess_to_go
    if method == "bfs":
        return tiles_so_far
    raise ValueError(f"unknown search method: {method}")


def tie_break(method, tile):
    """Which of two tiles with the SAME score comes off the frontier first (smallest first).

    For A*, Dijkstra and greedy this is the tile itself, exactly as town.astar does it,
    so A* here drives the very same route as the game.
    BFS needs more care. On a grid there are usually MANY routes with the same number
    of tiles, some along roads and some straight through the woods, and BFS cannot
    tell them apart: the tie-break alone decides which one it returns. Taking the
    west-most tile first gives the route a person would read off a paper map: stay on
    the road you are on until you are level with the place, then turn.
    """
    row, col = tile
    return (col, row) if method == "bfs" else (row, col)


def search(costs, start, goal, method="astar"):
    """Find a route from start to goal with one of the four methods.

    costs is {tile: cost to drive into it}, from town.costs_for(day, game_day).
    Returns a dict:
        method    the method's key
        path      list of tiles from start to goal (None if there is no way through)
        cost      the real driving cost of that path (infinity if there is none)
        order     the tiles in the order they were expanded (taken off the frontier)
        explored  how many tiles that is
    """
    score(method, 0, 0, start, goal)                # fail straight away on a misspelt method
    cost = {start: 0}                               # real driving cost of the route we know to each tile
    tiles = {start: 0}                              # how many tiles long that route is
    best_score = {start: score(method, 0, 0, start, goal)}
    came_from = {}
    frontier = [(best_score[start], tie_break(method, start), start)]    # smallest score comes off first
    done = set()
    order = []
    path = None
    while frontier:
        _, _, tile = heapq.heappop(frontier)
        if tile == goal:
            path = [tile]
            while path[-1] in came_from:
                path.append(came_from[path[-1]])
            path.reverse()
            break
        if tile in done:
            continue                                # an old, worse entry for a tile already expanded
        done.add(tile)
        order.append(tile)
        for d_row, d_col in NEIGHBOURS:
            nxt = (tile[0] + d_row, tile[1] + d_col)
            if nxt not in costs or nxt in done:
                continue
            new_cost = cost[tile] + costs[nxt]
            new_tiles = tiles[tile] + 1
            new_score = score(method, new_cost, new_tiles, nxt, goal)
            if new_score < best_score.get(nxt, float("inf")):
                best_score[nxt] = new_score
                cost[nxt] = new_cost
                tiles[nxt] = new_tiles
                came_from[nxt] = tile
                heapq.heappush(frontier, (new_score, tie_break(method, nxt), nxt))
    return {"method": method, "path": path, "cost": cost[goal] if path else float("inf"),
            "order": order, "explored": len(order)}


def paper_map_route(costs, start, goal):
    """The "no GPS" route: fewest tiles, whatever they cost. Returns (path, real cost).

    It is the BFS route, so the same day always gives the same route. On this map
    the cheapest route is often one of the fewest-tile routes too, so how much worse
    the paper map is depends on which of them BFS picks: see `tie_break`.
    If there is no way through, returns (None, infinity).
    """
    result = search(costs, start, goal, "bfs")
    return result["path"], result["cost"]


def compare(costs, start, goal):
    """All four methods on the same trip, in the order of METHODS. For the stats panel."""
    return [search(costs, start, goal, method) for method in METHODS]


# ---------------------------------------------------------------- watching a search

# Explored tiles are coloured by WHEN they were expanded: cool colours first, warm colours last.
RAMP = [(70, 110, 230), (60, 190, 230), (126, 214, 184), (246, 204, 84), (244, 150, 60), (236, 80, 80)]
FLOOD_ALPHA = 150                   # how see-through an explored tile is (0 = invisible, 255 = solid)
PATH_TILES_PER_SECOND = 60          # how quickly the final route is drawn once the goal is reached
TOWN_VIEW = pygame.Rect(0, 0, VIEW_W, VIEW_H)

_squares = {}                       # translucent squares, made once per (colour, size)


def ramp_colour(share):
    """The colour for a tile expanded `share` of the way through the search (0 = first, 1 = last)."""
    return RAMP[min(len(RAMP) - 1, int(share * len(RAMP)))]


def _square(colour, size, alpha):
    """A see-through square with a dark edge, so it reads on grass, roads and roofs alike."""
    key = (colour, size, alpha)
    if key not in _squares:
        image = pygame.Surface((size, size), pygame.SRCALPHA)
        image.fill((*INK, min(255, alpha + 60)))
        edge = max(1, size // 16)
        image.fill((*colour, alpha), (edge, edge, size - 2 * edge, size - 2 * edge))
        _squares[key] = image
    return _squares[key]


def draw_path(screen, to_screen, path, colour=WHITE, tile_px=64):
    """A bold line along a route: a dark band with a bright stripe down the middle."""
    if not path:
        return
    old_clip = screen.get_clip()
    screen.set_clip(TOWN_VIEW.clip(old_clip))
    points = [to_screen(row, col) for row, col in path]
    for wide, shade in ((tile_px // 4 + 8, INK), (tile_px // 4, colour)):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            # Tiles are side by side, so every piece of the line is a plain rectangle.
            piece = pygame.Rect(min(x0, x1) - wide // 2, min(y0, y1) - wide // 2,
                                abs(x1 - x0) + wide, abs(y1 - y0) + wide)
            if piece.colliderect(TOWN_VIEW):
                pygame.draw.rect(screen, shade, piece)
    # A marker on the last tile reached.
    x, y = points[-1]
    half = tile_px // 4
    pygame.draw.rect(screen, INK, (x - half - 4, y - half - 4, 2 * half + 8, 2 * half + 8))
    pygame.draw.rect(screen, colour, (x - half, y - half, 2 * half, 2 * half))
    screen.set_clip(old_clip)


class SearchAnimation:
    """Plays a search back: the explored tiles appear in order, then the route.

        animation = SearchAnimation(search(costs, start, goal, "astar"))
        animation.update(seconds)            every frame
        animation.draw(screen, to_screen)    on top of the town
        animation.finished                   True once the flood and the route are fully shown
    """

    def __init__(self, result, tiles_per_second=220):
        self.result = result
        self.order = result["order"]
        self.path = result["path"] or []
        self.tiles_per_second = tiles_per_second
        self.seconds = 0.0

    def restart(self):
        self.seconds = 0.0

    def update(self, seconds):
        self.seconds += seconds

    @property
    def tiles_shown(self):
        """How many explored tiles are on screen so far."""
        return min(len(self.order), int(self.seconds * self.tiles_per_second))

    @property
    def path_shown(self):
        """How many tiles of the final route are drawn so far (none until the flood is complete)."""
        flood_seconds = len(self.order) / self.tiles_per_second
        if self.seconds < flood_seconds:
            return 0
        return min(len(self.path), int((self.seconds - flood_seconds) * PATH_TILES_PER_SECOND) + 1)

    @property
    def finished(self):
        return self.tiles_shown >= len(self.order) and self.path_shown >= len(self.path)

    def edge_size(self):
        """How many of the newest tiles are drawn bright, as the moving edge of the search."""
        return max(4, self.tiles_per_second // 18)

    def draw(self, screen, to_screen, tile_px=64, path_colour=WHITE):
        """Draw the flood and the route over the town. to_screen(row, col) -> centre of that tile."""
        old_clip = screen.get_clip()
        screen.set_clip(TOWN_VIEW.clip(old_clip))
        shown = self.tiles_shown
        size = tile_px - 2 * (tile_px // 10)                   # a little smaller than the tile, so the map shows between
        newest = shown - self.edge_size() if shown < len(self.order) else shown
        for i in range(shown):
            x, y = to_screen(*self.order[i])
            if not TOWN_VIEW.inflate(tile_px, tile_px).collidepoint(x, y):
                continue                                       # off the edge of the town view
            if i >= newest:
                image = _square(WHITE, size, 230)              # the edge of the search, still moving
            else:
                image = _square(ramp_colour(i / len(self.order)), size, FLOOD_ALPHA)
            screen.blit(image, (x - size // 2, y - size // 2))
        screen.set_clip(old_clip)
        if self.path_shown:
            draw_path(screen, to_screen, self.path[:self.path_shown], path_colour, tile_px)

    def draw_minimap(self, screen, origin, px_per_tile=5, path_colour=WHITE):
        """The same flood on the minimap. origin is the top-left pixel of the minimap's map area."""
        x0, y0 = origin
        shown = self.tiles_shown
        newest = shown - self.edge_size() if shown < len(self.order) else shown
        for i in range(shown):
            row, col = self.order[i]
            colour = WHITE if i >= newest else ramp_colour(i / len(self.order))
            pygame.draw.rect(screen, colour, (x0 + col * px_per_tile, y0 + row * px_per_tile, px_per_tile, px_per_tile))
        route = self.path[:self.path_shown]
        for shade, grow in ((INK, 1), (path_colour, 0)):       # a dark rim first, then the bright route
            for row, col in route:
                pygame.draw.rect(screen, shade, (x0 + col * px_per_tile - grow, y0 + row * px_per_tile - grow,
                                                 px_per_tile + 2 * grow, px_per_tile + 2 * grow))


def draw_legend(screen, pos, width=200):
    """A small key for the flood colours: 'first' on the cool end, 'last' on the warm end."""
    x, y = pos
    left = write(screen, "looked at first", (x, y), "tiny", CREAM)
    right = write(screen, "last", (x + width, y), "tiny", CREAM, right=True)
    strip = pygame.Rect(left.right + 8, y + 1, right.left - left.right - 16, 11)
    pygame.draw.rect(screen, INK, strip)
    block = (strip.w - 4) // len(RAMP)
    for i, colour in enumerate(RAMP):
        pygame.draw.rect(screen, colour, (strip.x + 2 + i * block, strip.y + 2, block, strip.h - 4))


# ---------------------------------------------------------------- the stats panel

def dollars(cost):
    """A route cost as money, e.g. 22 -> '$13.20'."""
    return f"${cost * DRIVE_DOLLARS:.2f}"


def _tiles_phrase(mine, theirs, their_name):
    """'looked at 41% fewer tiles than Dijkstra', worked out from the two counts."""
    if mine == theirs:
        return f"looked at the same number of tiles as {their_name}"
    word = "fewer" if mine < theirs else "more"
    percent = round(100 * abs(mine - theirs) / theirs) if theirs else 0
    if percent == 0 or not theirs:
        return f"looked at {abs(mine - theirs)} {word} tiles than {their_name}"
    return f"looked at {percent}% {word} tiles than {their_name}"


def stats_sentence(results, highlight="astar"):
    """One plain sentence about the highlighted method that is true for these results."""
    by_method = {result["method"]: result for result in results}
    if highlight not in by_method:
        return ""
    mine = by_method[highlight]
    name = METHOD_NAMES[highlight]
    if mine["path"] is None:
        return f"{name} found no way through: the roads there are closed today."
    cheapest = min(result["cost"] for result in results)
    # A* is measured against Dijkstra; everything else is measured against A*.
    other_key = "dijkstra" if highlight == "astar" else "astar"
    other = by_method.get(other_key)
    if other is None or other["path"] is None:
        return f"{name} found a {dollars(mine['cost'])} route after looking at {mine['explored']} tiles."
    tiles = _tiles_phrase(mine["explored"], other["explored"], METHOD_NAMES[other_key])
    extra = mine["cost"] - cheapest
    if highlight == "astar":
        return f"A* found the cheapest route and {tiles}."
    if extra == 0:
        return f"{name} also found the cheapest route, and {tiles}."
    if highlight == "bfs":
        return f"BFS took the fewest tiles ({len(mine['path']) - 1}), but its route costs {dollars(extra)} more than the cheapest."
    return f"{name} {tiles}, but its route costs {dollars(extra)} more than the cheapest."


def draw_stats(screen, rect, results, highlight="astar"):
    """A compact panel comparing the methods: route cost, tiles explored (as a bar), and one sentence.

    rect is about 320 x 150. results is what compare() returns.
    """
    rect = box(screen, rect)
    x, y, right = rect.x + 10, rect.y + 8, rect.right - 10
    cost_right = x + 122                      # route costs line up on this edge
    bar_left, bar_right = cost_right + 10, right - 36
    write(screen, "route", (cost_right, y), "tiny", DIM, right=True)
    write(screen, "tiles looked at", (bar_left, y), "tiny", DIM)
    y += 15
    most = max([result["explored"] for result in results] + [1])
    for result in results:
        chosen = result["method"] == highlight
        colour = PINK if chosen else CREAM
        write(screen, METHOD_NAMES[result["method"]], (x, y), "small", colour)
        write(screen, dollars(result["cost"]) if result["path"] else "no way", (cost_right, y), "small", colour, right=True)
        bar(screen, (bar_left, y + 2, bar_right - bar_left, 12), result["explored"] / most, PINK if chosen else DIM)
        write(screen, result["explored"], (right, y + 1), "tiny", colour, right=True)
        y += 18
    write_wrapped(screen, stats_sentence(results, highlight), (x, y + 3), "tiny", CREAM, rect.w - 20, line_gap=2)
    return rect


# ---------------------------------------------------------------- the day's story

HIGHWAY_ROWS = {8: "I-85", 15: "the Durham Freeway", 25: "I-40"}     # the three east-west highways on the map
OTHER_HIGHWAY = "the west highway"                                   # the one north-south stretch


def _tile_counts(path, costs=None):
    """How many tiles of each kind a route drives into: highways by name, plus streets, neighbourhood, woods, traffic."""
    counts = {}
    for row, col in path[1:]:
        ch = town.MAP[row][col]
        normal = town.SPOT_TILE_COST if ch in town.PLACES else town.TILE_COST[ch]
        if costs is not None and costs.get((row, col), normal) > normal:
            kind = "traffic"                                         # game-day jam around the ballpark
        elif ch == "=":
            kind = HIGHWAY_ROWS.get(row, OTHER_HIGHWAY)
        else:
            kind = {"-": "street", ".": "neighbourhood", "T": "woods"}.get(ch, "street")
        counts[kind] = counts.get(kind, 0) + 1
    return counts


def route_story(astar_result, paper_result, costs=None, dollars_per_cost=DRIVE_DOLLARS):
    """One true sentence for the day's result screen about what A* was worth today.

    Both arguments are search() results (paper_result is the "bfs" one). Pass the
    day's costs as well if you want game-day traffic to be mentioned by name.
    Money is rounded to whole dollars the same way Week.drive_cost does it.
    """
    if astar_result["path"] is None or paper_result["path"] is None:
        return "There was no way through to that spot today."
    astar_bill = round(astar_result["cost"] * dollars_per_cost)
    paper_bill = round(paper_result["cost"] * dollars_per_cost)
    saved = paper_bill - astar_bill
    if astar_result["cost"] == paper_result["cost"]:
        return f"A* and the paper map cost the same today (${astar_bill}): the short way was also the cheap way."
    if saved <= 0:
        return f"A* found a slightly cheaper route than the paper map, but not by enough to change the ${astar_bill} bill."

    mine = _tile_counts(astar_result["path"], costs)
    theirs = _tile_counts(paper_result["path"], costs)
    # What A* did: the highway it drove much more of than the paper map did.
    highways = list(HIGHWAY_ROWS.values()) + [OTHER_HIGHWAY]
    gain = {name: mine.get(name, 0) - theirs.get(name, 0) for name in highways}
    highway = max(highways, key=lambda name: gain[name])
    if gain[highway] >= 2:
        did = f"by taking {highway}"
    elif mine.get("street", 0) > theirs.get("street", 0):
        did = "by keeping to the streets"
    else:
        did = "by picking cheaper roads"
    # What the paper map did wrong: the slow kind of tile it drove more of than A* did.
    slow = {"traffic": "sitting in ballpark traffic", "woods": "cutting through the woods",
            "neighbourhood": "cutting through the neighbourhood"}
    excess = {kind: theirs.get(kind, 0) - mine.get(kind, 0) for kind in slow}
    worst = max(slow, key=lambda kind: excess[kind])
    instead = f" instead of {slow[worst]}" if excess[worst] > 0 else ""
    return f"A* saved ${saved} today {did}{instead}."
