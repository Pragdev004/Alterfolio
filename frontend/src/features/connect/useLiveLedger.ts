import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { useBrokers } from "../../shared/api/queries";

const DERIVED = ["analysis", "portfolio", "trades", "imports", "overview", "sources"];

/** The server syncs authorised brokers by itself while the market is open. When a broker's last-sync sentence changes, the ledger changed, so every
 * screen that is derived from it is refetched and the figures follow without a reload. The first reading only sets the baseline. */
export function useLiveLedger() {
  const brokers = useBrokers();
  const client = useQueryClient();
  const seen = useRef<string | null>(null);
  const signature = brokers.data ? brokers.data.map((b) => `${b.code}:${b.last_sync_text ?? ""}`).join("|") : null;
  useEffect(() => {
    if (signature === null) return;
    if (seen.current !== null && seen.current !== signature) {
      for (const key of DERIVED) void client.invalidateQueries({ queryKey: [key] });
    }
    seen.current = signature;
  }, [signature, client]);
}
