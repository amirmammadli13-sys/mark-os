#!/usr/bin/env python3
"""Tetris im Terminal – für mark-os.

Steuerung:
  Links/Rechts  Pfeiltasten
  Drehen        Pfeil oben
  Fall beschleunigen  Pfeil unten
  Beenden       q
"""

import curses
import random
import time

FORMS = [
    [[1, 1, 1, 1]],
    [[1, 0, 0], [1, 1, 1]],
    [[0, 0, 1], [1, 1, 1]],
    [[1, 1], [1, 1]],
    [[0, 1, 1], [1, 1, 0]],
    [[0, 1, 0], [1, 1, 1]],
    [[1, 1, 0], [0, 1, 1]],
]
COLORS = [1, 2, 3, 4, 5, 6, 7]
W, H = 10, 20


def new_piece():
    return {
        "form": random.choice(FORMS),
        "color": random.choice(COLORS),
        "x": W // 2 - 1,
        "y": 0,
    }


def collides(grid, piece, dx=0, dy=0):
    for y, row in enumerate(piece["form"]):
        for x, cell in enumerate(row):
            if not cell:
                continue
            nx, ny = piece["x"] + x + dx, piece["y"] + y + dy
            if nx < 0 or nx >= W or ny >= H:
                return True
            if ny >= 0 and grid[ny][nx]:
                return True
    return False


def merge(grid, piece):
    for y, row in enumerate(piece["form"]):
        for x, cell in enumerate(row):
            if cell:
                ny, nx = piece["y"] + y, piece["x"] + x
                if 0 <= ny < H and 0 <= nx < W:
                    grid[ny][nx] = piece["color"]


def clear_lines(grid):
    kept = [row for row in grid if not all(row)]
    cleared = H - len(kept)
    while len(kept) < H:
        kept.insert(0, [0] * W)
    return kept, cleared


def rotate(form):
    return [list(r) for r in zip(*form[::-1])]


def play(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    if curses.has_colors():
        curses.start_color()
        for i in range(1, 8):
            curses.init_pair(i, i, 0)

    grid = [[0] * W for _ in range(H)]
    piece = new_piece()
    score = 0
    level = 1
    last = time.time()
    speed = 0.6

    while True:
        try:
            key = stdscr.getch()
        except curses.error:
            key = -1

        if key in (ord("q"), ord("Q")):
            break
        if key == curses.KEY_LEFT and not collides(grid, piece, -1):
            piece["x"] -= 1
        elif key == curses.KEY_RIGHT and not collides(grid, piece, 1):
            piece["x"] += 1
        elif key == curses.KEY_DOWN:
            if not collides(grid, piece, 0, 1):
                piece["y"] += 1
        elif key in (curses.KEY_UP, ord(" ")):
            old = piece["form"]
            piece["form"] = rotate(piece["form"])
            if collides(grid, piece):
                piece["form"] = old

        if time.time() - last >= speed:
            last = time.time()
            if collides(grid, piece, 0, 1):
                merge(grid, piece)
                grid, cleared = clear_lines(grid)
                if cleared:
                    score += [0, 100, 300, 500, 800][cleared]
                    level = 1 + score // 1000
                    speed = max(0.1, 0.6 - (level - 1) * 0.05)
                piece = new_piece()
                if collides(grid, piece):
                    break
            else:
                piece["y"] += 1

        stdscr.erase()
        stdscr.addstr(0, 0, " TETRIS – beenden: q", curses.A_BOLD)
        stdscr.addstr(1, 0, f" Score: {score:<8} Level: {level}")
        for y in range(H):
            for x in range(W):
                ch = "  "
                color = grid[y][x]
                if color:
                    ch = "██"
                if piece["y"] <= y < piece["y"] + len(piece["form"]) and \
                   piece["x"] <= x < piece["x"] + len(piece["form"][0]):
                    if piece["form"][y - piece["y"]][x - piece["x"]]:
                        ch, color = "██", piece["color"]
                attr = curses.color_pair(color) if color and curses.has_colors() else 0
                stdscr.addstr(3 + y * 1, 1 + x * 2, ch, attr)
        stdscr.refresh()

    stdscr.nodelay(False)
    stdscr.addstr(H // 2, 2, f" GAME OVER – Score: {score} ", curses.A_BOLD)
    stdscr.addstr(H // 2 + 2, 2, " Taste drücken... ")
    stdscr.refresh()
    stdscr.getch()


def main() -> None:
    try:
        curses.wrapper(play)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()