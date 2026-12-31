// SPDX-License-Identifier: GPL-2.0-only
// Decky loads this ES module directly as dist/index.js. No backend or build step.
const resolution = "960x540";

// Both Display and Properties use Native, a list of presets and a More
// Options group. Match the preset values independently of Steam's language.
function insertPreset(options) {
    if (!Array.isArray(options) || !options.some(item => item?.data === "Native")) return options;
    const groups = options.filter(item => Array.isArray(item?.options));
    const lists = [options, ...groups.map(group => group.options)];
    // Steam appends a saved custom value after More Options. Reuse that
    // object in the right position. Leave native or third-party presets alone.
    const tail = options.at(-1);
    const saved = tail?.data === resolution && Array.isArray(options.at(-2)?.options);
    if (!saved && lists.some(list => list.some(item => item?.data === resolution))) return options;

    for (const list of lists) {
        const index = list.findIndex(item => item?.data === "800x450");
        if (index < 1 || list[index - 1]?.data !== "1024x576" ||
            list[index + 1]?.data !== "640x360") continue;
        const updated = list.slice();
        updated.splice(index, 0, saved ? tail : { data: resolution, label: resolution });
        const menu = list === options ? updated :
            options.map(item => item?.options === list ? { ...item, options: updated } : item);
        if (saved) menu.pop();
        return menu;
    }
    return options;
}

function installMenuHook(ui) {
    const prototype = ui?.Dropdown?.prototype;
    if (typeof prototype?.BuildMenu !== "function" || typeof ui.replacePatch !== "function") {
        return null;
    }

    const patch = ui.replacePatch(prototype, "BuildMenu", function (args) {
        const props = this.props;
        const rgOptions = insertPreset(props?.rgOptions);
        if (rgOptions === props?.rgOptions) return patch.original.apply(this, args);

        // BuildMenu synchronously passes the list to Steam's own menu. Never
        // mutate its memoized options or replace the native selection handler.
        this.props = { ...props, rgOptions };
        try {
            return patch.original.apply(this, args);
        } finally {
            this.props = props;
        }
    });
    return patch;
}

export default function plugin() {
    const h = window.SP_REACT.createElement;
    const patch = installMenuHook(window.DFL);
    const guidance = patch
        ? "Choose 960x540 under Maximum Game Resolution in Display settings or game Properties. For 2× scaling on a 1920×1080 display, use Integer and Pixel in Performance."
        : "This Steam or Decky version does not expose the expected dropdown. Check for updates.";

    return {
        name: "Air 1S 540p",
        title: h("span", null, "540p Resolution"),
        icon: h("svg", { width: "1em", height: "1em", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, "aria-hidden": true },
            h("rect", { x: 2, y: 4, width: 20, height: 16, rx: 2 }),
            h("path", { d: "M12 4v16M2 12h20" })),
        content: h("div", { style: { padding: "12px 16px", lineHeight: 1.5 } }, guidance),
        onDismount() { patch?.unpatch(); }
    };
}
