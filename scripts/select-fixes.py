#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Draw the installer checklist and write the chosen IDs to file descriptor 3."""

import argparse
import curses
import os
import sys
import textwrap


def select(screen, rows, message):
    accent, enabled, warning = 0, curses.A_BOLD, curses.A_BOLD
    if curses.has_colors():
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)
        curses.init_pair(2, curses.COLOR_GREEN, -1)
        curses.init_pair(3, curses.COLOR_YELLOW, -1)
        accent, enabled, warning = (curses.color_pair(index) for index in range(1, 4))
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)
    selected = [state == "ON" for _, _, _, state in rows]
    active = 0
    offset = 0

    while True:
        height, width = screen.getmaxyx()
        left = max(2, (width - 92) // 2)
        content_width = width - 2 * left
        screen.erase()

        def draw(y, x, label, style=0):
            screen.addnstr(y, left + x, label, content_width - x, style)

        if height < 10 or content_width < 35:
            screen.addnstr(0, 0, "Resize Konsole, or press Esc to close.", max(1, width - 1))
        else:
            draw(1, 0, "AYANEO Air 1S", accent | curses.A_BOLD)
            draw(2, 0, "SteamOS fixes", curses.A_BOLD)
            notice = textwrap.wrap(message, content_width)[:2]
            row_start = 4 + len(notice)
            for line, label in enumerate(notice, 3):
                draw(line, 0, label, warning)
            visible = max(1, height - row_start - 3)
            offset = max(0, min(offset, active), active - visible + 1)

            for index in range(offset, min(offset + visible, len(rows))):
                _, name, description, _ = rows[index]
                y = row_start + index - offset
                current = index == active
                draw(y, 0, "›" if current else " ", accent | curses.A_BOLD)
                draw(y, 2, "[✓]" if selected[index] else "[ ]", enabled if selected[index] else curses.A_DIM)
                draw(y, 6, name, curses.A_BOLD if current else 0)
                if content_width >= 66:
                    draw(y, 33, description, curses.A_DIM)
            if content_width < 66:
                draw(height - 3, 0, rows[active][2], curses.A_DIM)
            draw(height - 2, 0, f"{sum(selected)} selected", accent | curses.A_BOLD)
            draw(height - 1, 0, "↑/↓ Move   Space Toggle   Enter Install   Esc Cancel", curses.A_DIM)

        screen.refresh()
        key = screen.getch()
        if key in (27, ord("q")):
            return None
        if key in (curses.KEY_UP, ord("k")):
            active = (active - 1) % len(rows)
        elif key in (curses.KEY_DOWN, ord("j"), 9):
            active = (active + 1) % len(rows)
        elif key == ord(" "):
            selected[active] = not selected[active]
        elif key in (curses.KEY_ENTER, 10, 13) and height >= 10 and content_width >= 35:
            return [row[0] for row, chosen in zip(rows, selected) if chosen]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", default="")
    parser.add_argument("--row", action="append", nargs=4, required=True)
    args = parser.parse_args()
    try:
        chosen = curses.wrapper(select, args.row, args.message)
    except KeyboardInterrupt:
        return 1
    except curses.error as error:
        print(f"Could not open the installer menu in this terminal: {error}", file=sys.stderr)
        return 2
    if chosen is None:
        return 1
    with os.fdopen(3, "w") as output:
        for fix in chosen:
            print(fix, file=output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
