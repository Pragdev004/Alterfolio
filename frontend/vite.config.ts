/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The dev server forwards API paths to the backend, so the browser sees one origin and no CORS configuration is needed.
const backend = process.env.ALTERFOLIO_BACKEND ?? "http://127.0.0.1:8000";
const proxied = ["/api", "/portfolio", "/trades", "/imports", "/health", "/brokers"];
// /overview, /sources and /audit are both screens and API paths: a page load (Accept: text/html) stays with the app, a fetch goes to the backend.
const shared = ["/overview", "/sources", "/audit"];
const pageLoad = (req: { headers: { accept?: string } }) => (req.headers.accept?.includes("text/html") ? "/index.html" : undefined);

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      ...Object.fromEntries(proxied.map((path) => [path, { target: backend, changeOrigin: false }])),
      ...Object.fromEntries(shared.map((path) => [path, { target: backend, changeOrigin: false, bypass: pageLoad }])),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
  },
});
