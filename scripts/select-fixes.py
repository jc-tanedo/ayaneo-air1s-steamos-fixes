#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Select the desired Air 1S fixes and write their IDs to file descriptor 3."""

import argparse
import curses
import os
import sys
import textwrap
from dataclasses import dataclass


@dataclass
class Fix:
    key: str
    name: str
    description: str
    selected: bool
    installed: bool
    group: str

    @property
    def action(self):
        if self.installed:
            return "Installed" if self.selected else "Remove"
        return "Install" if self.selected else "Available"


def palette():
    if not curses.has_colors():
        return [curses.A_BOLD] * 4
    curses.start_color()
    try:
        curses.use_default_colors()
        background = -1
    except curses.error:
        background = curses.COLOR_BLACK
    for index, color in enumerate((curses.COLOR_CYAN, curses.COLOR_GREEN,
                                   curses.COLOR_YELLOW, curses.COLOR_MAGENTA), 1):
        curses.init_pair(index, color, background)
    return [curses.color_pair(index) for index in range(1, 5)]


def select(screen, rows, message):
    accent, positive, caution, secondary = palette()
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)
    apply, clear = len(rows), len(rows) + 1
    focus = offset = 0
    # Scroll headings and their rows together. The actions stay in view.
    lines = []
    positions = []
    for index, row in enumerate(rows):
        if index == 0 or row.group != rows[index - 1].group:
            if lines:
                lines.append("")
            lines.append(row.group)
        positions.append(len(lines))
        lines.append(index)

    while True:
        height, width = screen.getmaxyx()
        left = max(1, (width - 88) // 2)
        span = width - left * 2
        top = max(0, (height - 23) // 2)
        screen.erase()

        def draw(y, x, label, style=0):
            if 0 <= y < height and 0 <= x < span:
                screen.addnstr(y, left + x, label, span - x, style)

        usable = height >= 12 and span >= 34
        if not usable:
            screen.addnstr(0, 0, "Enlarge terminal · Esc to cancel", max(0, width - 1))
        else:
            draw(top, 0, "◆  AYANEO", accent | curses.A_BOLD)
            draw(top, 11, "/  Air 1S", curses.A_BOLD)
            draw(top, span - 13, "SteamOS fixes", curses.A_DIM)
            draw(top + 1, 0, "─" * span, accent)
            # Keep an entire prerequisite message visible on smaller screens.
            notice = textwrap.wrap(message, span) if message else []
            footer = min(height - 1, top + max(19, 17 + len(notice)))
            cap = max(1, footer - top - 9)
            for i, line in enumerate(notice[:cap]):
                draw(top + 2 + i, 0, line, caution)
            start = top + 2 + min(len(notice), cap)
            visible = footer - start - 4
            if focus < apply:
                pos = positions[focus]
                offset = max(0, min(offset, pos), pos - visible + 1)
                if pos and isinstance(lines[pos - 1], str) and offset == pos and visible > 1:
                    offset -= 1
            offset = min(offset, max(0, len(lines) - visible))
            for y, item in enumerate(lines[offset:offset + visible], start):
                if item == "":
                    continue
                if isinstance(item, str):
                    draw(y, 0, item.upper(), secondary | curses.A_BOLD)
                    draw(y, len(item) + 2, "─" * (span - len(item) - 2), curses.A_DIM)
                    continue
                row = rows[item]
                style = curses.A_REVERSE if focus == item else 0
                draw(y, 0, " " * span, style)
                draw(y, 0, "▸" if focus == item else " ", style | accent)
                draw(y, 2, "☑" if row.selected else "☐", style | (positive if row.selected else 0))
                draw(y, 5, row.name, style | curses.A_BOLD)
                if span >= 79:
                    draw(y, 29, row.description, style)
                status_color = {"Remove": caution, "Install": positive, "Installed": accent}
                if span >= 39:
                    draw(y, span - 10, row.action, style | status_color.get(row.action, 0))
                else:
                    glyph = {"Remove": "−", "Install": "+", "Installed": "✓", "Available": "·"}
                    draw(y, span - 2, glyph[row.action], style | status_color.get(row.action, 0))

            if focus < apply:
                row = rows[focus]
                detail = f"{row.action} · {row.description}"
            elif focus == apply:
                detail = "Apply installs, refreshes and removals."
            else:
                detail = "Clear all checkboxes. Apply to remove."
            draw(footer - 4, 0, detail, curses.A_DIM)
            adding = sum(r.selected and not r.installed for r in rows)
            removing = sum(r.installed and not r.selected for r in rows)
            draw(footer - 3, 0, f"{sum(r.selected for r in rows)} selected", curses.A_BOLD)
            draw(footer - 3, 12, f"+{adding} install", positive)
            draw(footer - 3, 24, f"−{removing} remove", caution)
            for index, x, label, color in ((apply, 0, "▏Apply selection▕", accent),
                                           (clear, 19, "▏Uninstall all▕", caution)):
                style = curses.A_REVERSE | curses.A_BOLD if index == focus else curses.A_BOLD
                draw(footer - 2, x, label, color | style)
            hint = "↑↓ Move   Tab Actions   Enter/Space Select   Esc Cancel"
            if span < len(hint):
                hint = "↑↓/Tab Move · ↵/Space Act · Esc"
            draw(footer, 0, hint, curses.A_DIM)

        screen.refresh()
        key = screen.getch()
        if key in (27, ord("q")):
            return None
        if not usable:
            continue
        if key in (curses.KEY_UP, ord("k")):
            focus = (focus - 1) % (clear + 1)
        elif key in (curses.KEY_DOWN, ord("j")):
            focus = (focus + 1) % (clear + 1)
        elif key == 9:
            focus = {apply: clear, clear: 0}.get(focus, apply)
        elif key == curses.KEY_BTAB:
            focus = {apply: 0, clear: apply}.get(focus, clear)
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT) and focus >= apply:
            focus = clear if focus == apply else apply
        elif key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            if focus == apply:
                return [row.key for row in rows if row.selected]
            if focus == clear:
                for row in rows:
                    row.selected = False
            else:
                rows[focus].selected = not rows[focus].selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", default="")
    parser.add_argument("--row", action="append", nargs=6, required=True)
    args = parser.parse_args()
    rows = [Fix(key, name, desc, chosen == "ON", present == "ON", group)
            for key, name, desc, chosen, present, group in args.row]
    try:
        chosen = curses.wrapper(select, rows, args.message)
    except KeyboardInterrupt:
        return 1
    except curses.error as error:
        print(f"Could not open the installer menu in this terminal: {error}", file=sys.stderr)
        return 2
    if chosen is None:
        return 1
    with os.fdopen(3, "w") as output:
        for key in chosen:
            print(key, file=output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
