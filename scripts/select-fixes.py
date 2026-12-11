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
    external: bool = False
    decky_mode: str = ""

    @property
    def action(self):
        if self.key == "decky" and self.selected:
            if self.decky_mode == "external" and self.installed:
                return "External" if self.external else "Release"
            if self.decky_mode and self.external:
                return "Manage"
        if self.external:
            return "External" if self.selected else "Keep"
        if self.installed:
            return "Installed" if self.selected else "Remove"
        return "Install" if self.selected else "Available"


# Prerequisites are also checked by the shell installer before Apply.
REQUIRES = {"npu": ("decky",), "cssloader": ("decky",), "obsidian": ("cssloader",)}


def toggle(row, by_key):
    row.selected = not row.selected
    changed = []
    pending = [row.key]
    while pending:
        key = pending.pop()
        related = (REQUIRES.get(key, ()) if row.selected else
                   [name for name, deps in REQUIRES.items() if key in deps])
        for name in related:
            other = by_key.get(name)
            if other and other.selected != row.selected:
                other.selected = row.selected
                changed.append(other.name)
                pending.append(name)
    if not changed:
        return ""
    verb = "Selected dependencies" if row.selected else "Cleared dependent options"
    return f"{verb} · {', '.join(changed)}"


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
    by_key = {row.key: row for row in rows}
    focus = offset = 0
    while True:
        height, width = screen.getmaxyx()
        left = 2 if width >= 64 else 1
        span = width - 2 * left
        top = 0
        footer = height - 1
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
            # Reserve the actions first. The list and its padding scroll together.
            actions_y = footer - (2 if height >= 34 else 1)
            summary_y = actions_y - (2 if height >= 34 else 1)
            detail_y = summary_y - 1
            list_end = detail_y - int(height >= 34)
            start = top + (3 if height >= 34 else 2)
            notice = textwrap.wrap(message, span)
            notice = notice[:max(0, list_end - start - 3)]
            for i, line in enumerate(notice):
                draw(start + i, 0, line, caution)
            if notice:
                start += len(notice)
            visible = list_end - start

            lines = []
            positions = []
            scroll_starts = []
            groups = sum(i == 0 or row.group != rows[i - 1].group
                         for i, row in enumerate(rows))
            base = len(rows) + groups
            group_gaps = visible >= base + groups - 1
            spaced_rows = visible >= base + len(rows) - 1
            heading_gaps = visible >= base + len(rows) - 1 + groups
            for index, row in enumerate(rows):
                new_group = index == 0 or row.group != rows[index - 1].group
                if index and (spaced_rows or (group_gaps and new_group)):
                    lines.append(None)
                scroll_starts.append(len(lines))
                if new_group:
                    lines.append(row.group)
                    if heading_gaps:
                        lines.append(None)
                positions.append(len(lines))
                lines.append(index)

            if focus < apply:
                offset = max(0, min(offset, scroll_starts[focus]), positions[focus] - visible + 1)
            offset = min(offset, max(0, len(lines) - visible))
            for y, item in enumerate(lines[offset:offset + visible], start):
                if item is None:
                    continue
                if isinstance(item, str):
                    draw(y, 0, item.upper(), secondary | curses.A_BOLD)
                    draw(y, len(item) + 2, "─" * (span - len(item) - 2), curses.A_DIM)
                    continue
                row = rows[item]
                style = curses.A_REVERSE if focus == item else 0
                draw(y, 0, " " * span, style)
                inset = 2 if span >= 48 else 0
                draw(y, inset, "▸" if focus == item else " ", style | accent)
                draw(y, inset + 2, "☑" if row.selected else "☐", style | (positive if row.selected else 0))
                draw(y, inset + 5, row.name, style | curses.A_BOLD)
                if span >= 85:
                    draw(y, 31, row.description[:span - 45], style | curses.A_DIM)
                status_color = {"Remove": caution, "Install": positive, "Installed": accent}
                if span >= 39:
                    draw(y, span - 11, row.action, style | status_color.get(row.action, 0))
                else:
                    glyph = {"Remove": "−", "Install": "+", "Installed": "✓", "Available": "·", "External": "E", "Keep": "=", "Manage": "+", "Release": "="}
                    draw(y, span - 3, glyph[row.action], style | status_color.get(row.action, 0))

            if offset:
                draw(start, span - 1, "↑", accent)
            if offset + visible < len(lines):
                draw(list_end - 1, span - 1, "↓", accent)

            if focus < apply:
                row = rows[focus]
                detail = row.description if span >= 39 else f"{row.action} · {row.description}"
                if row.key == "decky" and row.selected:
                    label = {"external": "Keep external", "once": "Install once", "stable": "Manage stable", "prerelease": "Manage prerelease"}
                    detail = f"← →  {label[row.decky_mode]} · change mode"
            elif focus == apply:
                detail = "Apply installs, refreshes and removals."
            else:
                detail = "Clear all checkboxes. Apply to remove."
            draw(detail_y, 0, detail, curses.A_DIM)
            adding = sum(r.selected and not r.installed for r in rows)
            removing = sum(r.action == "Remove" for r in rows)
            draw(summary_y, 0, f"{sum(r.selected for r in rows)} selected", curses.A_BOLD)
            draw(summary_y, 15 if span >= 48 else 12, f"+{adding} install", positive)
            draw(summary_y, 29 if span >= 48 else 24, f"−{removing} remove", caution)
            pad = " " if span >= 42 else ""
            clear_x = 25 if span >= 48 else span - len(f"▏{pad}Uninstall all{pad}▕")
            for index, x, label, color in ((apply, 0, "Apply selection", accent),
                                           (clear, clear_x, "Uninstall all", caution)):
                style = curses.A_REVERSE | curses.A_BOLD if index == focus else curses.A_BOLD
                draw(actions_y, x, f"▏{pad}{label}{pad}▕", color | style)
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
        elif (key in (curses.KEY_LEFT, curses.KEY_RIGHT, ord("h"), ord("l"))
              and focus < apply and rows[focus].key == "decky" and rows[focus].selected):
            row = rows[focus]
            modes = ["external", "stable", "prerelease"] if row.installed else ["once", "stable", "prerelease"]
            step = -1 if key in (curses.KEY_LEFT, ord("h")) else 1
            row.decky_mode = modes[(modes.index(row.decky_mode) + step) % len(modes)]
            message = ("Keep Decky installed. The installer will stop managing it." if row.decky_mode == "external"
                       else "Install stable once. Future updates and removal are yours." if row.decky_mode == "once"
                       else "Manage Decky on Apply. Future unchecking or Uninstall all will remove it.")
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT) and focus >= apply:
            focus = clear if focus == apply else apply
        elif key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            if focus == apply:
                chosen = [row.key for row in rows if row.selected]
                if "decky" in chosen:
                    chosen.append("decky-mode-" + by_key["decky"].decky_mode)
                return chosen
            if focus == clear:
                message = ""
                for row in rows:
                    row.selected = False
            else:
                row = rows[focus]
                message = toggle(row, by_key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", default="")
    parser.add_argument("--decky-mode", choices=("external", "once", "stable", "prerelease"))
    parser.add_argument("--row", action="append", nargs=6, required=True)
    args = parser.parse_args()
    rows = [Fix(key, name, desc, chosen == "ON", present in ("ON", "EXTERNAL"), group, present == "EXTERNAL")
            for key, name, desc, chosen, present, group in args.row]
    for row in rows:
        if row.key == "decky":
            row.decky_mode = args.decky_mode or ("external" if row.external else "stable")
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
