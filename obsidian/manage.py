#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Apply and undo the Air 1S rules as the owner of the CSS Loader theme."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

FILES = {"shared.css": "shared.css", "recents/black.css": "black.css"}
CHOICES = {"active": True, "Main Color": "Black", "Recent Games Background": "Black"}
START = b"\n/* BEGIN ayaneo-air1s-steamos-fixes */\n"
END = b"/* END ayaneo-air1s-steamos-fixes */\n"
CONFIG = "config_USER.json"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        tmp = Path(output.name)
        output.write(data)
    try:
        if path.exists():
            shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def save_json(path, obj):
    save(path, (json.dumps(obj, indent=2) + "\n").encode())


def read_json(path):
    return json.loads(path.read_text()) if path.exists() else {}


def inventory(theme):
    return {str(p.relative_to(theme)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in theme.rglob("*") if p.is_file() and p != theme / CONFIG}


def without_block(css):
    if START not in css and END not in css:
        return css
    if css.count(START) != 1 or css.count(END) != 1 or css.index(END) < css.index(START):
        raise ValueError("Incomplete Air 1S CSS markers. Check the theme before applying.")
    left, _, rest = css.partition(START)
    return left + rest.partition(END)[2]


def check(theme):
    manifest = read_json(theme / "theme.json")
    if (manifest.get("id"), manifest.get("version")) != ("f16cf40d-7ccc-4981-95bf-77b28e8d101e", "v4.2"):
        raise ValueError("This patch supports Obsidian v4.2. Keeping the existing theme.")
    for name in FILES:
        without_block((theme / name).read_bytes())
    read_json(theme / CONFIG)


def choice(config, key):
    value = config.get(key)
    return value.get("value") if isinstance(value, dict) else value


def set_choice(config, key, value):
    if isinstance(config.get(key), dict):
        config[key]["value"] = value
    else:
        config[key] = value


def install(theme, receipt, source):
    fresh = not theme.exists()
    check(source if fresh else theme)
    config = read_json(theme / CONFIG)
    if not receipt.exists():
        save_json(receipt, {"previous": config, "stock": inventory(source) if fresh else None})
    if fresh:
        theme.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=theme.parent, prefix=".air1s-") as temp:
            staged = Path(temp) / "Obsidian"
            shutil.copytree(source, staged)
            staged.rename(theme)
    for name, asset in FILES.items():
        path = theme / name
        base = without_block(path.read_bytes())
        patch = Path(__file__).with_name(asset).read_bytes()
        # Keep an identical, manually installed trial in its original ownership.
        save(path, base if patch in base else base + START + patch + END)
    for key, value in CHOICES.items():
        set_choice(config, key, value)
    save_json(theme / CONFIG, config)


def remove(theme, receipt):
    if not receipt.exists():
        return
    state = read_json(receipt)
    if theme.exists():
        cfg = read_json(theme / CONFIG)
        before = state["previous"]
        for name in FILES:
            path = theme / name
            if path.is_file():
                save(path, without_block(path.read_bytes()))
        for key, applied in CHOICES.items():
            if choice(cfg, key) != applied:
                continue
            if key in before:
                set_choice(cfg, key, choice(before, key))
            elif isinstance(cfg.get(key), dict):
                # CSS Loader expands defaults and editable color components on load.
                set_choice(cfg, key, "Black" if key == "Main Color" else "White")
            else:
                cfg.pop(key, None)
        if (theme / CONFIG).exists():
            save_json(theme / CONFIG, cfg)
        if state["stock"] is not None and inventory(theme) == state["stock"]:
            manifest = read_json(theme / "theme.json")
            defaults = {"active": False}
            for name, patch in manifest["patches"].items():
                components = {c["name"]: c["default"] for c in patch.get("components", [])}
                defaults[name] = ({"value": patch["default"], "components": components}
                                  if components else patch["default"])
            if all(value == defaults.get(key) for key, value in cfg.items()):
                shutil.rmtree(theme)
    receipt.unlink()


if __name__ == "__main__":
    action, theme, receipt, *rest = sys.argv[1:]
    try:
        if action == "check":
            check(Path(theme))
        elif action == "install":
            install(Path(theme), Path(receipt), Path(rest[0]))
        elif action == "remove":
            remove(Path(theme), Path(receipt))
        else:
            raise ValueError(f"Unknown operation {action}")
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Obsidian: {error}")
