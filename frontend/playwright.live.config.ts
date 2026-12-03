import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig } from "@playwright/test";

// Feature 020: the app against a REAL backend (the synthetic dev world, in-memory ledger, offline, AI_PROVIDER=none) through the Vite proxy.
// Nothing here is mocked: every request goes browser -> Vite proxy -> FastAPI. Run from frontend/: `npm run e2e:live`.
const python = process.env.ALTERFOLIO_PYTHON ?? resolve(fileURLToPath(new URL(".", import.meta.url)), "../backend/.venv/Scripts/python.exe");
export default defineConfig({
  testDir: "e2e",
  testMatch: /live\.spec\.ts/,
  timeout: 60_000,
  workers: 1,
  webServer: [
    { command: `"${python}" scripts/dev_server.py valued --port 8000`, cwd: "../backend", url: "http://127.0.0.1:8000/health", reuseExistingServer: false, timeout: 60_000 },
    { command: "npx vite --host 127.0.0.1 --port 5199 --strictPort", url: "http://127.0.0.1:5199", reuseExistingServer: false },
  ],
  use: { baseURL: "http://127.0.0.1:5199", viewport: { width: 1280, height: 900 } },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
});
