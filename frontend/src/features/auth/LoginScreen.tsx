import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { patchFromProfile, profileFromAccount } from "../../app/accountProfile";
import { PublicShell } from "../../app/PublicShell";
import { getProfile, setProfile, useProfile } from "../../app/profile";
import { useMe, useRequestOtp, useSaveProfile, useVerifyOtp, type Channel, type OtpRequestedOut, type SignedInOut } from "../../shared/api/auth";
import { errorCopy, ApiError } from "../../shared/api/errors";
import { identifierFor, validateIdentifier } from "./identifier";
import { OtpInput, type OtpHandle } from "./OtpInput";

type Step = "identify" | "code" | "welcome";

const messageOf = (err: unknown) => (err instanceof ApiError && err.message ? err.message : errorCopy(err).title);

/** Sign in with a one-time code sent to a phone or Gmail address. Signing in is optional: nothing else in the app depends on it. */
export function LoginScreen() {
  const navigate = useNavigate();
  const me = useMe();
  const request = useRequestOtp();
  const verify = useVerifyOtp();
  const save = useSaveProfile();
  const [profile] = useProfile();

  const [step, setStep] = useState<Step>("identify");
  const [channel, setChannel] = useState<Channel>("phone");
  const [raw, setRaw] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState<OtpRequestedOut | null>(null);
  const [wait, setWait] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [label, setLabel] = useState("");

  const field = useRef<HTMLInputElement>(null);
  const otp = useRef<OtpHandle>(null);
  const touched = useRef(false); // set once the visitor starts signing in, so a fresh session does not bounce them to the app mid-flow

  useEffect(() => { document.title = "Sign in · Alterfolio"; }, []);
  useEffect(() => {
    if (me.data?.signed_in && me.data.account && !touched.current) navigate(me.data.account.default_landing_view, { replace: true });
  }, [me.data, navigate]);
  useEffect(() => {
    if (step === "identify") field.current?.focus();
    else if (step === "code") otp.current?.focus();
  }, [step]);
  const counting = wait > 0;
  useEffect(() => {
    if (!counting) return;
    const tick = window.setInterval(() => setWait((w) => (w > 0 ? w - 1 : 0)), 1000);
    return () => window.clearInterval(tick);
  }, [counting]);

  const identifier = () => identifierFor(channel, raw);
  const fail = (err: unknown) => {
    setProblem(messageOf(err));
    if (err instanceof ApiError && err.retryAfter) setWait(err.retryAfter);
  };

  const choose = (next: Channel) => {
    setChannel(next);
    setRaw("");
    setProblem(null);
  };

  const sendCode = (again: boolean) => {
    touched.current = true;
    setProblem(null);
    request.mutate({ channel, identifier: identifier() }, {
      onSuccess: (out) => {
        setSent(out);
        setWait(out.resend_after_seconds);
        setNotice(again ? "A new code was sent." : null);
        if (again) otp.current?.clear();
        setCode("");
        setStep("code");
      },
      onError: fail,
    });
  };

  const submitIdentify = (e: FormEvent) => {
    e.preventDefault();
    const invalid = validateIdentifier(channel, raw);
    if (invalid) {
      setProblem(invalid);
      field.current?.focus();
      return;
    }
    sendCode(false);
  };

  const finish = async (out: SignedInOut) => {
    let account = out.account;
    if (out.is_new) { // a brand-new account starts from the choices already made on this device
      try {
        account = await save.mutateAsync(patchFromProfile(getProfile()));
      } catch {
        /* the app keeps trying on the next change */
      }
    } else {
      setProfile(profileFromAccount(account)); // an existing account's saved choices win on a new device
    }
    if (account.needs_onboarding) {
      setName(getProfile().name);
      setLabel(getProfile().label);
      setStep("welcome");
    } else {
      navigate(account.default_landing_view, { replace: true });
    }
  };

  const submitCode = (e: FormEvent) => {
    e.preventDefault();
    if (code.length !== 6) return;
    setProblem(null);
    verify.mutate({ channel, identifier: identifier(), code }, {
      onSuccess: (out) => { void finish(out); },
      onError: (err) => {
        fail(err);
        otp.current?.clear();
      },
    });
  };

  const goToApp = () => navigate(getProfile().landing, { replace: true });
  const submitWelcome = (e: FormEvent) => {
    e.preventDefault();
    const display = name.trim();
    const investor = label.trim();
    if (!display && !investor) return goToApp();
    setProblem(null);
    save.mutate({ ...(display ? { display_name: display } : {}), ...(investor ? { investor_label: investor } : {}) }, {
      onSuccess: () => { setProfile({ name: display, label: investor }); goToApp(); },
      onError: fail,
    });
  };

  const phone = channel === "phone";
  const alert = problem ? <p id="auth-problem" role="alert" className="auth-problem">{problem}</p> : null;

  return (
    <PublicShell actions={<Link className="pub-link" to={profile.landing}>Explore Dashboard</Link>}>
      <section className="auth-card" aria-labelledby="auth-title">
        <h1 id="auth-title" className="auth-title">Sign in to Alterfolio</h1>

        {step === "identify" && (
          <form onSubmit={submitIdentify} noValidate aria-labelledby="auth-step">
            <h2 id="auth-step" className="auth-step">Where should we send your code?</h2>
            <div className="seg-row" role="radiogroup" aria-label="Sign in with">
              {(["phone", "email"] as const).map((c) => (
                <label key={c} className={channel === c ? "seg on" : "seg"}>
                  <input type="radio" name="channel" value={c} checked={channel === c} onChange={() => choose(c)} />
                  {c === "phone" ? "Phone" : "Gmail"}
                </label>
              ))}
            </div>
            <div className="field auth-field">
              <label htmlFor="auth-id">{phone ? "Mobile number" : "Gmail address"}</label>
              <div className="auth-input">
                {phone && <span className="auth-prefix">+91</span>}
                <input
                  id="auth-id" ref={field} name={phone ? "mobile" : "email"} value={raw} onChange={(e) => setRaw(e.target.value)}
                  type={phone ? "tel" : "email"} inputMode={phone ? "numeric" : "email"} autoComplete={phone ? "tel-national" : "email"}
                  placeholder={phone ? "98765 43210" : "you@gmail.com"} maxLength={64}
                  aria-invalid={problem ? true : undefined} aria-describedby={problem ? "auth-problem" : "auth-hint"}
                />
              </div>
              {!problem && <small id="auth-hint" className="hint">{phone ? "Indian mobile numbers only. We add +91 for you." : "Any email address works. A Gmail address is the usual choice."}</small>}
              {alert}
            </div>
            <button type="submit" className="cta" disabled={request.isPending}>Send OTP</button>
            <p className="auth-optional">Signing in is optional. Without it Alterfolio keeps working on this device, as it always has. <Link to={profile.landing}>Continue without signing in</Link></p>
          </form>
        )}

        {step === "code" && sent && (
          <form onSubmit={submitCode} aria-labelledby="auth-step">
            <h2 id="auth-step" className="auth-step">Enter your code</h2>
            <p className="auth-lede">We sent a 6-digit code to <strong>{sent.masked}</strong>. Codes expire, so use the newest one.</p>
            {sent.dev_mode && (
              <p role="status" className="dev-banner">Development mode: no message was sent. Your code is in the window where the backend runs.</p>
            )}
            <OtpInput ref={otp} onChange={setCode} invalid={Boolean(problem)} describedBy={problem ? "auth-problem" : undefined} />
            {alert}
            {notice && !problem && <p role="status" className="auth-notice">{notice}</p>}
            <button type="submit" className="cta" disabled={code.length !== 6 || verify.isPending}>Verify &amp; Continue</button>
            <div className="auth-links">
              <button type="button" className="btn-link" disabled={counting || request.isPending} onClick={() => sendCode(true)}>
                {counting ? `Resend code in ${wait} s` : "Resend code"}
              </button>
              <button type="button" className="btn-link" onClick={() => { setStep("identify"); setProblem(null); setNotice(null); }}>
                {phone ? "Change number" : "Change address"}
              </button>
            </div>
          </form>
        )}

        {step === "welcome" && (
          <form onSubmit={submitWelcome} aria-labelledby="auth-step">
            <h2 id="auth-step" className="auth-step">Welcome. Who is this for?</h2>
            <p className="auth-lede">Both are optional and only change how the app greets you. You can edit them any time in the profile panel.</p>
            <div className="field auth-field"><label htmlFor="auth-name">Display name</label>
              <input id="auth-name" value={name} maxLength={40} placeholder="Investor" autoComplete="name" onChange={(e) => setName(e.target.value)} /></div>
            <div className="field auth-field"><label htmlFor="auth-label">Investor label</label>
              <input id="auth-label" value={label} maxLength={60} placeholder="Individual investor, NSE and BSE" onChange={(e) => setLabel(e.target.value)} /></div>
            {alert}
            <div className="auth-links">
              <button type="submit" className="cta" disabled={save.isPending}>Save and continue</button>
              <button type="button" className="btn-link" onClick={goToApp}>Skip for now</button>
            </div>
          </form>
        )}
      </section>
    </PublicShell>
  );
}
