import { useEffect } from "react";
import { Link } from "react-router-dom";

import { PublicShell } from "../../app/PublicShell";
import { useProfile } from "../../app/profile";
import { SamplePreview } from "./SamplePreview";

const THINGS = [
  { title: "Profit after every charge", text: "Securities transaction tax, exchange fees, GST, stamp duty and your broker's charges come off each trade. Splits and bonuses you confirm adjust your quantities. Any rate the app has not verified carries a label that says so." },
  { title: "The habits behind your results", text: "See which trades lost money and what they had in common: winners sold early, losers held long, trades bunched on the same days. Every finding shows the trades behind it." },
  { title: "Skill or luck", text: "Compares your closed trades with a random baseline over the same dates. When the sample is too small to tell, the app says so and gives no verdict." },
  { title: "Statements that reconcile", text: "Upload a CAS from CAMS, KFintech, NSDL or CDSL and compare it with your ledger. Only a masked PAN, such as XXXXX1234E, is stored. The statement password opens the file once and is never kept." },
  { title: "A Copilot that cites its numbers", text: "Ask in plain words. Answers come from the figures already on your screen, and a check rejects any number that is not among them. It explains. It gives no calls to act." },
];

const PRIVACY = [
  "Your ledger lives in the database you run, on your own machine.",
  "A PAN is stored masked only. The statement password is never stored or logged.",
  "You sign in with a one-time code sent to your phone or Gmail. There is no password to leak.",
  "Codes and sessions are stored as hashes, so a copy of the database cannot sign anyone in.",
];

function Ctas({ explore }: { explore: string }) {
  return (
    <div className="cta-row">
      <Link to="/login" className="cta">Sign in with OTP</Link>
      <Link to={explore} className="cta ghost">Explore Dashboard</Link>
    </div>
  );
}

/** The public front door. Plain words, a clearly labelled sample, and two ways in. It fetches nothing of its own. */
export function LandingPage() {
  const [profile] = useProfile();
  const explore = profile.landing;
  useEffect(() => { document.title = "Alterfolio: what your trades really left you with"; }, []);
  return (
    <PublicShell actions={<Link to="/login" className="pub-link">Sign in with OTP</Link>}>
      <section className="land-hero" aria-labelledby="land-title">
        <p className="eyebrow land-reveal" style={{ "--i": 0 } as React.CSSProperties}>For investors on NSE and BSE</p>
        <h1 id="land-title" className="land-reveal" style={{ "--i": 1 } as React.CSSProperties}>See what your trades really left you with.</h1>
        <p className="land-lede land-reveal" style={{ "--i": 2 } as React.CSSProperties}>
          Alterfolio rebuilds your holdings from your own tradebook, takes off every tax and fee, and shows the profit you kept. It points at
          the habits behind your results and explains each figure in plain words.
        </p>
        <div className="land-reveal" style={{ "--i": 3 } as React.CSSProperties}><Ctas explore={explore} /></div>
        <p className="land-aside land-reveal" style={{ "--i": 4 } as React.CSSProperties}>No account needed to look around. Signing in saves your profile and keeps your ledger yours.</p>
        <ul className="land-facts land-reveal" style={{ "--i": 5 } as React.CSSProperties} aria-label="In short">
          <li>Your ledger stays on your machine</li>
          <li>PAN stored masked only</li>
          <li>Explains the numbers, gives no advice</li>
        </ul>
      </section>

      <section className="land-section" aria-labelledby="land-does">
        <h2 id="land-does">What Alterfolio does</h2>
        <div className="land-grid">
          {THINGS.map((t, i) => (
            <article key={t.title} className={i === 0 ? "land-card land-card-wide" : "land-card"}>
              <h3>{t.title}</h3>
              <p>{t.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="land-section" aria-labelledby="land-try">
        <h2 id="land-try">Try it with sample data</h2>
        <p className="land-sub">Three of the answers, with figures made up for this page.</p>
        <SamplePreview />
      </section>

      <section className="land-section land-privacy" aria-labelledby="land-privacy">
        <h2 id="land-privacy">Your data stays yours</h2>
        <ul>{PRIVACY.map((p) => <li key={p}>{p}</li>)}</ul>
      </section>

      <section className="land-section land-final" aria-labelledby="land-start">
        <h2 id="land-start">Start with what you have</h2>
        <p className="land-sub">Bring a tradebook or a CAS statement. Or look around first.</p>
        <Ctas explore={explore} />
      </section>
    </PublicShell>
  );
}
