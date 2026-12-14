"""Makes the weather forecast, and how good it is, something the player can see.

The game has four forecast sources. In career mode you start with the worst
and buy better ones:

    normal    "Grandpa's almanac"      the average high for that date
    same      "Look out the window"    tomorrow will be like today
    model     "My ML model"            my Project 2 gradient-boosting model
    perfect   "Satellite"              the real temperature (cheating, on purpose)

This file has two halves.

NUMBERS
    typical_error      how far off a source usually is, 1 to 7 days ahead
    week_forecasts     this morning's forecast with that error attached
    week_report        after a week: what each source said and what happened
    value_of_forecast  the week's profit if a simple planner had used each source
    headline           one honest sentence built from the two above

DRAWINGS (each one is given a rectangle and fills it)
    draw_week_strip      the row of seven day boxes in the right panel
    draw_forecast_chart  a small line chart with a band that widens with lead
    draw_report_card     the end-of-week comparison of the four sources
    draw_miss            a tiny gauge: forecast marker, real marker, gap between

Two ideas worth knowing before reading the code:

  * A forecast is "made" the evening before. So this morning's number for
    today is a 1-day-ahead forecast, tomorrow's is 2 days ahead, and so on.
    The further ahead, the bigger the usual miss.

  * The "typical error" is measured only on days before 2025, so it is
    something the player could honestly know in advance. It is never worked
    out from the week being played.
"""

from datetime import date, timedelta

import pygame

import icecream
from uikit import *

SOURCE_NAMES = {"normal": "Grandpa's almanac", "same": "Look out the window",
                "model": "My ML model", "perfect": "Satellite"}
SOURCES = ["normal", "same", "model", "perfect"]          # worst to best, the order you buy them in
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

KNOWN_BEFORE = date(2025, 1, 1)     # typical errors only use days before this
SMALL_MISS = 3.0                    # up to this many degrees off: green
MEDIUM_MISS = 7.0                   # up to this: orange. Anything more: red
ABOUT_THE_SAME = 5.0                # profit differences under $5 are called "about the same"

# How each source is named in the middle of a sentence.
_YOUR = {"normal": "Your almanac", "same": "Your window forecast",
         "model": "Your ML model", "perfect": "Your satellite forecast"}
_THE = {"normal": "Grandpa's almanac", "same": "The window forecast",
        "model": "The ML model", "perfect": "The satellite"}

_typical = {}       # {(source, days_ahead): average error}, filled the first time it is needed
_value_cache = {}   # {(monday, seed, mods): {source: profit}}, so drawing every frame costs nothing


# ======================================================================
# NUMBERS
# ======================================================================
def _known(source):
    """An unknown source name quietly becomes the almanac instead of crashing."""
    return source if source in SOURCE_NAMES else "normal"


def _fill_typical():
    """Work out the average error of every source at every lead, once."""
    for source in ("normal", "same", "model"):
        for lead in range(1, 8):
            misses = []
            for made, row in icecream.WEATHER.items():
                target = made + timedelta(days=lead)        # the day this forecast is about
                key = f"{source}_d{lead}"
                if target < KNOWN_BEFORE and target in icecream.WEATHER and key in row:
                    misses.append(abs(row[key] - icecream.WEATHER[target]["actual"]))
            _typical[(source, lead)] = sum(misses) / len(misses) if misses else 0.0


def typical_error(source, days_ahead):
    """Average absolute error in deg F of a source, `days_ahead` (1..7) days out.

    Measured on days before 2025 only. The satellite ("perfect") is always 0.
    """
    source = _known(source)
    if source == "perfect":
        return 0.0
    if not _typical:
        _fill_typical()
    return _typical[(source, max(1, min(7, int(days_ahead))))]


def _forecast_made_for(day, source, days_ahead=1):
    """What `source` said about `day`, when asked `days_ahead` days before it."""
    source = _known(source)
    if source == "perfect":
        return icecream.WEATHER[day]["actual"]
    return icecream.WEATHER[day - timedelta(days=days_ahead)][f"{source}_d{days_ahead}"]


def _forecast_from(monday, played, source):
    """The forecast on the morning after `played` days: one temperature per day left.

    Index 0 is today (1 day ahead, because it was made last night).
    """
    today = monday + timedelta(days=played)
    return [_forecast_made_for(today + timedelta(days=k), source, k + 1) for k in range(7 - played)]


def week_forecasts(week, source):
    """This morning's forecast for today and the days left in the week.

    Returns a list of {"day": "Mon".., "temp": float, "band": typical error,
    "kind": "today" or "ahead"}. Empty once the week is over.
    """
    if week.is_over():
        return []
    source = _known(source)
    out = []
    for k, temp in enumerate(week.forecast(source)):
        out.append({"day": DAY_NAMES[week.day_number + k], "temp": temp,
                    "band": typical_error(source, k + 1),
                    "kind": "today" if k == 0 else "ahead"})
    return out


def week_report(monday):
    """After a week: how each source did, judged on its day-ahead forecasts.

    Returns {source: {"name", "forecast" (7 temps, each made the evening
    before), "actual" (7 real highs), "miss" (7 absolute errors),
    "mean_error", "worst_day" ("Fri"), "worst_miss" (degrees),
    "worst_forecast", "worst_actual"}}.
    """
    days = [monday + timedelta(days=d) for d in range(7)]
    actual = [icecream.WEATHER[day]["actual"] for day in days]
    report = {}
    for source in SOURCES:
        forecast = [_forecast_made_for(day, source) for day in days]
        miss = [abs(f - a) for f, a in zip(forecast, actual)]
        worst = miss.index(max(miss))
        report[source] = {"name": SOURCE_NAMES[source], "forecast": forecast, "actual": actual, "miss": miss,
                          "mean_error": sum(miss) / 7, "worst_day": DAY_NAMES[worst], "worst_miss": miss[worst],
                          "worst_forecast": forecast[worst], "worst_actual": actual[worst]}
    return report


def value_of_forecast(monday, seed, mods=None):
    """{source: weekly profit} if the simple planner had run this week with each source.

    One truck, no rival, and the same seed for every source, so the luck in
    each day's sales is identical and only the forecast differs. This is NOT
    what the player earned: it is a fair like-for-like comparison of forecasts.
    """
    key = (monday, seed, tuple(sorted((mods or {}).items())))
    if seed is not None and key in _value_cache:
        return dict(_value_cache[key])
    profits = {}
    for source in SOURCES:
        week = icecream.Week(monday, seed)
        while not week.is_over():
            spot, scoops = icecream.best_plan(week, source)
            week.play(spot, scoops, mods=mods)
        profits[source] = week.profit
    if seed is not None:
        _value_cache[key] = dict(profits)
    return profits


def headline(monday, seed, current_source, compare_to=None, mods=None):
    """One truthful sentence or two for the week-end screen.

    Says how far off the player's forecast was this week, then what the simple
    planner would have earned with another source. By default the other source
    is the ML model (or the satellite if you already own the model). If the
    better forecast would NOT have earned more this week, it says so: my
    experiments found the effect is small and sometimes absent.
    """
    current = _known(current_source)
    if compare_to is None or _known(compare_to) == current:
        compare_to = {"normal": "model", "same": "model", "model": "perfect", "perfect": "normal"}[current]
    other = _known(compare_to)

    report = week_report(monday)
    profits = value_of_forecast(monday, seed, mods)
    if current == "perfect":
        first = "Your satellite forecast was exact this week."
    else:
        first = f"{_YOUR[current]} was off by {report[current]['mean_error']:.1f} degrees on average this week."

    gain = profits[other] - profits[current]              # positive: the other source earns more
    other_is_better = SOURCES.index(other) > SOURCES.index(current)
    if abs(gain) < ABOUT_THE_SAME:
        second = f"{_THE[other]} would have earned about the same: this week the forecast made little difference."
    elif gain > 0 and other_is_better:
        second = f"{_THE[other]} would have earned about ${gain:,.0f} more."
    elif gain < 0 and other_is_better:
        second = (f"{_THE[other]} would have earned about ${-gain:,.0f} LESS this week: "
                  "a better forecast does not always pay.")
    elif gain < 0:
        second = f"{_THE[other]} would have earned about ${-gain:,.0f} less."
    else:
        second = (f"{_THE[other]} would have earned about ${gain:,.0f} MORE this week: "
                  "a better forecast does not always pay.")
    return first + " " + second


# ======================================================================
# DRAWINGS
# ======================================================================
def mix(colour_a, colour_b, share):
    """A flat colour between two colours: share 0 gives a, share 1 gives b."""
    return tuple(round(a + (b - a) * share) for a, b in zip(colour_a, colour_b))


def miss_colour(degrees):
    """Green for a small miss, orange for a medium one, red for a big one."""
    degrees = abs(degrees)
    return MINT if degrees <= SMALL_MISS else ORANGE if degrees <= MEDIUM_MISS else RED


def _band_text(band):
    return f"+/-{band:.0f}"


def draw_week_strip(screen, rect, week, source, played, selected_day=None):
    """The row of seven day boxes (made for about 308 x 78).

    Days already played show the REAL high, with a coloured square and the
    number of degrees the morning's forecast missed by. Today and later show
    the forecast with its usual miss ("+/-6") underneath, fainter the further
    ahead. Today's box has a pink edge; `selected_day` (0..6) gets a yellow one.
    `played` is how many days have been played, so in the result panel pass
    the count that includes the day just finished.
    """
    rect = pygame.Rect(rect)
    source = _known(source)
    played = max(0, min(7, int(played)))
    ahead = _forecast_from(week.monday, played, source)
    cell_w = rect.w // 7
    cell_h = rect.h - 18                                   # the bottom 18 px hold the legend line
    for d in range(7):
        cell = pygame.Rect(rect.x + d * cell_w, rect.y, cell_w - 3, cell_h)
        edge = PINK if d == played else YELLOW if d == selected_day else INK
        box(screen, cell, BOX, edge, 3)
        day = week.monday + timedelta(days=d)
        if d < played:
            real = icecream.WEATHER[day]["actual"]
            miss = abs(_forecast_made_for(day, source) - real)
            write(screen, DAY_NAMES[d], (cell.centerx, cell.y + 12), "tiny", DIM, centre=True)
            write(screen, f"{real:.0f}°", (cell.centerx + 2, cell.centery), "mid", CREAM, centre=True)
            # the mark: a small square in the miss colour, then how many degrees off
            number = font("tiny").render(f"{miss:.0f}", False, miss_colour(miss))
            left = cell.centerx - (8 + 3 + number.get_width()) // 2
            pygame.draw.rect(screen, miss_colour(miss), (left, cell.bottom - 17, 8, 8))
            screen.blit(number, (left + 11, cell.bottom - 13 - number.get_height() // 2))
        else:
            lead = d - played                              # 0 = today
            fade = min(0.7, lead * 0.14)                   # further ahead = closer to the box colour
            colour = mix(CREAM, BOX, fade)
            write(screen, DAY_NAMES[d], (cell.centerx, cell.y + 12), "tiny", PINK if lead == 0 else DIM, centre=True)
            write(screen, f"{ahead[lead]:.0f}°", (cell.centerx + 2, cell.centery), "mid", colour, centre=True)
            write(screen, _band_text(typical_error(source, lead + 1)), (cell.centerx, cell.bottom - 13),
                  "tiny", mix(YELLOW, BOX, fade), centre=True)
    who = {"normal": "almanac", "same": "yesterday's high", "model": "ML model", "perfect": "satellite"}.get(source, "forecast")
    legend = "real highs + degrees the forecast missed" if played >= 7 else f"{who} +/- its usual miss" if played == 0 \
        else f"past: real + miss   then: {who} +/-"
    write(screen, legend, (rect.x, rect.bottom - 14), "tiny", DIM)
    return rect


def draw_forecast_chart(screen, rect, week, source, played):
    """A small line chart for the AI Lab (made for about 308 x 150).

    Across: the 7 days. The line is the forecast; the shaded band is the
    forecast plus and minus its typical error, so it gets wider the further
    ahead you look. Days already played also get a dot for the real high.
    For past days the line shows what that morning's forecast said.
    """
    rect = box(screen, rect, BOX)
    source = _known(source)
    played = max(0, min(7, int(played)))
    days = [week.monday + timedelta(days=d) for d in range(7)]
    ahead = _forecast_from(week.monday, played, source)
    line, band, real = [], [], []
    for d in range(7):
        if d < played:
            line.append(_forecast_made_for(days[d], source))
            band.append(typical_error(source, 1))
            real.append(icecream.WEATHER[days[d]]["actual"])
        else:
            line.append(ahead[d - played])
            band.append(typical_error(source, d - played + 1))

    # The temperature range to show, rounded out to whole tens.
    low = min([t - b for t, b in zip(line, band)] + real)
    high = max([t + b for t, b in zip(line, band)] + real)
    low, high = int(low // 10) * 10, int(-(-high // 10)) * 10
    if high - low < 20:
        high += 10

    plot = pygame.Rect(rect.x + 36, rect.y + 32, rect.w - 46, rect.h - 54)

    def x_of(d):
        return plot.x + round((d + 0.5) * plot.w / 7)

    def y_of(temp):
        return plot.bottom - round((temp - low) / (high - low) * plot.h)

    # today's column, grid lines and the degree labels
    if played < 7:
        pygame.draw.rect(screen, mix(BOX, CREAM, 0.10), (plot.x + round(played * plot.w / 7), plot.y, plot.w // 7, plot.h))
    step = 10 if high - low <= 40 else 20
    for temp in range(low, high + 1, step):
        pygame.draw.rect(screen, mix(BOX, DIM, 0.35), (plot.x, y_of(temp), plot.w, 1))
        write(screen, f"{temp}°", (plot.x - 5, y_of(temp) - 7), "tiny", DIM, right=True)
    for d in range(7):
        write(screen, DAY_NAMES[d], (x_of(d), plot.bottom + 10), "tiny", PINK if d == played else DIM, centre=True)

    # the band: along the top edge left to right, then back along the bottom edge
    band_colour = mix(BOX, PINK, 0.35)
    if max(band) >= 0.05:
        top = [(x_of(d), y_of(line[d] + band[d])) for d in range(7)]
        bottom = [(x_of(d), y_of(line[d] - band[d])) for d in range(6, -1, -1)]
        pygame.draw.polygon(screen, band_colour, top + bottom)
    points = [(x_of(d), y_of(line[d])) for d in range(7)]
    pygame.draw.lines(screen, PINK, False, points, 2)
    for point in points:
        pygame.draw.rect(screen, PINK, (point[0] - 2, point[1] - 2, 5, 5))
    for d, temp in enumerate(real):                        # real highs: cream squares with a dark edge
        pygame.draw.rect(screen, INK, (x_of(d) - 5, y_of(temp) - 5, 10, 10))
        pygame.draw.rect(screen, CREAM, (x_of(d) - 3, y_of(temp) - 3, 6, 6))

    # the key along the top: what the axis, line, band and dots mean
    y = rect.y + 8
    write(screen, "deg F", (rect.x + 8, y), "tiny", DIM)
    x = rect.right - 8
    x = write(screen, "real", (x, y), "tiny", CREAM, right=True).left - 12
    pygame.draw.rect(screen, INK, (x, y + 2, 10, 10))
    pygame.draw.rect(screen, CREAM, (x + 2, y + 4, 6, 6))
    x = write(screen, "usual miss", (x - 10, y), "tiny", CREAM, right=True).left - 14
    pygame.draw.rect(screen, band_colour, (x, y + 2, 10, 10))
    x = write(screen, "forecast", (x - 10, y), "tiny", CREAM, right=True).left - 14
    pygame.draw.rect(screen, PINK, (x, y + 6, 10, 3))
    return rect


def draw_report_card(screen, rect, monday, current_source, seed, compare_to=None, mods=None):
    """The end-of-week comparison of the four sources (made for about 560 x 220).

    One row per source: its name, its average day-ahead miss this week as a
    bar, and what the simple planner would have earned with it. The player's
    own source is marked YOU. The `headline` sentence goes underneath.
    """
    rect = box(screen, rect, BOX)
    current = _known(current_source)
    report = week_report(monday)
    profits = value_of_forecast(monday, seed, mods)

    name_x = rect.x + 54
    bar_x = rect.x + 214
    bar_w = max(60, rect.w - 214 - 170)
    longest = max(10.0, max(report[s]["mean_error"] for s in SOURCES))   # the bar is full at this many degrees

    y = rect.y + 10
    write(screen, "FORECAST", (name_x, y), "tiny", DIM)
    write(screen, "AVG MISS THIS WEEK", (bar_x, y), "tiny", DIM)
    write(screen, "PLANNER EARNS (THIS WEEK'S LUCK)", (rect.right - 12, y), "tiny", DIM, right=True)
    y += 18
    for source in SOURCES:
        row = pygame.Rect(rect.x + 8, y, rect.w - 16, 28)
        if source == current:
            box(screen, row, mix(BOX, PINK, 0.18), PINK, 2)
            box(screen, (row.x + 5, row.y + 5, 36, 18), PINK, INK, 2)
            write(screen, "YOU", (row.x + 23, row.y + 14), "tiny", INK, centre=True)
        error = report[source]["mean_error"]
        write(screen, SOURCE_NAMES[source], (name_x, row.y + 6), "small", CREAM if source == current else DIM)
        bar(screen, (bar_x, row.y + 7, bar_w, 14), error / longest, miss_colour(error))
        write(screen, "exact" if error < 0.05 else f"{error:.1f}°", (bar_x + bar_w + 8, row.y + 6), "small", CREAM)
        profit = profits[source]
        write(screen, f"${profit:,.0f}" if profit >= 0 else f"-${-profit:,.0f}", (rect.right - 14, row.y + 6),
              "small", MINT if profit >= 0 else RED, right=True)
        y += 31
    write_wrapped(screen, headline(monday, seed, current, compare_to, mods), (rect.x + 12, y + 6), "small", CREAM,
                  rect.w - 24)
    return rect


def draw_miss(screen, rect, forecast, actual):
    """A tiny gauge for the day's result panel (made for about 308 x 40).

    A strip of temperatures with a pink marker at the forecast, a cream
    marker at the real high, and the gap between them filled in the miss
    colour. The words above say the same thing in numbers.
    """
    rect = pygame.Rect(rect)
    miss = abs(actual - forecast)
    colour = miss_colour(miss)

    # the words: "forecast 90  real 78  (12 off)", each part in its marker's colour
    x = write(screen, f"forecast {forecast:.0f}°", (rect.x, rect.y), "small", PINK).right + 12
    x = write(screen, f"real {actual:.0f}°", (x, rect.y), "small", CREAM).right + 12
    write(screen, "(spot on)" if round(miss) == 0 else f"({miss:.0f} off)", (x, rect.y), "small", colour)

    # The strip always shows at least 30 degrees, centred on the two numbers,
    # so a 12-degree miss looks four times as wide as a 3-degree one.
    track = pygame.Rect(rect.x, rect.y + 22, rect.w, max(10, rect.h - 24))
    pygame.draw.rect(screen, INK, track)
    inner = track.inflate(-4, -4)
    pygame.draw.rect(screen, mix(INK, DIM, 0.25), inner)
    span = max(30.0, miss * 1.5)
    start = (forecast + actual) / 2 - span / 2

    def x_of(temp):
        return inner.x + round((temp - start) / span * (inner.w - 1))

    left, right = sorted((x_of(forecast), x_of(actual)))
    pygame.draw.rect(screen, colour, (left, inner.y + 3, right - left + 1, inner.h - 6))
    pygame.draw.rect(screen, PINK, (x_of(forecast) - 2, inner.y, 5, inner.h))
    pygame.draw.rect(screen, CREAM, (x_of(actual) - 2, inner.y, 5, inner.h))
    return rect
