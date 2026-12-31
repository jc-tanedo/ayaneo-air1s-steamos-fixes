// SPDX-License-Identifier: GPL-2.0-only
// Run with node --test resolution/test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import plugin from "./index.js";

const preset = data => Object.freeze({ data, label: data });
const presets = Object.freeze(["1024x576", "800x450", "640x360"].map(preset));
const expected = ["1024x576", "960x540", "800x450", "640x360"];
const values = menu => menu.map(item => item.data);

class Dropdown {
    constructor(options) {
        this.props = Object.freeze({ rgOptions: options, selectedOption: "Default" });
    }
    BuildMenu(shouldThrow) {
        if (shouldThrow) throw Error("menu closed");
        return this.props.rgOptions;
    }
}

const ui = {
    Dropdown,
    replacePatch(obj, key, handler) {
        const original = obj[key];
        obj[key] = function (...args) { return handler.call(this, args); };
        return { original, unpatch() { obj[key] = original; } };
    }
};
globalThis.window = { DFL: ui, SP_REACT: { createElement() {} } };

test("global and per-game menus use Steam's option shape and original props", () => {
    const original = Dropdown.prototype.BuildMenu;
    const instance = plugin();
    for (const first of [["Native", "1920x1080", "Default"], ["Native", "Default", "1920x1080", "1280x720"], ["Default", "Native"]]) {
        const options = Object.freeze([...first.map(preset), ...presets]);
        const menu = new Dropdown(options);
        const props = menu.props;
        const result = menu.BuildMenu();
        assert.deepEqual(values(result), [...first, ...expected]);
        assert.deepEqual(result[first.length + 1], preset("960x540"));
        assert.deepEqual(menu.BuildMenu(), result);
        assert.equal(menu.props, props);
        assert.throws(() => menu.BuildMenu(true), /menu closed/);
        assert.equal(menu.props, props);
    }
    instance.onDismount();
    assert.equal(Dropdown.prototype.BuildMenu, original);
});

test("other aspect ratios, existing choices, and unrelated dropdowns", () => {
    const instance = plugin();
    const native = preset("Native");
    const group = Object.freeze({ label: "Weitere Optionen", options: presets });
    const existing = preset("960x540");
    const selected = new Dropdown([native, ...presets, { options: [] }, existing]).BuildMenu();
    assert.equal(selected[2], existing);
    assert.equal(selected.length, 6);
    const nested = new Dropdown([native, group]).BuildMenu();
    assert.deepEqual(values(nested[1].options), expected);
    assert.equal(nested[1].label, group.label);
    for (const options of [nested, [native, ...presets, preset("960x540")], presets,
        [native, preset("1280x720")], [native, null], [], undefined]) {
        assert.equal(new Dropdown(options).BuildMenu(), options);
    }
    instance.onDismount();
});

test("incompatible Decky leaves Steam alone", () => {
    window.DFL = {};
    const instance = plugin();
    instance.onDismount();
    window.DFL = ui;
});

test("plugin icon fits a Decky slot and guidance works on either handheld", () => {
    const createElement = window.SP_REACT.createElement;
    window.SP_REACT.createElement = (type, props, ...children) => ({ type, props, children });
    let instance;
    try {
        instance = plugin();
        assert.equal(instance.icon.props.width, "1em", "SVG must not use the browser's oversized default width");
        assert.equal(instance.icon.props.height, "1em", "SVG must fit the sidebar's text-sized icon slot");
        const guidance = instance.content.children.join(" ");
        assert.doesNotMatch(guidance, /Air\s*1S|AYANEO/i);
        assert.match(guidance, /1080p|1920.?1080/);
        assert.match(guidance, /Integer.*Pixel/);
    } finally {
        instance?.onDismount();
        window.SP_REACT.createElement = createElement;
    }
});
