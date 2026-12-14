"""The whole game around a week of play: title screen, modes, career, and the AI Lab overlays.

play.py knows how to play ONE week. This file decides which week, against
whom, with what kit, and what to show before and after:

    title -> career  -> week intro -> play the week -> week end -> shop -> next week ... -> season end
          -> quick week (pick a rival) -> play the week
          -> two players (hot-seat)    -> play the week
          -> AI Lab (pick a rival)     -> play the week with the algorithm overlays on

The AI Lab overlays (press L in any mode) show the three course ideas at work:
    A*                      the search flooding the map before the route appears
    machine learning        the forecast with how wrong it usually is, against what really happened
    reinforcement learning  the value the rival's network gives each spot
"""

import json
import random
from datetime import date
from types import SimpleNamespace

import pygame

import town
import uikit
from uikit import VIEW_W, VIEW_H, WINDOW, INK, PINK, MINT, CREAM, DIM, BLUE, YELLOW, RED, ORANGE
from icecream import SPOT_NAMES, DRIVE_DOLLARS, is_game_day
import play
import career as career_rules
import juice
import lab_astar
import lab_forecast
import lab_rival
import screens_career
import screens_menu

LAB_BOX = (330, 176)            # size of the overlay boxes drawn on the town view


class App:
    def __init__(self, screen):
        self.screen = screen
        self.view = play.View()
        self.view.own_strip = False     # the forecast lab draws the week's temperatures, with their usual error
        self.sounds = juice.Sounds()
        self.effects = juice.Effects()
        self.clock = pygame.time.Clock()
        self.running = True

        self.mode = None            # "career", "quick", "two", "lab"
        self.game = None            # the week being played, if any
        self.career = None
        self.page = None            # the screen showing instead of the game (title, shop, ...), if any
        self.pause = None           # the pause menu, when it is open
        self.lab = True             # are the AI Lab overlays on? They start on: press L to hide them
        self.toasts = []
        self.search = None          # the A* animation for the spot just picked
        self.search_results = None
        self.thoughts = None        # what the rival's network thinks this morning
        self.check = None           # after the day: what the network expected against what it made
        self.curve = False          # is the learning-curve overlay showing?
        self.week_note = ""         # one sentence about what the forecast was worth, for the week-end screen
        self.seen = None            # (day number, phase) last frame, to notice a new morning
        self.show_title()

    # ------------------------------------------------------------ moving between screens
    def show_title(self):
        self.game, self.mode, self.pause, self.search = None, None, None, None
        self.toasts, self.curve, self.career = [], False, None      # the career is reloaded from its save when continued
        self.view.title = "ICE CREAM TRUCK"
        self.effects.clear()
        self.page = screens_menu.TitleScreen(self.view.world, career_rules.Career.exists())

    def start_week(self, mode, monday=None, opponent=None, mods=None, two_player=False, seed=None):
        self.mode, self.page, self.pause, self.search, self.thoughts, self.seen = mode, None, None, None, None, None
        if mode == "lab":
            self.lab = True             # otherwise it stays how the player last left it
        self.curve = False
        self.effects.clear()
        seed = random.randrange(1_000_000) if seed is None else seed
        self.game = play.Game(monday, opponent=opponent, mods=mods, two_player=two_player, seed=seed)
        if mode == "career":
            self.view.title = f"WEEK {self.career.week_index + 1} v {self.game.rival_name.upper()}"
        elif opponent is not None:
            self.view.title = f"v {self.game.rival_name.upper()}"
        else:
            self.view.title = "ICE CREAM TRUCK"

    def start_career_week(self):
        if self.career.is_finished():
            self.page = screens_career.SeasonEndScreen(self.career, self.season_rank())
            return
        opponent = lab_rival.Opponent(self.career.opponent_key(), seed=self.career.week_index)
        self.page = screens_career.WeekIntroScreen(self.career, opponent.info)
        self.next_opponent = opponent

    def season_rank(self):
        """Where this season's score would land on the high-score table (1 = best), or None."""
        return career_rules.rank_for(self.career.score())

    def kept_achievements(self):
        """Achievement ids earned in seasons that are already finished."""
        try:
            return list(json.loads((career_rules.SAVE_DIR / "achievements.json").read_text()))
        except (OSError, ValueError):
            return []

    def keep_achievements(self, ids):
        earned = sorted(set(self.kept_achievements()) | set(ids))
        try:
            career_rules.SAVE_DIR.mkdir(exist_ok=True)
            (career_rules.SAVE_DIR / "achievements.json").write_text(json.dumps(earned))
        except OSError:
            pass                    # not being able to save a badge should never stop the game

    def toast_unlocked(self, ids):
        """Show a banner for each achievement id that was just earned."""
        for key in ids or []:
            info = career_rules.ACHIEVEMENTS.get(key)
            if info:
                self.toasts.append(screens_career.Toast("Achievement unlocked: " + info["name"], info["text"], YELLOW))
                self.sounds.play("achievement")

    # ------------------------------------------------------------ actions from menu screens
    def on_page_action(self, action):
        name = action[0] if isinstance(action, tuple) else action
        page = self.page
        self.sounds.play("select" if name not in ("back", "menu") else "back")

        if isinstance(page, screens_menu.TitleScreen):
            if name == "career_new":
                self.career = career_rules.Career.new()
                self.career.save()
                self.start_career_week()
            elif name == "career_continue":
                self.career = career_rules.Career.load() or career_rules.Career.new()
                if 0 < self.career.week_index < career_rules.SEASON_WEEKS:
                    self.page = screens_career.ShopScreen(self.career)
                else:
                    self.start_career_week()
            elif name in ("quick", "lab"):
                self.pending_mode = name
                self.page = screens_menu.OpponentSelect(lab_rival.roster_for_menu())
            elif name == "two_player":
                self.start_week("two", two_player=True)
            elif name == "scores":
                self.page = screens_menu.ScoresScreen(career_rules.load_scores())
            elif name == "achievements":
                saved = career_rules.Career.load()
                earned = set(self.kept_achievements()) | set(saved.achievements if saved else [])
                self.page = screens_career.AchievementsScreen(SimpleNamespace(achievements=sorted(earned)))
            elif name == "help":
                self.page = screens_menu.HelpScreen()
            elif name == "quit":
                self.running = False

        elif isinstance(page, screens_menu.OpponentSelect):
            if name == "opponent":
                mods = dict(play.FULL_KIT, radar=self.pending_mode == "lab")
                self.start_week(self.pending_mode, opponent=lab_rival.Opponent(action[1]), mods=mods)
            else:
                self.show_title()

        elif isinstance(page, screens_menu.PassScreen):
            self.page = None
            self.game.ready()

        elif isinstance(page, screens_career.WeekIntroScreen):
            if name == "start":
                self.start_week("career", monday=self.career.monday(), opponent=self.next_opponent,
                                mods=self.career.mods(), seed=self.career.week_index * 101 + 7)
            else:
                self.show_title()

        elif isinstance(page, screens_career.WeekEndScreen):
            if self.career.is_finished():           # nothing left to spend on after the last week
                self.start_career_week()
            else:
                self.page = screens_career.ShopScreen(self.career)

        elif isinstance(page, screens_career.ShopScreen):
            if name == "buy":
                bought = self.career.buy(action[1])
                self.sounds.play("buy" if bought else "error")
                if bought:
                    self.toast_unlocked(self.career.last_unlocked)
            elif name == "continue":
                self.start_career_week()

        elif isinstance(page, screens_career.SeasonEndScreen):
            if name == "save_score":
                career_rules.add_score(action[1], self.career.score(), self.career.total_stars())
                self.keep_achievements(self.career.achievements)
                career_rules.Career.delete()
                self.career = None
                self.page = screens_menu.ScoresScreen(career_rules.load_scores())
            else:
                self.show_title()

        else:                       # scores, help, achievements: anything goes back to the title
            self.show_title()

    # ------------------------------------------------------------ things that happen during a week
    def on_game_event(self, kind, data):
        game = self.game
        if kind == "choose":
            self.sounds.play("select")
            self.start_search(data)
        elif kind == "empty":
            self.sounds.play("error")
        elif kind == "scoops":
            self.sounds.play("scoop_up" if data > 0 else "scoop_down")
        elif kind == "pass":
            self.search = None
            self.page = screens_menu.PassScreen("Player 2", BLUE, "Pick your spot and your load. Player 1 has locked theirs in.")
        elif kind == "drive":
            self.sounds.play("engine")
            self.search = None
        elif kind == "day":
            self.sounds.play("arrive")
            if game.opponent and data.get("rival"):
                self.check = lab_rival.prediction_check(game.opponent, game.week, data["rival"])
            truck = self.view.to_screen(*game.truck_position())
            juice.day_feedback(data, truck, self.effects, self.sounds)
            if self.mode == "career":
                for event in self.career.record_day(data):
                    colour = YELLOW if event["kind"] == "achievement" else MINT
                    self.toasts.append(screens_career.Toast(event["title"], event["text"], colour))
                    self.sounds.play("achievement" if event["kind"] == "achievement" else "coin")
        elif kind == "week":
            self.effects.clear()        # Sunday's popups would sit on top of the week's report
            self.sounds.play("win" if game.week.profit >= game.week.rival_profit else "lose")
            if self.mode == "career":
                summary = self.career.finish_week(game.week.profit, game.week.rival_profit)
                result = {"player_profit": game.week.profit, "rival_profit": game.week.rival_profit,
                          "opponent_name": game.rival_name, "days": game.week.history}
                source = game.mods["forecast"]
                better = {"normal": "same", "same": "model", "model": "perfect"}.get(source)
                self.week_note = lab_forecast.headline(game.week.monday, game.seed, source, compare_to=better) if better else ""
                self.game = None
                self.page = screens_career.WeekEndScreen(self.career, summary, result)

    def start_search(self, spot):
        """Work out today's route to a spot by all four search methods, for the A* overlay."""
        game = self.game
        depot = town.RIVAL_DEPOT if game.turn == "rival" else town.DEPOT
        costs = town.costs_for(game.week.today, is_game_day(game.week.today))
        self.search_results = lab_astar.compare(costs, depot, town.WHERE[spot])
        # Show the search that actually picked the route: A*, or breadth-first for the paper map.
        self.search_method = "astar" if game.turn == "rival" or game.mods["gps"] else "bfs"
        self.search = lab_astar.SearchAnimation(self.search_results[lab_astar.METHODS.index(self.search_method)])

    def new_morning(self):
        """Once per day, before the player chooses: read the rival's mind for the radar and the lab."""
        game = self.game
        self.thoughts = lab_rival.thoughts(game.opponent, game.week) if game.opponent else None
        self.check = None

    def on_pause_action(self, action):
        self.sounds.play("select")
        if action == "resume":
            self.pause = None
        elif action == "toggle_sound":
            self.sounds.toggle()
            self.pause = screens_menu.PauseMenu(self.sounds.enabled, self.lab)
        elif action == "toggle_lab":
            self.lab = not self.lab
            self.pause = screens_menu.PauseMenu(self.sounds.enabled, self.lab)
        elif action == "menu":
            self.show_title()

    # ------------------------------------------------------------ input
    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif self.page is not None:
            action = self.page.handle(event)
            if action:
                self.on_page_action(action)
        elif self.pause is not None:
            action = self.pause.handle(event)
            if action:
                self.on_pause_action(action)
        elif self.game is not None:
            self.handle_game(event)

    def handle_game(self, event):
        game = self.game
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if game.phase == "done" and "new" in game.buttons and game.buttons["new"].collidepoint(event.pos):
                self.show_title() if self.mode == "career" else self.replay()
            else:
                play.click(game, event.pos)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.pause = screens_menu.PauseMenu(self.sounds.enabled, self.lab)
            elif event.key == pygame.K_l:
                self.lab = not self.lab
            elif event.key == pygame.K_c:
                self.curve = not self.curve
            elif event.key == pygame.K_m:
                self.sounds.toggle()
            elif event.key == pygame.K_r and self.mode != "career":
                self.replay()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.replay() if game.phase == "done" else game.go()
            elif pygame.K_1 <= event.key <= pygame.K_5:
                game.choose(SPOT_NAMES[event.key - pygame.K_1])
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                game.change_scoops(10 if event.key == pygame.K_RIGHT else -10)
            elif event.key in (pygame.K_UP, pygame.K_DOWN):
                game.change_scoops(50 if event.key == pygame.K_UP else -50)

    def replay(self):
        """Another week in the same mode against the same rival."""
        game = self.game
        self.start_week(self.mode, opponent=game.opponent, mods=game.mods, two_player=game.two_player)

    # ------------------------------------------------------------ every frame
    def update(self, seconds):
        self.effects.update(seconds)
        if self.toasts and self.toasts[0].update(seconds) is False:     # one banner at a time, in order
            self.toasts.pop(0)
        if self.page is not None:
            self.page.update(seconds)
            return
        if self.pause is not None:
            self.pause.update(seconds)
            return
        game = self.game
        if game is None:
            return
        game.update(seconds)
        if self.search is not None:
            self.search.update(seconds)
        now = (game.week.day_number, game.phase)
        if now != self.seen:
            if game.phase == "plan":
                self.new_morning()
            self.seen = now
        events, game.events = game.events, []
        for kind, data in events:
            self.on_game_event(kind, data)

    def draw(self):
        screen = self.screen
        if self.page is not None:
            self.page.draw(screen)
            if isinstance(self.page, screens_career.WeekEndScreen) and self.week_note:
                uikit.write(screen, "WHAT A BETTER FORECAST WAS WORTH (to a simple planner)", (585, 452), "tiny", DIM)
                uikit.write_wrapped(screen, self.week_note, (585, 468), "tiny", CREAM, 600)
            for toast in self.toasts[:1]:
                toast.draw(screen)
        elif self.game is not None:
            self.view.shake = self.effects.offset()
            self.view.draw(screen, self.game, pygame.time.get_ticks())
            self.draw_overlays()
            self.effects.draw(screen)
            for toast in self.toasts[:1]:
                toast.draw(screen)
            if self.pause is not None:
                self.pause.draw(screen)
        pygame.display.flip()

    # ------------------------------------------------------------ the overlays
    def draw_overlays(self):
        game, screen, view = self.game, self.screen, self.view
        week = game.week
        planning = game.planning()
        played = len(week.history)
        source = game.mods["forecast"] if game.turn == "you" else "model"

        # The week's temperatures, with how far off each forecast usually is.
        lab_forecast.draw_week_strip(screen, view.strip_rect.inflate(0, 22).move(0, 11), week, source, played)

        screen.set_clip(pygame.Rect(0, 0, VIEW_W, VIEW_H))
        left = pygame.Rect(12, 12, *LAB_BOX)
        right = pygame.Rect(VIEW_W - LAB_BOX[0] - 12, 12, *LAB_BOX)

        # Rival radar: bought in career mode, always on in the lab. Shown before you choose.
        radar_on = (game.mods.get("radar") or self.lab) and self.thoughts and planning and game.turn == "you"
        if radar_on and not self.lab:
            uikit.sticker(screen, lab_rival.draw_radar(screen, pygame.Rect(right.x, right.y, right.w, 96), self.thoughts), "rl")

        # A name tag over the blue truck, so it is clear who is driving it.
        if game.opponent is not None:
            kind = getattr(game.opponent, "kind", "network")
            label = {"network": "RL agent", "planner": "planner, no learning", "random": "random, no learning"}.get(kind, "rival")
            x, y = view.to_screen(*game.rival_position())
            w = uikit.font("tiny").size(label)[0] + 12
            tag = pygame.Rect(x - w // 2, y - 62, w, 18)
            pygame.draw.rect(screen, INK, tag)
            pygame.draw.rect(screen, BLUE, tag.inflate(-4, -4))
            uikit.write(screen, label, tag.center, "tiny", INK, centre=True)

        # Reinforcement learning, in every mode: once you have both set off, the rival's
        # ratings for the five spots are on screen, with the one it took outlined. After
        # the day, what it expected is set beside what it really made.
        if game.opponent and game.phase in ("drive", "result") and self.thoughts is not None:
            chosen = game.rival_move[0] if game.rival_move else None
            lab_rival.draw_thoughts(screen, left, self.thoughts, chosen)
            if game.phase == "result" and self.check:
                lab_rival.draw_check(screen, pygame.Rect(left.x, left.bottom + 6, left.w, 114), self.check,
                                     game.result, game.rival_name)
            uikit.sticker(screen, left, "rl")

        if self.lab:
            # A*: the search flooding out from the depot, then the route.
            if self.search is not None and planning and game.spot:
                self.search.draw(screen, view.to_screen, play.TILE)
                self.search.draw_minimap(screen, view.mini_origin, play.MINI)
                lab_astar.draw_stats(screen, left, self.search_results, highlight=self.search_method)
                uikit.sticker(screen, left, "astar")
                view.draw_sales_chart(screen, game)        # again, so the search colours stay underneath it
            # Machine learning: the forecast and its usual error, against what happened.
            if planning or game.phase == "drive":
                lab_forecast.draw_forecast_chart(screen, right, week, source, played)
                if source == "model":
                    uikit.sticker(screen, right, "ml")
            # Reinforcement learning, before you choose: what the rival's network thinks this morning.
            if planning and game.opponent and not (self.search is not None and game.spot) \
                    and (self.mode != "career" or game.mods.get("radar")):
                lab_rival.draw_thoughts(screen, left, self.thoughts)      # says so if this rival has no network to read
                uikit.sticker(screen, left, "rl")
            if game.phase == "done":
                card = pygame.Rect(0, 0, 560, 220)
                card.center = (VIEW_W // 2, 200)
                lab_forecast.draw_report_card(screen, card, week.monday, source, game.seed)
            if self.curve and game.opponent and game.opponent.info.get("model"):
                card = pygame.Rect(0, 0, 560, 220)
                card.center = (VIEW_W // 2, VIEW_H // 2)
                lab_rival.draw_learning_curve(screen, card, game.opponent.info["model"])
            learned = game.opponent is not None and bool(game.opponent.info.get("model"))
            hint = "AI LAB ON   L: hide   " + ("C: how the rival learned   " if learned else "") + "Esc: menu"
        else:
            hint = "L: AI Lab view   Esc: menu"
        tag = uikit.font("tiny").size(hint)[0] + 16
        uikit.box(screen, (VIEW_W - tag - 10, VIEW_H - 32, tag, 22), INK, INK, 0)
        uikit.write(screen, hint, (VIEW_W - 18, VIEW_H - 27), "tiny", CREAM, right=True)
        screen.set_clip(None)

    def run(self):
        while self.running:
            for event in pygame.event.get():
                self.handle(event)
            self.update(self.clock.tick(60) / 1000)
            self.draw()


def run(monday=None):
    pygame.init()
    screen = pygame.display.set_mode(WINDOW)
    pygame.display.set_caption("Ice Cream Truck: Durham")
    app = App(screen)
    if monday is not None:              # `play.py 2024-07-08` jumps straight into that week
        app.start_week("quick", monday=monday, opponent=lab_rival.Opponent("model"), mods=dict(play.FULL_KIT))
    app.run()
    pygame.quit()
