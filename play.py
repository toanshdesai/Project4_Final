"""Play Snake yourself with the arrow keys.

Run:   .venv/bin/python play.py          (empty board)
       .venv/bin/python play.py 7        (level 7; any whole number is a level)

Keys:  arrows  steer        R  restart        N  next level        esc  quit
"""

import sys

import pygame

from snake_game import SnakeGame, UP, RIGHT, DOWN, LEFT

CELL = 48
STEP_MS = 140

BACKGROUND = (24, 26, 30)
GRID = (34, 37, 42)
WALL = (110, 114, 122)
SNAKE = (96, 190, 110)
HEAD = (150, 226, 150)
FOOD = (226, 92, 76)
TEXT = (226, 226, 220)

KEYS = {pygame.K_UP: UP, pygame.K_RIGHT: RIGHT, pygame.K_DOWN: DOWN, pygame.K_LEFT: LEFT}


def draw(screen, game, font, message):
    size = game.size
    screen.fill(BACKGROUND)
    for i in range(size + 1):
        pygame.draw.line(screen, GRID, (i * CELL, 0), (i * CELL, size * CELL))
        pygame.draw.line(screen, GRID, (0, i * CELL), (size * CELL, i * CELL))

    def square(cell, colour, shrink=3):
        row, col = cell
        pygame.draw.rect(screen, colour, (col * CELL + shrink, row * CELL + shrink, CELL - 2 * shrink, CELL - 2 * shrink))

    for cell in game.walls:
        square(cell, WALL, 0)
    if game.food:
        square(game.food, FOOD, 10)
    for cell in game.snake[1:]:
        square(cell, SNAKE)
    square(game.snake[0], HEAD)

    status = f"level {game.level}   food {game.eaten}   steps {game.steps}   {message}"
    screen.blit(font.render(status, True, TEXT), (10, size * CELL + 8))


def main():
    level = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    game = SnakeGame(level)
    pygame.init()
    screen = pygame.display.set_mode((game.size * CELL, game.size * CELL + 36))
    pygame.display.set_caption("Snake")
    font = pygame.font.SysFont("menlo", 16)
    clock = pygame.time.Clock()

    wanted = game.direction      # the last arrow pressed
    message = ""
    since_step = 0
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in KEYS:
                    wanted = KEYS[event.key]
                elif event.key in (pygame.K_r, pygame.K_n):
                    if event.key == pygame.K_n:
                        level += 1
                    game = SnakeGame(level)
                    wanted, message = game.direction, ""

        since_step += clock.tick(60)
        if since_step >= STEP_MS and game.alive:
            since_step = 0
            result = game.step(wanted)
            if result == "died":
                message = "crashed - R to restart"
            elif result == "timeout":
                message = "out of time - R to restart"

        draw(screen, game, font, message)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
