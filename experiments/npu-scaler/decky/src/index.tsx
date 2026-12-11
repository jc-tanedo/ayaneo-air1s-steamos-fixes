import { callable, definePlugin } from "@decky/api";
import { PanelSection, PanelSectionRow, SliderField } from "@decky/ui";
import { useEffect, useRef, useState } from "react";
import { FaExpand } from "react-icons/fa";

type State = { supported: boolean; ready: boolean; mode: number; fsr_supported: boolean };
const read = callable<[], State>("get_state");
const select = callable<[mode: number], State>("set_mode");
const labels = ["Steam", "Nearest", "FSR 1"];
const descriptions = [
  "Uses the scaling filter selected in Steam.",
  "NPU Nearest scales each 720p pixel to the 1080p display.",
  "NPU-assisted FSR 1 reconstructs edges and sharpens the 1080p image.",
];

function Control() {
  const [state, setState] = useState<State>();
  const [requested, setRequested] = useState<number | null>(null);
  const [error, setError] = useState("");
  const revision = useRef(0);
  const writes = useRef(Promise.resolve());

  useEffect(() => {
    let mounted = true;
    async function refresh() {
      const start = revision.current;
      await writes.current;
      if (!mounted || start !== revision.current) return;
      try {
        const value = await read();
        if (mounted && start === revision.current) {
          setState(value);
          setError("");
        }
      } catch {
        if (mounted && start === revision.current) setError("Could not read the Gaming Mode filter.");
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 3000);
    return () => { mounted = false; window.clearInterval(timer); };
  }, []);

  const mode = requested ?? state?.mode ?? 0;
  const modes = state && !state.ready && state.mode !== 0 ? [0, state.mode] :
    state?.fsr_supported === false ? [0, 1] : [0, 1, 2];

  function change(position: number) {
    const next = modes[position];
    if (next === undefined || next === mode || !state?.supported || (next !== 0 && !state.ready)) return;
    const changeId = ++revision.current;
    setRequested(next);
    setError("");
    // Keep the slider responsive while ensuring older writes cannot land last.
    writes.current = writes.current.then(async () => {
      if (changeId !== revision.current) return;
      try {
        setState(await select(next));
      } catch {
        if (changeId === revision.current) setError("Could not switch the filter. Check the scaler service.");
      } finally {
        if (changeId === revision.current) setRequested(null);
      }
    });
  }

  const help = !state ? "Checking Gaming Mode…" :
    !state.supported ? "Start the NPU-enabled Gamescope session to use these filters." :
    !state.ready ? "The Phoenix NPU worker is offline." : descriptions[mode];
  return <PanelSection title="System scaling"><PanelSectionRow>
    <SliderField label="Scaling filter" description={error || help} layout="below"
      min={0} max={modes.length - 1} step={1} minimumDpadGranularity={1} validValues="steps"
      notchCount={modes.length} notchTicksVisible showValue={false}
      notchLabels={modes.map((id, notchIndex) => ({ notchIndex, label: labels[id] }))}
      value={Math.max(0, modes.indexOf(mode))} onChange={change}
      disabled={!state?.supported || (!state.ready && state.mode === 0)} />
  </PanelSectionRow></PanelSection>;
}

export default definePlugin(() => ({
  name: "Air 1S NPU Scaler", icon: <FaExpand />, content: <Control />,
}));
