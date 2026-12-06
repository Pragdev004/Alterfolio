/** Made-up figures for the landing page preview. They are written out as text here, never computed or formatted by code, and they
 * never come from a ledger. The arithmetic is checked by sampleData.test.ts so the preview cannot contradict itself. */
export const SAMPLE_CAPTION = "Made-up numbers for a made-up investor. Your own figures come from your own tradebook.";

export const SAMPLE_NET = {
  trades: "8 closed trades in one quarter",
  before: "₹18,400",
  charges: [
    { label: "Securities transaction tax", value: "₹412" },
    { label: "Exchange and clearing fees", value: "₹96" },
    { label: "GST on those fees", value: "₹17" },
    { label: "Stamp duty", value: "₹55" },
    { label: "Broker's own charges", value: "₹40" },
  ],
  totalCharges: "₹620",
  after: "₹17,780",
};

export const SAMPLE_HABITS = [
  { title: "Winners sold early", text: "6 of the 8 profitable trades in this sample were closed within 3 days. The 4 losing trades were held 41 days on average." },
  { title: "Trades bunched together", text: "11 of the 12 trades in this sample were placed on 3 days of the quarter, so the results depend on those 3 days." },
];

export const SAMPLE_LUCK =
  "14 closed trades, 7 of them ahead of a random baseline. Chance alone often produces that. With too few trades to tell skill from luck, the app calls the reading inconclusive and gives no verdict.";
