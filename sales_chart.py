"""The chart that shows how a day's high turns into ice cream sales.

The rule itself is in icecream.py (expected_demand): the people at a spot,
times how much they want ice cream at that temperature. This file only draws
it, so the player can see the rule and bet against it:

  the line        scoops this spot would buy at each temperature
  the pink mark   the forecast for today
  the band        the forecast give or take its usual miss
  the dashed line how many scoops you have loaded (click the chart to move it)

Where the dashed line crosses the spot's line is the temperature at which you
sell out. Cooler than that and scoops melt. Hotter and people leave empty-handed.

Nothing here changes the rules. It reads the same numbers the game plays with.
"""

import pygame

import icecream
import lab_forecast
from lab_forecast import mix
from uikit import ART, INK, PINK, MINT, CREAM, BOX, DIM, RED, ORANGE, BLUE, box, write, write_wrapped, font

SPOT_COLOUR = {name: tuple(colour) for name, colour in ART["place_colour"].items()}
HALF_SPAN = 15          # the chart shows the forecast plus and minus this many degrees
SIZE = (330, 240)       # the size the chart is made for


def usual_miss(source):
    """How many degrees a forecast source is off by on an average day, one day ahead."""
    return lab_forecast.typical_error(source, 1)


def sales_range(week, spot, forecast, miss):
    """(low, expected, high) scoops for a spot today: the forecast minus, at, and plus its usual miss."""
    return (week.expected(spot, forecast - miss), week.expected(spot, forecast), week.expected(spot, forecast + miss))


def range_text(week, spot, forecast, miss):
    """"118-140" for the panel, or just "129" when the forecast is never wrong."""
    low, _, high = sales_range(week, spot, forecast, miss)
    return f"{low:.0f}" if round(low) == round(high) else f"{low:.0f}-{high:.0f}"


def weather_words(spot):
    share = icecream.SPOTS[spot]["weather"]
    if share >= 0.9:
        return "They live by the weather."
    if share >= 0.4:
        return "Heat matters here."
    return "Weather barely matters."


def sell_out_temp(demand_at, load):
    """The lowest high (to half a degree) at which `load` scoops all sell, or None if they never would."""
    for half_degrees in range(0, 2 * 130):
        if demand_at(half_degrees / 2) >= load:
            return half_degrees / 2
    return None


def advice(demand_at, load, forecast, miss):
    """One sentence about the load. It only claims what the line says: luck and the rival come on top."""
    if load <= 0:
        return "Nothing loaded. Click the chart at the height you want to load, or use the arrows."
    low, high = demand_at(forecast - miss), demand_at(forecast + miss)
    span = f"{low:.0f}" if round(low) == round(high) else f"{low:.0f}-{high:.0f}"
    breaks = sell_out_temp(demand_at, load)
    if breaks is None:
        return f"{load} is more than this spot buys today at any temperature. Some will melt."
    if load <= low:
        return f"Cautious: the forecast range is {span}, so {load} should mostly sell and you may run out."
    if load > high:
        return f"A big load: above the forecast range of {span}. It needs {breaks:.0f}° or good luck."
    return f"Inside the forecast range of {span}. On the line, {load} sell out at {breaks:.0f}°."


def caveat(game):
    """What the line leaves out, in a few words."""
    return "±15% luck on top." + (" Half if the rival comes too." if game.has_rival else "")


def _dashed(screen, colour, y, x0, x1, dash=6, gap=4):
    x = x0
    while x < x1:
        pygame.draw.line(screen, colour, (x, y), (min(x + dash, x1), y), 2)
        x += dash + gap


class _Plot:
    """The axes: which temperature and how many scoops each pixel stands for."""

    def __init__(self, rect, low_temp, high_temp, top_scoops):
        self.rect = pygame.Rect(rect)
        self.low, self.high, self.top = low_temp, high_temp, max(1.0, top_scoops)

    def x(self, temp):
        return self.rect.x + round((temp - self.low) / (self.high - self.low) * (self.rect.w - 1))

    def y(self, scoops):
        return self.rect.bottom - 1 - round(max(0.0, min(self.top, scoops)) / self.top * (self.rect.h - 1))

    def scoops(self, y):
        share = (self.rect.bottom - 1 - y) / max(1, self.rect.h - 1)
        return max(0.0, min(1.0, share)) * self.top

    def temp(self, x):
        share = (x - self.rect.x) / max(1, self.rect.w - 1)
        return self.low + max(0.0, min(1.0, share)) * (self.high - self.low)

    def frame(self, screen):
        pygame.draw.rect(screen, INK, self.rect.inflate(6, 6))
        pygame.draw.rect(screen, mix(INK, BOX, 0.45), self.rect)
        for scoops in (0, self.top / 2, self.top):
            write(screen, f"{scoops:.0f}", (self.rect.x - 7, self.y(scoops) - 6), "tiny", DIM, right=True)

    def line(self, screen, demand_at, colour, width):
        points = [(self.x(t), self.y(demand_at(t))) for t in range(int(self.low), int(self.high) + 1)]
        pygame.draw.lines(screen, colour, False, points, width)

    def band(self, screen, forecast, miss):
        left, right = self.x(max(self.low, forecast - miss)), self.x(min(self.high, forecast + miss))
        pygame.draw.rect(screen, mix(INK, PINK, 0.3), (left, self.rect.y, max(1, right - left), self.rect.h))

    def mark(self, screen, temp, colour):
        pygame.draw.rect(screen, colour, (self.x(temp) - 1, self.rect.y, 3, self.rect.h))

    def tick(self, screen, temp, label, colour):
        x = max(self.rect.x + 14, min(self.rect.right - 14, self.x(temp)))
        write(screen, label, (x, self.rect.bottom + 11), "tiny", colour, centre=True)


def _layout(screen, rect, title, subtitle):
    """The box, its two heading lines, and the rect left for the plot."""
    rect = box(screen, rect)
    write(screen, title, (rect.x + 10, rect.y + 8), "tiny", MINT)
    write(screen, subtitle, (rect.x + 10, rect.y + 23), "tiny", DIM)
    return pygame.Rect(rect.x + 38, rect.y + 44, rect.w - 52, rect.h - 44 - 76)


def draw_plan(screen, rect, game):
    """While planning or driving: the picked spot's line, the forecast, its usual miss, and your load.

    Sets game.chart to the plot, so a click on it can be turned into a load (see clicked_load).
    """
    week, spot, load = game.week, game.spot, game.scoops
    source = game.mods["forecast"] if game.turn == "you" else "model"
    forecast, miss = game.forecast_for()[0], usual_miss(source)
    people = icecream.crowd(spot, week.today)[0]
    quiet = spot in week.sold_yesterday
    crowd_text = f"Crowd of {people * (1 - icecream.REPEAT_DROP):.0f} (a truck came yesterday)." if quiet else f"Crowd of {people} today."
    area = _layout(screen, rect, f"HEAT INTO SALES: {spot.upper()}", f"{crowd_text} {'' if quiet else weather_words(spot)}".strip())

    low, high = forecast - HALF_SPAN, forecast + HALF_SPAN
    top = max(max(week.expected(name, high) for name in icecream.SPOT_NAMES), load) * 1.12
    plot = _Plot(area, low, high, max(60, top))
    plot.frame(screen)
    plot.band(screen, forecast, miss)
    for name in icecream.SPOT_NAMES:                      # the other spots, faint, so the slopes can be compared
        if name != spot:
            plot.line(screen, lambda t, name=name: week.expected(name, t), mix(SPOT_COLOUR[name], BOX, 0.62), 1)
    demand_at = lambda t: week.expected(spot, t)
    plot.mark(screen, forecast, PINK)
    plot.line(screen, demand_at, SPOT_COLOUR[spot], 3)
    if load > 0:
        y = plot.y(load)
        _dashed(screen, CREAM, y, area.x, area.right)
        breaks = sell_out_temp(demand_at, load)
        if breaks is not None and low <= breaks <= high:
            pygame.draw.rect(screen, INK, (plot.x(breaks) - 5, y - 5, 10, 10))
            pygame.draw.rect(screen, CREAM, (plot.x(breaks) - 3, y - 3, 6, 6))
        write(screen, f"you: {load}", (area.right - 4, y - 14 if y > area.y + 16 else y + 4), "tiny", CREAM, right=True)

    plot.tick(screen, low, f"{low:.0f}°", DIM)
    plot.tick(screen, forecast, ("ML forecast" if source == "model" else "forecast") + f" {forecast:.0f}°" + (f" ±{miss:.0f}" if miss >= 0.5 else ""), PINK)
    plot.tick(screen, high, f"{high:.0f}°", DIM)
    write_wrapped(screen, advice(demand_at, load, forecast, miss), (rect.x + 10, rect.bottom - 54), "tiny", CREAM,
                  rect.w - 20, line_gap=1)
    write(screen, caveat(game), (rect.x + 10, rect.bottom - 22), "tiny", DIM)
    game.chart = plot
    return plot


def clicked_load(game, pos):
    """The number of scoops at the height of a click on the planning chart, to the nearest 10."""
    return round(game.chart.scoops(pos[1]) / 10) * 10


def draw_result(screen, rect, game):
    """After the day: the same line, with the real high marked and what it did to your load."""
    r = game.result
    spot, load, real, forecast = r["spot"], r["loaded"], r["actual_high"], game.day_forecast
    miss = usual_miss(game.mods["forecast"])
    repeat = 1 - icecream.REPEAT_DROP if r["repeat"] else 1
    demand_at = lambda t: icecream.expected_demand(spot, r["date"], t) * repeat
    off = real - forecast
    words = "right on the forecast" if abs(off) < 0.5 else f"{abs(off):.0f}° {'hotter' if off > 0 else 'cooler'} than forecast"
    area = _layout(screen, rect, f"WHAT THE HEAT DID: {spot.upper()}", f"Real high {real:.0f}°, {words}.")

    half = max(HALF_SPAN, abs(off) + 5)
    low, high = forecast - half, forecast + half
    plot = _Plot(area, low, high, max(60, demand_at(high), load, r["demand"]) * 1.12)
    plot.frame(screen)
    plot.band(screen, forecast, miss)
    plot.mark(screen, forecast, PINK)
    plot.line(screen, demand_at, SPOT_COLOUR[spot], 3)
    x, y_load, y_came = plot.x(real), plot.y(load), plot.y(r["demand"])
    pygame.draw.rect(screen, CREAM, (x - 1, area.y, 3, area.h))
    _dashed(screen, CREAM, y_load, area.x, area.right)
    if r["melted"] or r["missed"]:                       # the gap between what you loaded and who came
        colour = RED if r["melted"] else ORANGE
        pygame.draw.rect(screen, colour, (x - 4, min(y_load, y_came), 9, max(3, abs(y_load - y_came))))
    pygame.draw.rect(screen, INK, (x - 6, y_came - 6, 12, 12))
    pygame.draw.rect(screen, BLUE if r["shared"] else MINT, (x - 4, y_came - 4, 8, 8))

    plot.tick(screen, forecast, f"forecast {forecast:.0f}°", PINK)
    if abs(plot.x(real) - plot.x(forecast)) > 74:        # only label the real high when it won't sit on the forecast's label
        plot.tick(screen, real, f"real {real:.0f}°", CREAM)
    if r["shared"]:
        text = f"Both trucks parked here and split the line: {r['demand']} scoops were wanted from you, and you had loaded {load}."
    elif r["melted"]:
        text = f"{r['demand']} scoops were wanted and you had loaded {load}, so {r['melted']} melted."
    elif r["missed"]:
        text = f"{r['demand']} scoops were wanted and you had loaded {load}, so {r['missed']} scoops of sales were missed."
    else:
        text = f"{r['demand']} scoops were wanted and you had loaded exactly {load}. Nothing melted, nobody missed out."
    write_wrapped(screen, text, (rect.x + 10, rect.bottom - 54), "tiny", CREAM, rect.w - 20, line_gap=1)
    write(screen, "The dot sits off the line by luck (±15%).", (rect.x + 10, rect.bottom - 22), "tiny", DIM)
    return plot
