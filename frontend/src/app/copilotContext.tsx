import { createContext, useContext } from "react";

import type { CopilotTool } from "../shared/api/types";

/** A question to put in the Copilot's Ask tab, with the tool and (for the researcher) the holding already chosen. */
export interface CopilotPreset {
  question: string;
  tool: CopilotTool;
  isin?: string;
  pin?: string;  // the card the question is about, shown as a removable chip
  questions?: string[];  // starter questions for that card; picking one fills the box and sends nothing
  tab?: "ask" | "breakdown";  // which drawer tab to open on; Ask when omitted
  nonce: number;  // a new value remounts the drawer, so the same preset can be opened twice
}

interface CopilotApi {
  open: (preset: Omit<CopilotPreset, "nonce">) => void;
}

export const CopilotContext = createContext<CopilotApi | null>(null);

/** `open` does nothing outside the app shell (isolated component tests). */
export const useCopilot = (): CopilotApi => useContext(CopilotContext) ?? { open: () => undefined };
