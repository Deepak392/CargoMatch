"use client";

import Image from "next/image";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useEffect, useState} from "react";
import BrowserNotifications from "../../components/BrowserNotifications";
import {Badge, btnGhost, btnPrimary, ErrorView, Loading} from "../../components/ui";
import {ApiError, getAccountSession, getDashboard, googleSignInUrl, recommend, signOut,
  type AccountSession, type DashboardActivity} from "../../lib/api/client";
import {codeLabel} from "../../lib/format";
import {publicDemo} from "../../lib/publicDemo";

const signInMessages: Record<string, string> = {
  cancelled: "Google sign-in was cancelled. You can try again when you’re ready.",
  expired: "This sign-in attempt expired. Start a new one to continue.",
  failed: "Google sign-in couldn’t be completed. Try again.",
  unavailable: "Google sign-in is temporarily unavailable.",
};
const dateFormat = new Intl.DateTimeFormat("en-IN", {dateStyle: "medium", timeZone: "Asia/Kolkata"});

export default function Dashboard() {
  const router = useRouter();
  const [session, setSession] = useState<AccountSession | null>(null);
  const [activity, setActivity] = useState<DashboardActivity | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [signInMessage, setSignInMessage] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState("");

  useEffect(() => {
    let ignore = false;
    const outcome = new URLSearchParams(window.location.search).get("sign_in");
    setSignInMessage(outcome ? signInMessages[outcome] ?? "" : "");
    setError(null);
    getAccountSession().then(async account => {
      if (ignore) return;
      setSession(account);
      if (account.user) {
        const data = await getDashboard();
        if (!ignore) setActivity(data);
      }
    }).catch(error => {
      if (ignore) return;
      if (error instanceof ApiError && error.status === 401) {
        setSession(account => account && {...account, user: null});
        setActivity(null);
      } else setError(error);
    });
    return () => { ignore = true; };
  }, [attempt]);

  useEffect(() => {
    if (!session?.user) return;
    let active = true;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      getDashboard().then(data => {if (active) setActivity(data);}).catch(() => {});
    }, 20000);
    return () => {active = false; window.clearInterval(timer);};
  }, [session]);

  async function leave() {
    setBusy("sign-out");
    setError(null);
    try {
      await signOut();
      window.location.replace("/dashboard");
    } catch (error) {
      setError(error);
      setBusy("");
    }
  }

  async function resume(shipmentId: string) {
    setBusy(shipmentId);
    setError(null);
    try {
      const run = await recommend(shipmentId);
      router.push(`/results/${run.run_id}`);
    } catch (error) {
      setError(error);
      setBusy("");
    }
  }

  const user = session?.user;
  const retry = () => setAttempt(count => count + 1);

  if (!user) return <div className="dashboard-access">
    <section className="dashboard-sign-in" aria-labelledby="dashboard-heading">
      <div className="dashboard-sign-in-copy">
        <h1 id="dashboard-heading">Sign in to CargoMatch</h1>
        <p>{publicDemo ? "Use your Google account to save and revisit your shipment searches." : "Use your Google account to access your shipment searches and provider contact requests."}</p>
      </div>
      <div className="dashboard-sign-in-actions">
        {error ? <ErrorView error={error} retry={retry} /> : null}
        {signInMessage && <p role="status" className="cm-notice" data-tone="amber">{signInMessage}</p>}
        {!session && !error && <Loading label="Checking sign-in…" />}
        {session?.google_enabled && <GoogleSignIn />}
        {session && !session.google_enabled && !signInMessage &&
          <p role="status" className="cm-notice" data-tone="amber">Google sign-in is unavailable on this installation.</p>}
      </div>
      <div className="dashboard-guest">
        {!publicDemo && <Link className="text-link" href="/admin/login">Log in as admin</Link>}
        <Link className="text-link" href={publicDemo ? "/ship" : "/providers"}>{publicDemo ? "Search as a guest" : "Browse providers as a guest"} <span aria-hidden="true">→</span></Link>
      </div>
    </section>
    <section className="dashboard-preview" aria-labelledby="dashboard-preview-heading">
      <Image src="/it-equipment-loading.webp" alt="" fill loading="eager"
        sizes="(max-width: 47.99rem) 100vw, (max-width: 76rem) 46vw, 528px" />
      <div className="dashboard-preview-copy">
        <h2 id="dashboard-preview-heading">Your shipment activity</h2>
        <dl>
          <div><dt>Shipment searches</dt><dd>Reopen your results and review the evidence behind provider matches.</dd></div>
          {!publicDemo && <div><dt>Contact requests</dt><dd>See each request’s current status and update history.</dd></div>}
        </dl>
      </div>
    </section>
  </div>;

  return <div className="dashboard-workspace">
    <header className="dashboard-intro">
      <div>
        <h1>My dashboard</h1>
        <p>{publicDemo ? "Reopen your saved shipment searches." : "Reopen shipment searches and follow your provider contact requests."}</p>
      </div>
      <div className="dashboard-account">
        <div>
          <p className="dashboard-account-name">{user.name || "Google account"}</p>
          <p>{user.email}</p>
        </div>
        <button className={btnGhost} onClick={leave} disabled={Boolean(busy)}>{busy === "sign-out" ? "Signing out…" : "Sign out"}</button>
      </div>
    </header>
    {!publicDemo && <BrowserNotifications key={user.email} />}
    {error ? <ErrorView error={error} retry={!activity ? retry : undefined} /> : null}
    {!activity && !error && <Loading label="Loading your activity…" />}
    {activity && <div className="dashboard-activity">
      <section className={`dashboard-activity-panel${publicDemo ? " col-span-full" : ""}`} aria-labelledby="recent-searches">
        <header className="dashboard-panel-header">
          <h2 id="recent-searches">Recent shipment searches</h2>
          <Link className={btnPrimary} href="/ship">Start a search <span aria-hidden="true">→</span></Link>
        </header>
        {activity.searches.length === 0 ? <div className="dashboard-empty">
          <p>No shipment searches yet</p>
          <p>Your results will appear here after you search for a shipment.</p>
        </div> : <ul className="dashboard-records">
          {activity.searches.map(search => <li key={search.shipment_id}>
            <div>
              <h3>{search.cargo ? codeLabel(search.cargo) : "Shipment"}</h3>
              <p>{search.pickup && search.delivery && <>{search.pickup} → {search.delivery} · </>}
                <time dateTime={search.created_at}>{dateFormat.format(new Date(search.created_at))}</time></p>
            </div>
            {search.run_id ? <Link className={btnGhost} href={`/results/${search.run_id}`}>View results</Link> :
              <button className={btnGhost} onClick={() => resume(search.shipment_id)} disabled={Boolean(busy)}>
                {busy === search.shipment_id ? "Searching…" : "Run search"}
              </button>}
          </li>)}
        </ul>}
      </section>
      {!publicDemo && <section className="dashboard-activity-panel" aria-labelledby="recent-requests">
        <header className="dashboard-panel-header"><h2 id="recent-requests">Recent contact requests</h2></header>
        {activity.requests.length === 0 ? <div className="dashboard-empty">
          <p>No contact requests yet</p>
          <p>Requests you submit from your search results will appear here.</p>
        </div> : <ul className="dashboard-records">
          {activity.requests.map(request => <li key={request.reference}>
            <div>
              <h3><Link className="text-link" href={`/requests/${request.reference}`}>{request.reference}</Link></h3>
              <p>{request.provider_name && <>{request.provider_name} · </>}
                <time dateTime={request.updated_at}>{dateFormat.format(new Date(request.updated_at))}</time></p>
            </div>
            <span aria-live="polite"><Badge tone={request.status === "BOOKING_CONFIRMED" ? "green" : "slate"}>{request.status_label}</Badge></span>
          </li>)}
        </ul>}
      </section>}
    </div>}
  </div>;
}

function GoogleSignIn() {
  return <a className="cm-button google-sign-in" href={googleSignInUrl()}>
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 48 48">
      <path fill="#4285F4" d="M43.6 24.5c0-1.4-.1-2.7-.4-4H24v7.7h11a9.5 9.5 0 0 1-4.1 6.2v5h6.6c3.9-3.6 6.1-8.8 6.1-14.9Z" />
      <path fill="#34A853" d="M24 44c5.5 0 10.1-1.8 13.5-4.6l-6.6-5c-1.8 1.2-4.2 2-6.9 2-5.3 0-9.8-3.6-11.4-8.4H5.9v5.2A20 20 0 0 0 24 44Z" />
      <path fill="#FBBC05" d="M12.6 28a12 12 0 0 1 0-8v-5.2H5.9a20 20 0 0 0 0 18.4l6.7-5.2Z" />
      <path fill="#EA4335" d="M24 11.6c3 0 5.6 1 7.7 3l5.8-5.8A19.2 19.2 0 0 0 24 4 20 20 0 0 0 5.9 14.8l6.7 5.2c1.6-4.8 6.1-8.4 11.4-8.4Z" />
    </svg>
    Sign in with Google
  </a>;
}
