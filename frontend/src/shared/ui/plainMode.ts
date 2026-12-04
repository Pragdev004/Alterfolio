import { createContext, useContext } from "react";

/** Inside a section that shows pictures first, a card's one-line plain summary stays in the page for screen readers but is not drawn. */
export const QuietPlain = createContext(false);
export const useQuietPlain = () => useContext(QuietPlain);

/** Text that is not drawn must not hold anything you can tab to, so term hints inside it render as plain words. */
export const TermsOff = createContext(false);
export const useTermsOff = () => useContext(TermsOff);
