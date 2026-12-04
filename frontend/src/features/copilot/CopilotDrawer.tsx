import { X } from "@phosphor-icons/react";
import { useRef, useState } from "react";

import type { CopilotPreset } from "../../app/copilotContext";
import { TrustLine } from "../../app/TrustLine";
import { slideOut, useExit, type Leave } from "../../shared/ui/exitMotion";
import { useDialog } from "../../shared/ui/useDialog";
import { AskTab } from "./AskTab";
import { BreakdownTab } from "./BreakdownTab";
import { ModelTab } from "./ModelTab";
import { PackTab } from "./PackTab";

const TABS = [
  { id: "ask", label: "Ask" },
  { id: "breakdown", label: "Breakdown" },
  { id: "model", label: "Model" },
  { id: "pack", label: "Prompt pack" },
] as const;
type TabId = (typeof TABS)[number]["id"];
const leave = (el: HTMLElement): Leave[] => [[el, slideOut]];

/** The Copilot drawer: four tabs, each a thin form over a server endpoint. The server owns every number and every sentence. */
export function CopilotDrawer({ preset = null, onClose }: { preset?: CopilotPreset | null; onClose: () => void }) {
  const [tab, setTab] = useState<TabId>(preset?.tab ?? "ask");
  const ref = useRef<HTMLElement>(null);
  const close = useExit(ref, onClose, leave);
  useDialog(ref, close);
  return (
    <aside id="copilot" className="drawer" aria-label="Copilot" ref={ref}>
      <div className="drawer-head">
        <strong>Copilot</strong>
        <button type="button" className="icon-btn" aria-label="Close Copilot" onClick={close} data-autofocus><X size={18} aria-hidden /></button>
      </div>
      <TrustLine />
      <div role="tablist" aria-label="Copilot sections" className="tabs">
        {TABS.map((t) => (
          <button key={t.id} type="button" role="tab" id={`tab-${t.id}`} aria-selected={tab === t.id} aria-controls={`panel-${t.id}`} className="tab" onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "ask" && <AskTab preset={preset} />}
        {tab === "breakdown" && <BreakdownTab />}
        {tab === "model" && <ModelTab />}
        {tab === "pack" && <PackTab />}
      </div>
    </aside>
  );
}
