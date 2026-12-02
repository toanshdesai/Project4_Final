"""The Snake game itself, with no window and no AI.

Everything else in the project uses this one class: the keyboard version
(play.py), and later the agent and the experiments.

Two design choices matter for the research question:

1. The game does not hand out points. step() only reports what HAPPENED
   ("ate", "died", "moved"). How those events are turned into a reward for
   the agent is decided somewhere else, so the reward can be changed (or
   given a loophole) without touching the game.

2. A level is made from a seed number. The same seed always gives the same
   walls, so some levels can be used for training and others kept back for
   testing.
"""

import random

UP, RIGHT, DOWN, LEFT = 0, 1, 2, 3
MOVES = {UP: (-1, 0), RIGHT: (0, 1), DOWN: (1, 0), LEFT: (0, -1)}   # (row change, column change)

SIZE = 10            # the board is SIZE x SIZE cells
MAX_STEPS = 400      # a round is cut off here, so a snake can't circle forever


def make_walls(level, size=SIZE):
    """The set of wall cells for a level. Level 0 is an empty board."""
    if level == 0:
        return set()
    rng = random.Random(level)
    start_area = {(size // 2, c) for c in range(size // 2 - 3, size // 2 + 3)}   # keep the snake's start clear
    while True:
        walls = set()
        for _ in range(rng.randint(2, 4)):                  # a few short straight walls
            row, col = rng.randrange(1, size - 1), rng.randrange(1, size - 1)
            d_row, d_col = rng.choice([(0, 1), (1, 0)])
            for i in range(rng.randint(2, 4)):
                cell = (row + d_row * i, col + d_col * i)
                if cell[0] < size and cell[1] < size and cell not in start_area:
                    walls.add(cell)
        if all_reachable(walls, size):                      # never wall off part of the board
            return walls


def all_reachable(walls, size):
    """True if every open cell can be reached from every other (a flood fill)."""
    open_cells = {(r, c) for r in range(size) for c in range(size)} - walls
    seen, todo = set(), [next(iter(open_cells))]
    while todo:
        cell = todo.pop()
        if cell in seen:
            continue
        seen.add(cell)
        for d_row, d_col in MOVES.values():
            nxt = (cell[0] + d_row, cell[1] + d_col)
            if nxt in open_cells and nxt not in seen:
                todo.append(nxt)
    return seen == open_cells


class SnakeGame:
    def __init__(self, level=0, seed=None, size=SIZE):
        self.size = size
        self.level = level
        self.walls = make_walls(level, size)
        self.rng = random.Random(seed)      # decides where food appears
        self.reset()

    def reset(self):
        mid = self.size // 2
        self.snake = [(mid, mid), (mid, mid - 1), (mid, mid - 2)]   # head first
        self.direction = RIGHT
        self.steps = 0
        self.eaten = 0
        self.alive = True
        self.place_food()

    def place_food(self):
        free = [(r, c) for r in range(self.size) for c in range(self.size)
                if (r, c) not in self.walls and (r, c) not in self.snake]
        self.food = self.rng.choice(free) if free else None

    def is_deadly(self, cell):
        """Would moving the head onto this cell kill the snake?"""
        row, col = cell
        off_board = not (0 <= row < self.size and 0 <= col < self.size)
        return off_board or cell in self.walls or cell in self.snake[:-1]   # the tail tip moves away in time

    def step(self, direction):
        """Move one cell. Returns what happened: "ate", "died", "moved" or "timeout"."""
        if (direction + 2) % 4 != self.direction:       # a snake can't reverse into itself
            self.direction = direction
        d_row, d_col = MOVES[self.direction]
        head = (self.snake[0][0] + d_row, self.snake[0][1] + d_col)
        self.steps += 1

        if self.is_deadly(head):
            self.alive = False
            return "died"

        self.snake.insert(0, head)
        if head == self.food:
            self.eaten += 1
            self.place_food()
            event = "ate"
        else:
            self.snake.pop()                             # no food: the tail follows
            event = "moved"

        if self.steps >= MAX_STEPS:
            self.alive = False
            return "timeout"
        return event
