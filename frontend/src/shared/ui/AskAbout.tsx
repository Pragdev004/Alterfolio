import { Sparkle } from "@phosphor-icons/react";

import { useCopilot } from "../../app/copilotContext";

/** Opens the Copilot with this card named as the topic and two starter questions to pick from. It sends nothing: a question only goes out
 * when the person presses Ask in the drawer, and Preview shows the exact payload first. */
export function AskAbout({ pin, questions }: { pin: string; questions: [string, string] }) {
  const copilot = useCopilot();
  return (
    <button type="button" className="ask-about" aria-label={`Ask about ${pin}`} onClick={() => copilot.open({ question: "", tool: "digital_auditor", pin, questions })}>
      <Sparkle size={14} aria-hidden />Ask about this
    </button>
  );
}
