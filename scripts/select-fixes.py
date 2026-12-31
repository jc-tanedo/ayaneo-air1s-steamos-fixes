#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Select the desired handheld fixes and write their IDs to file descriptor 3."""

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
    led_sleep: str = "firmware"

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
REQUIRES = {"resolution": ("decky",), "npu": ("decky",), "cssloader": ("decky",), "obsidian": ("cssloader",)}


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


DECKY_LABELS = {"external": "Keep external", "once": "Install once", "stable": "Manage stable",
                "prerelease": "Manage prerelease"}


def mode_label(row):
    if row.key == "led":
        return "Sleep lights · " + ("Dark when Off" if row.led_sleep == "dark" else "Firmware")
    if row.key == "decky":
        return "Updates · " + DECKY_LABELS[row.decky_mode]
    return ""


def focused_help(row):
    if row.key in ("led", "decky") and not row.selected:
        return f"{row.description}. Select this fix to change its mode."
    if row.key == "led":
        if row.led_sleep == "dark":
            return "When lights are Off and you sleep on battery, the rings stay dark until wake, even if you plug in."
        return "During sleep the rings breathe on battery and turn red when charging."
    if row.key == "decky":
        return {
            "external": "Keep Decky installed and manage it outside this installer.",
            "once": "Install stable once. Future updates and removal are yours.",
            "stable": "Apply updates Decky to stable. Unchecking Decky on Apply removes it.",
            "prerelease": "Apply updates Decky on the prerelease channel. Unchecking Decky on Apply removes it.",
        }[row.decky_mode]
    return row.description


def palette():
    roles = ("text", "muted", "accent", "positive", "warning", "key")
    if not curses.has_colors():
        return {(role, active): (curses.A_REVERSE if active != (role == "key") else 0)
                for role in roles for active in (False, True)}
    curses.start_color()
    background = curses.COLOR_BLACK
    try:
        curses.use_default_colors()
        background = -1
    except curses.error:
        pass
    rich = curses.COLORS >= 256
    colors = (253, 248, 117, 115, 222, 153) if rich else (
        curses.COLOR_WHITE, curses.COLOR_WHITE, curses.COLOR_CYAN, curses.COLOR_GREEN, curses.COLOR_YELLOW, curses.COLOR_CYAN)
    styles = {}
    for active in (False, True):
        for index, (role, fg) in enumerate(zip(roles, colors), 1):
            pair = index + len(roles) * active if rich else index
            bg = 24 if role == "key" else 236 if active else background
            curses.init_pair(pair, fg, bg if rich else background)
            reverse = not rich and active != (role == "key")
            styles[role, active] = curses.color_pair(pair) | (curses.A_REVERSE if reverse else 0)
    return styles


def render(screen, rows, focus, offset, message, styles, device_name="AYANEO Air 1S"):
    height, width = screen.getmaxyx()
    margin = 2 if width >= 64 else 1
    span = width - margin * 2
    screen.erase()
    if height < 12 or span < 34:
        screen.addnstr(0, 0, "Enlarge terminal · Esc to cancel", max(0, width - 1))
        return offset, False

    def draw(y, x, value, role="text", active=False, bold=False):
        screen.addnstr(y, margin + x, value, span - x,
                       styles[role, active] | (curses.A_BOLD if bold else 0))

    selected = sum(r.selected for r in rows)
    adds = sum(r.selected and not r.installed for r in rows)
    removes = sum(r.action == "Remove" for r in rows)
    counts = f"{selected} selected"
    if adds or removes:
        counts += f"  +{adds} −{removes}"
    title = device_name
    if span >= 58:
        title += "  /  SteamOS fixes"
    draw(0, 0, title, "positive", bold=True)
    draw(0, span - len(counts), counts, "muted")
    draw(1, 0, "─" * span, "muted")

    apply = len(rows)
    action_focus = focus >= apply
    action_keys = ("Enter/Space", "Activate") if action_focus else ("Tab", "Focus actions")
    keys_width = len(action_keys[0]) + len(action_keys[1]) + len("   Esc Cancel ")
    stacked = span < 38 + keys_width
    action_help = ""
    if action_focus:
        action_help = ("Apply checked fixes and pending removals." if focus == apply else
                       "Clear all checkboxes. Choose Apply to uninstall.")
    footer_help = textwrap.wrap(action_help, span)
    available = height - 2 - (2 + int(stacked) + len(footer_help))
    inline = span >= 74
    name_x = 5
    detail_x = max(32, span // 3)
    status_x = span - 10
    blocks = []
    hint_start = 0
    for i, row in enumerate(rows):
        active = i == focus
        mode = mode_label(row)
        # Each list line holds its text runs. Keep the whole focused block in view.
        line = [(0, "›" if active else " ", "accent", True),
                (1, "[x]" if row.selected else "[ ]", "positive" if row.selected else "muted", False),
                (name_x, row.name, "text", active)]
        status_role = {"Remove": "warning", "Install": "positive"}.get(row.action, "muted")
        if span >= 40:
            line.append((status_x, row.action, status_role, False))
        elif active:
            # Pending changes also get their full label in the expanded row.
            line.append((span - 2, {"Remove": "−", "Install": "+", "Installed": "✓"}.get(row.action, "·"),
                         status_role, False))
        block = [line]
        if mode:
            x = detail_x if inline else (name_x if span >= 48 else 2)
            role = "accent" if row.selected else "muted"
            parts = textwrap.wrap(mode, span - x - 4)
            field = [(x, "← →", "key" if row.selected else "muted", True),
                     (x + 4, parts[0], role, True)]
            if inline:
                line.extend(field)
            else:
                block.append(field)
                for part in parts[1:]:
                    block.append([(x + 4, part, role, True)])
        elif inline and not active:
            text = textwrap.shorten(row.description, width=status_x - detail_x - 2, placeholder="…")
            line.append((detail_x, text, "muted", False))
        if active:
            explanation = message or focused_help(row)
            if span < 40 and row.action not in ("Installed", "Available"):
                explanation = f"{row.action} · {explanation}"
            indent = name_x if span >= 48 else 2
            for part in textwrap.wrap(explanation, span - indent):
                block.append([(indent, part, "warning" if message else "text", False)])
            hint_start = len(block)
            compact = span < 48
            hints = [("Space/↵" if compact else "Space/Enter", "Toggle"), ("↑↓", "Move")]
            if mode and row.selected:
                hints.insert(0, ("←→", "Mode") if compact else ("← →", "Change mode"))
            hint_line = []
            x = indent
            for key, label in hints:
                if hint_line and x + len(key) + len(label) + 1 > span:
                    block.append(hint_line)
                    hint_line = []
                    x = indent
                hint_line.append((x, key, "key", True))
                hint_line.append((x + len(key) + 1, label, "text", False))
                x += len(key) + len(label) + (3 if compact else 4)
            block.append(hint_line)
        blocks.append(block)

    groups = sum(i == 0 or row.group != rows[i - 1].group for i, row in enumerate(rows))
    needed = sum(map(len, blocks)) + groups
    gap_groups = available >= needed + groups - 1
    gap_rows = available >= needed + len(rows) - 1
    used_gaps = len(rows) - 1 if gap_rows else (groups - 1 if gap_groups else 0)
    spare = available - needed - used_gaps
    heading_gaps = spare >= groups
    if not action_focus and spare > (groups if heading_gaps else 0):
        blocks[focus].insert(hint_start, [])
    lines = []
    first = last = 0
    for i, (row, block) in enumerate(zip(rows, blocks)):
        group = i == 0 or row.group != rows[i - 1].group
        if i and (gap_rows or (group and gap_groups)):
            lines.append((False, []))
        if group:
            label = row.group.upper()
            lines.append((False, [(0, label, "positive", True),
                                  (len(label) + 2, "─" * (span - len(label) - 2), "muted", False)]))
        if group and heading_gaps:
            lines.append((False, []))
        if i == focus:
            first, last = len(lines), len(lines) + len(block)
        lines.extend((i == focus, line) for line in block)

    if not action_focus:
        offset = min(first, max(offset, last - available))
    offset = max(0, min(offset, len(lines) - available))
    visible = lines[offset:offset + available]
    for y, (active, runs) in enumerate(visible, 2):
        if active:
            draw(y, 0, " " * span, active=True)
        for x, value, role, bold in runs:
            draw(y, x, value, role, active, bold)
    if offset:
        screen.addstr(2, width - 1, "↑", styles["accent", False])
    if offset + available < len(lines):
        screen.addstr(1 + len(visible), width - 1, "↓", styles["accent", False])

    y = 2 + len(visible)
    draw(y, 0, "─" * span, "muted")
    y += 1
    draw(y, 0, "[ Apply selection ]", "positive", focus == apply, True)
    draw(y, min(21, span - len("[Uninstall all]")), "[Uninstall all]", "warning", focus == apply + 1, True)
    if stacked:
        y += 1
    x = 0 if stacked else span - keys_width
    for key, label in (action_keys, ("Esc", "Cancel")):
        draw(y, x, key, "key", bold=True)
        draw(y, x + len(key) + 1, label, "muted")
        x += len(key) + len(label) + 4
    for part in footer_help:
        y += 1
        draw(y, 0, part, "text")
    return offset, True


def select(screen, rows, message, initial_focus="", device_name="AYANEO Air 1S"):
    styles = palette()
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)
    apply, clear = len(rows), len(rows) + 1
    by_key = {row.key: row for row in rows}
    focus = next((i for i, row in enumerate(rows) if row.key == initial_focus), 0)
    offset = 0
    while True:
        offset, usable = render(screen, rows, focus, offset, message, styles, device_name)
        screen.refresh()
        key = screen.getch()
        if key in (27, ord("q")):
            return None
        if not usable:
            continue
        if key != curses.KEY_RESIZE:
            message = ""
        if key in (curses.KEY_UP, ord("k")):
            focus = (focus - 1) % (clear + 1)
        elif key in (curses.KEY_DOWN, ord("j")):
            focus = (focus + 1) % (clear + 1)
        elif key == 9:
            focus = {apply: clear, clear: 0}.get(focus, apply)
        elif key == curses.KEY_BTAB:
            focus = {apply: 0, clear: apply}.get(focus, clear)
        elif (key in (curses.KEY_LEFT, curses.KEY_RIGHT, ord("h"), ord("l"))
              and focus < apply and rows[focus].key == "led" and rows[focus].selected):
            row = rows[focus]
            row.led_sleep = "dark" if row.led_sleep == "firmware" else "firmware"
        elif (key in (curses.KEY_LEFT, curses.KEY_RIGHT, ord("h"), ord("l"))
              and focus < apply and rows[focus].key == "decky" and rows[focus].selected):
            row = rows[focus]
            modes = ["external", "stable", "prerelease"] if row.installed else ["once", "stable", "prerelease"]
            step = -1 if key in (curses.KEY_LEFT, ord("h")) else 1
            row.decky_mode = modes[(modes.index(row.decky_mode) + step) % len(modes)]
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT) and focus >= apply:
            focus = clear if focus == apply else apply
        elif key in (curses.KEY_ENTER, 10, 13, ord(" ")):
            if focus == apply:
                chosen = [row.key for row in rows if row.selected]
                if "led" in chosen:
                    chosen.append("led-sleep-" + by_key["led"].led_sleep)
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
    parser.add_argument("--focus", default="")
    parser.add_argument("--message", default="")
    parser.add_argument("--device-name", default="AYANEO Air 1S")
    parser.add_argument("--led-sleep", choices=("firmware", "dark"), default="firmware")
    parser.add_argument("--decky-mode", choices=("external", "once", "stable", "prerelease"))
    parser.add_argument("--row", action="append", nargs=6, required=True)
    args = parser.parse_args()
    rows = [Fix(key, name, desc, chosen == "ON", present in ("ON", "EXTERNAL"), group, present == "EXTERNAL")
            for key, name, desc, chosen, present, group in args.row]
    for row in rows:
        if row.key == "led":
            row.led_sleep = args.led_sleep
        if row.key == "decky":
            row.decky_mode = args.decky_mode or ("external" if row.external else "stable")
    try:
        chosen = curses.wrapper(select, rows, args.message, args.focus, args.device_name)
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
