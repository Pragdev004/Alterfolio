import { createContext, useContext } from "react";

interface LogTradeApi {
  open: () => void;
}

/** Any screen can open the Log trade dialog; the shell owns it. */
export const LogTradeContext = createContext<LogTradeApi | null>(null);

/** `open` does nothing outside the app shell (isolated component tests). */
export const useLogTradeDialog = (): LogTradeApi => useContext(LogTradeContext) ?? { open: () => undefined };
