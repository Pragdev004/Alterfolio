/** Plain-English meanings for the finance terms this app uses. Two sentences at most, no advice, no figures. These strings appear on every screen
 * (a test scans them), so they avoid wording that reads as a recommendation. */
export const GLOSSARY = {
  realized: {
    label: "Realized profit",
    text: "Profit or loss on shares you have already sold. It is locked in: the market can no longer change it.",
  },
  unrealized: {
    label: "Unrealized profit",
    text: "The paper profit or loss on shares you still hold, at the latest price. It moves every day until the shares are sold, so read it as a snapshot.",
  },
  charges: {
    label: "Statutory charges",
    text: "Fees and taxes added to every trade: STT (a tax on the trade value), stamp duty, exchange fees, GST, and a DP charge your depository takes when shares leave your account.",
  },
  corporate: {
    label: "Corporate actions",
    text: "Company events that change how many shares you hold without you trading. A bonus adds free shares and a split cuts each share into several. Your cost is spread across the new count.",
  },
  gsec: {
    label: "10Y G-Sec benchmark",
    text: "The yield on the Indian government's 10-year bond, a near risk-free return. The checklist compares a company's earnings yield with it, to show whether the earnings look thin beside that safe baseline.",
  },
  grahamBuffett: {
    label: "Graham-Buffett checklist",
    text: "Simple quality and safety checks on a company's reported numbers, in the style of Benjamin Graham and Warren Buffett. A flag is a prompt to look closer, never a verdict.",
  },
  skillLuck: {
    label: "Skill versus luck",
    text: "Your completed round trips are compared with many random portfolios of similar stocks. Results near the top of that crowd make skill plausible; results in the middle are as likely to be luck. It needs enough completed trips to say anything.",
  },
  bias: {
    label: "Behavioural bias",
    text: "A habit that quietly costs money, such as holding losing positions for too long, chasing a rally, or trading far more often than needed. Costs are measured from your own ledger.",
  },
  cas: {
    label: "CAS (Consolidated Account Statement)",
    text: "One PDF from CDSL, NSDL, CAMS or KFintech that lists everything you hold across brokers and funds. It lets Alterfolio spot holdings missing from your tradebooks. The password opens the file once and is never saved.",
  },
  avgPrice: {
    label: "Average price",
    text: "What you paid per share on average across your buys, before charges.",
  },
  invested: {
    label: "Invested",
    text: "The total you paid for the shares you still hold.",
  },
  marketValue: {
    label: "Market value",
    text: "What those shares are worth at the latest price the source returned. A missing price is never estimated.",
  },
  cashflow: {
    label: "Trading cashflow",
    text: "Money that moved because of your trades: sales bring money in and buys send it out. It ignores what your shares are worth now.",
  },
} as const;

export type GlossaryTerm = keyof typeof GLOSSARY;
