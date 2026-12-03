import { useState } from "react";

import type { CopilotPreset } from "../../app/copilotContext";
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

/** The Copilot drawer: four tabs, each a thin form over a server endpoint. The server owns every number and every sentence. */
export function CopilotDrawer({ preset = null }: { preset?: CopilotPreset | null }) {
  const [tab, setTab] = useState<TabId>("ask");
  return (
    <>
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
    </>
  );
}
