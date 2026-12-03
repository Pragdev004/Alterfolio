import { expect, test } from "@playwright/test";

// Feature 020: real browser, real backend, no mocks. The backend is the synthetic `valued` world (offline, template answers).
const PASSWORD = "SENTINEL-pw-ABCDE1234F";

test("Overview, Audit card and Sources load from the real API", async ({ page }) => {
  await page.goto("/overview");
  await expect(page.getByRole("heading", { level: 1, name: /Overview/ })).toBeVisible();
  await expect(page.locator("main")).not.toContainText("Something went wrong");
  const card = await page.request.get("/audit/card", { headers: { Accept: "application/json" } });
  expect(card.status()).toBe(200);
  expect((await card.json()).title).toBe("Alterfolio audit");
  await page.goto("/sources");
  await expect(page.getByRole("heading", { level: 1, name: /Sources/ })).toBeVisible();
  await expect(page.getByText("No CAS statement imported yet")).toBeVisible();
});

test("a page load of /overview gets the app and a fetch gets JSON (Accept routing)", async ({ page }) => {
  const html = await page.request.get("/overview", { headers: { Accept: "text/html" } });
  expect(html.headers()["content-type"]).toContain("text/html");
  const json = await page.request.get("/overview", { headers: { Accept: "application/json" } });
  expect(json.headers()["content-type"]).toContain("application/json");
});

test("CAS upload: a file that is not a statement is refused with fixed text and the password is never shown", async ({ page }) => {
  await page.goto("/sources");
  await page.getByLabel("Statement (PDF)").setInputFiles({ name: "cas.pdf", mimeType: "application/pdf", buffer: Buffer.from("this is not a pdf") });
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Import statement" }).click();
  await expect(page.getByRole("alert")).toContainText("not a readable CAS statement");
  await expect(page.getByLabel("Password")).toHaveValue("");
  expect(await page.locator("body").innerText()).not.toContain(PASSWORD);
});

test("all four Copilot tabs work against the real API", async ({ page }) => {
  await page.goto("/trips");
  await page.getByRole("button", { name: "Open Copilot" }).click();
  const drawer = page.getByRole("complementary", { name: "Copilot" });
  await expect(drawer.getByRole("tab")).toHaveText(["Ask", "Breakdown", "Model", "Prompt pack"]);

  // Ask with a real (offline template) answer
  await drawer.getByLabel("Your question").fill("What is my bias cost?");
  await drawer.getByRole("button", { name: "Preview what would be sent" }).click();
  await expect(drawer.getByLabel("Exact prompt")).toContainText("QUESTION:");
  await expect(drawer.getByText("Nothing leaves this computer.")).toBeVisible();
  await drawer.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(drawer.getByLabel("What was sent")).toContainText("Nothing left this computer.");

  // Model: providers come from the real endpoint; no key is shown
  await drawer.getByRole("tab", { name: "Model" }).click();
  await expect(drawer.getByText("In use: the offline template (no model).")).toBeVisible();
  await expect(drawer.getByLabel("API key").first()).toHaveAttribute("type", "password");

  // Breakdown: cashflow over a date range
  await drawer.getByRole("tab", { name: "Breakdown" }).click();
  await drawer.getByLabel("What to break down").selectOption("cashflow");
  await expect(drawer.getByRole("button", { name: "Show breakdown" })).toBeDisabled();  // both dates are required
  await drawer.getByLabel("From", { exact: true }).fill("2026-01-01");
  await drawer.getByLabel("To", { exact: true }).fill("2026-11-30");
  await drawer.getByRole("button", { name: "Show breakdown" }).click();
  await expect(drawer.getByLabel("Breakdown result")).toBeVisible();
});

test("prompt pack round trip: a placeholder reply is accepted, a typed number and advice are not", async ({ page }) => {
  await page.goto("/trips");
  await page.getByRole("button", { name: "Open Copilot" }).click();
  const drawer = page.getByRole("complementary", { name: "Copilot" });
  await drawer.getByRole("tab", { name: "Prompt pack" }).click();
  await drawer.getByLabel("Your question").fill("What is my bias cost?");
  await drawer.getByRole("button", { name: "Build prompt" }).click();
  const prompt = await drawer.getByLabel("Prompt to copy").innerText();
  const names = [...prompt.matchAll(/^([a-z0-9_.]+) = (?!Unavailable)/gim)].map((m) => m[1]!);
  expect(names.length).toBeGreaterThan(0);

  const reply = drawer.getByLabel("Paste the reply");
  const verify = drawer.getByRole("button", { name: "Verify" });
  await reply.fill(`The figure for this item is {fact:${names[0]}}.`);
  await verify.click();
  await expect(drawer.getByLabel("Verification result")).toContainText("Numbers checked");

  await reply.fill("The cost was 98765 rupees.");
  await verify.click();
  await expect(drawer.getByLabel("Verification result")).toContainText("Not accepted");
  await expect(drawer.getByLabel("Verification result")).not.toContainText("98765 rupees");

  await reply.fill(`You should buy more because {fact:${names[0]}} looks good.`);
  await verify.click();
  await expect(drawer.getByLabel("Verification result")).toContainText("Not accepted");
});

test("the checklist section loads from the real API and its Copilot button prefills the drawer", async ({ page }) => {
  await page.goto("/holdings");
  await expect(page.getByRole("heading", { name: /Business and cash quality/ })).toBeVisible();
  await expect(page.getByText(/review triggers computed from reported statements/)).toBeVisible();
  // the synthetic world has no ingested statements: each held position says so in words and every statement check is unavailable
  const none = page.getByText("No verified filings ingested for this ISIN yet").first();
  await expect(none).toBeVisible();
  await none.click();
  await expect(page.getByText("UNAVAILABLE").first()).toBeVisible();
  await page.getByRole("button", { name: "Audit fundamentals in Copilot" }).first().click();
  const drawer = page.getByRole("complementary", { name: "Copilot" });
  await expect(drawer.getByLabel("Tool")).toHaveValue("fundamental_researcher");
  await expect(drawer.getByLabel("Your question")).toHaveValue(/^Audit the fundamentals of /);
  await expect(drawer.getByLabel("Holding ISIN")).not.toHaveValue("");
});
