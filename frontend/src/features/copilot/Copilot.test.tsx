import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const KEY = "sk-SENTINEL-key-0123456789";
const provider = (over: Record<string, unknown>) => ({ id: "groq", label: "Groq", local: false, configured: false, key_source: null, needs_consent: true, consent: false, reachable: null, models: [], note: "Hosted.", ...over });
const providers = (over: Record<string, unknown> = {}) => ({
  selected: null, default_is_offline: true, egress_text: "Hosted models receive only facts and passages.",
  providers: [provider({ id: "ollama", label: "Ollama", local: true, needs_consent: false, consent: true, reachable: true, models: ["llama3.2:3b"] }), provider({})], ...over,
});
const answer = { text: "Bias cost is shown.", citations: [], verified: true, as_of: "2026-11-30", attempts: 1, answer_source: "template", provenance: {}, tool: "auto", intents: ["bias_cost"], sources: [{ chunk_id: "c1", source_type: "filing", filing_date: "2026-05-01", filing_date_display: "1 May 2026", doc_id: "d1" }], egress: { provider: { kind: "offline", provider: "offline", label: "Offline", model: null }, leaves_this_computer: false, facts_sent: [], documents_sent: [], text: "Nothing left this computer." } };

async function openDrawer(tab?: string) {
  serve("full");
  renderApp("/trips");
  await userEvent.click(screen.getByRole("button", { name: "Ask About Your Numbers" }));
  const drawer = await screen.findByRole("complementary", { name: "Copilot" });
  if (tab) await userEvent.click(within(drawer).getByRole("tab", { name: tab }));
  return drawer;
}
async function type(label: string, text: string) {
  await waitFor(() => expect(screen.getByLabelText("As of")).toHaveValue("2026-11-30"));
  await userEvent.type(screen.getByLabelText(label), text);
}

describe("Copilot drawer", () => {
  it("has four tabs and starts on Ask", async () => {
    const drawer = await openDrawer();
    expect(within(drawer).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Ask", "Breakdown", "Model", "Prompt pack"]);
    expect(within(drawer).getByRole("tab", { name: "Ask" })).toHaveAttribute("aria-selected", "true");
  });

  it("asks with a chosen tool and shows the answer, sources and what was sent", async () => {
    let sent: Record<string, unknown> = {};
    server.use(http.post("*/api/copilot/ask", async ({ request }) => { sent = (await request.json()) as Record<string, unknown>; return HttpResponse.json(answer); }));
    await openDrawer();
    await type("Your question", "audit my ledger");
    await userEvent.selectOptions(screen.getByLabelText("Tool"), "digital_auditor");
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Bias cost is shown.")).toBeInTheDocument();
    expect(sent).toMatchObject({ tool: "digital_auditor", question: "audit my ledger", as_of: "2026-11-30" });
    expect(screen.getByLabelText("What was sent")).toHaveTextContent("Nothing left this computer.");
    expect(screen.getByRole("complementary", { name: "Sources" })).toHaveTextContent("1 May 2026");
  });

  it("the holding box appears only for the researcher and is sent as holding_isin", async () => {
    let sent: Record<string, unknown> = {};
    server.use(http.post("*/api/copilot/ask", async ({ request }) => { sent = (await request.json()) as Record<string, unknown>; return HttpResponse.json(answer); }));
    await openDrawer();
    expect(screen.queryByLabelText("Holding ISIN")).toBeNull();
    await type("Your question", "tell me about it");
    await userEvent.selectOptions(screen.getByLabelText("Tool"), "fundamental_researcher");
    await userEvent.type(screen.getByLabelText("Holding ISIN"), "ine002a01018");
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Bias cost is shown.");
    expect(sent.holding_isin).toBe("INE002A01018");
  });

  it("a preview shows the exact prompt and never calls ask", async () => {
    let asked = false;
    server.use(
      http.post("*/api/copilot/ask", () => { asked = true; return HttpResponse.json(answer); }),
      http.post("*/api/copilot/preview", () => HttpResponse.json({ tool: "auto", intents: ["bias_cost"], provider: { kind: "hosted", provider: "groq", label: "Groq", model: "m" }, consent_needed: true, leaves_this_computer: true, facts: [{ name: "bias.x", display: "₹1,200", unit: "INR" }], documents: [], prompt: "QUESTION: q\n\nFACTS:\nbias.x=1200 INR", notes: ["Nothing was sent: this is a preview."] })),
    );
    await openDrawer();
    await type("Your question", "q");
    await userEvent.click(screen.getByRole("button", { name: "Preview what would be sent" }));
    expect(await screen.findByLabelText("Exact prompt")).toHaveTextContent("bias.x=1200 INR");
    expect(screen.getByText(/needs your one-time consent/)).toBeInTheDocument();
    expect(asked).toBe(false);
  });

  it("a missing consent points to the Model tab instead of failing silently", async () => {
    server.use(http.post("*/api/copilot/ask", () => HttpResponse.json({ detail: { code: "consent_required", message: "x", provider: "groq" } }, { status: 409 })));
    await openDrawer();
    await type("Your question", "q");
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Open the Model tab");
  });
});

describe("Model tab", () => {
  it("picks a detected local model in two clicks", async () => {
    let sent: unknown;
    server.use(
      http.get("*/api/ai/providers", () => HttpResponse.json(providers())),
      http.put("*/api/ai/selection", async ({ request }) => { sent = await request.json(); return HttpResponse.json(providers({ selected: { provider: "ollama", model: "llama3.2:3b" } })); }),
    );
    await openDrawer("Model");
    await userEvent.click(await screen.findByRole("button", { name: "Use llama3.2:3b" }));
    expect(await screen.findByText("In use: ollama, llama3.2:3b.")).toBeInTheDocument();
    expect(sent).toEqual({ provider: "ollama", model: "llama3.2:3b" });
  });

  it("a key goes in a password field, is cleared after saving and is never shown again", async () => {
    server.use(
      http.get("*/api/ai/providers", () => HttpResponse.json(providers())),
      http.put("*/api/ai/keys/groq", () => HttpResponse.json(providers({ providers: [provider({ configured: true, key_source: "app" })] }))),
    );
    await openDrawer("Model");
    const field = await screen.findByLabelText("API key");
    expect(field).toHaveAttribute("type", "password");
    await userEvent.type(field, KEY);
    await userEvent.click(screen.getByRole("button", { name: "Save key" }));
    await waitFor(() => expect(screen.getByLabelText("API key")).toHaveValue(""));
    expect(document.body.textContent).not.toContain(KEY);
    expect(await screen.findByText(/memory only; gone on restart/)).toBeInTheDocument();
  });

  it("consent is one checkbox and is sent as agreed", async () => {
    let sent: unknown;
    server.use(
      http.get("*/api/ai/providers", () => HttpResponse.json(providers())),
      http.post("*/api/ai/consent", async ({ request }) => { sent = await request.json(); return HttpResponse.json(providers()); }),
    );
    await openDrawer("Model");
    await userEvent.click(await screen.findByRole("checkbox", { name: /I agree that facts and passages/ }));
    await waitFor(() => expect(sent).toEqual({ provider: "groq", agreed: true }));
  });
});

describe("Prompt pack tab", () => {
  const pack = { pack_id: "p1", expires_in_minutes: 30, tool: "auto", intents: ["bias_cost"], facts: [], documents: [], prompt: "RULES\n\nQUESTION: q", instructions: ["Copy the prompt.", "Paste the reply.", "Only checked replies show."] };

  it("builds a prompt, then shows a verified reply", async () => {
    server.use(
      http.post("*/api/copilot/pack", () => HttpResponse.json(pack)),
      http.post("*/api/copilot/pack/verify", () => HttpResponse.json({ verified: true, text: "Cost is ₹1,200.", problems: [], citations: [] })),
    );
    await openDrawer("Prompt pack");
    await type("Your question", "q");
    await userEvent.click(screen.getByRole("button", { name: "Build prompt" }));
    expect(await screen.findByLabelText("Prompt to copy")).toHaveTextContent("QUESTION: q");
    await userEvent.type(screen.getByLabelText("Paste the reply"), "Cost is {{fact:x}}.");
    await userEvent.click(screen.getByRole("button", { name: "Verify" }));
    expect(await screen.findByText("Cost is ₹1,200.")).toBeInTheDocument();
    expect(screen.getByText("Numbers checked")).toBeInTheDocument();
  });

  it("a rejected reply shows the problems and the raw facts, not the pasted text", async () => {
    server.use(
      http.post("*/api/copilot/pack", () => HttpResponse.json(pack)),
      http.post("*/api/copilot/pack/verify", () => HttpResponse.json({ verified: false, text: "bias.x: ₹1,200", problems: ["number '999' in the text is not backed by a verified claim"], citations: [] })),
    );
    await openDrawer("Prompt pack");
    await type("Your question", "q");
    await userEvent.click(screen.getByRole("button", { name: "Build prompt" }));
    await userEvent.type(await screen.findByLabelText("Paste the reply"), "It was 999.");
    await userEvent.click(screen.getByRole("button", { name: "Verify" }));
    const result = await screen.findByLabelText("Verification result");
    expect(result).toHaveTextContent("Not accepted");
    expect(result).toHaveTextContent("bias.x: ₹1,200");
    expect(within(result).queryByText("It was 999.")).toBeNull();
  });
});

describe("Breakdown tab", () => {
  it("shows the server's cells and totals as sent", async () => {
    let sent: unknown;
    server.use(http.post("*/api/copilot/breakdown", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json({ kind: "holding", title: "Holding INE002A01018", notes: ["Charges are estimates."], columns: ["Date", "Qty"], rows: [[{ value: "2026-01-02", display: "2 Jan 2026" }, { value: "10", display: "10" }]], totals: [{ label: "Invested", value: "100", display: "₹100" }] });
    }));
    await openDrawer("Breakdown");
    await userEvent.type(screen.getByLabelText("ISIN"), "ine002a01018");
    await userEvent.click(screen.getByRole("button", { name: "Show breakdown" }));
    const out = await screen.findByLabelText("Breakdown result");
    expect(within(out).getByText("2 Jan 2026")).toBeInTheDocument();
    expect(within(out).getByText("₹100")).toBeInTheDocument();
    expect(sent).toEqual({ kind: "holding", isin: "INE002A01018" });
  });

  it("a date range or cashflow cannot be requested until both dates are given", async () => {
    await openDrawer("Breakdown");
    await userEvent.selectOptions(screen.getByLabelText("What to break down"), "cashflow");
    const go = screen.getByRole("button", { name: "Show breakdown" });
    expect(go).toBeDisabled();
    await userEvent.type(screen.getByLabelText("From"), "2026-01-01");
    expect(go).toBeDisabled();
    await userEvent.type(screen.getByLabelText("To"), "2026-11-30");
    expect(go).toBeEnabled();
  });
});
