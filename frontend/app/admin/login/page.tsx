"use client";

import Image from "next/image";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useEffect, useState, type FormEvent} from "react";
import {btnPrimary, input} from "../../../components/ui";
import {adminSignIn, ApiError, getAdminSession} from "../../../lib/api/client";

function destination() {
  const next = new URLSearchParams(window.location.search).get("next");
  return next === "/admin/requests" || next === "/admin/catalogue" ? next : "/admin/dispatch";
}

export default function AdminLoginPage() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [showToken, setShowToken] = useState(false);
  const [error, setError] = useState<{message: string; invalidToken: boolean} | null>(null);

  useEffect(() => {
    let active = true;
    getAdminSession().then(({authenticated}) => {
      if (active && authenticated) router.replace(destination());
    }).catch(() => {});
    return () => {active = false;};
  }, [router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = String(new FormData(event.currentTarget).get("token") ?? "").trim();
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await adminSignIn(token);
      router.replace(destination());
    } catch (reason) {
      const invalidToken = reason instanceof ApiError && reason.status === 401;
      setError({invalidToken, message: invalidToken ? "That admin token is incorrect."
        : reason instanceof ApiError ? reason.message : "Could not sign in. Try again."});
      setBusy(false);
    }
  }

  return <div className="admin-access">
    <section className="admin-access-panel" aria-labelledby="admin-access-title">
      <div className="admin-access-content">
        <h1 id="admin-access-title">Admin sign-in</h1>
        <p className="admin-access-description">Enter your admin token to open the operations workspace.</p>
        <form className="admin-access-form" onSubmit={submit} aria-busy={busy}>
          <label htmlFor="admin-token">Admin token</label>
          <div className="admin-access-input">
            <input id="admin-token" name="token" className={input} type={showToken ? "text" : "password"}
              autoComplete="current-password" autoCapitalize="none" spellCheck={false}
              required disabled={busy} aria-invalid={error?.invalidToken || undefined}
              aria-describedby={error ? "admin-access-error" : undefined} />
            <button type="button" className="admin-token-toggle" onClick={() => setShowToken(visible => !visible)}
              aria-label={showToken ? "Hide token" : "Show token"} aria-controls="admin-token" disabled={busy}>
              {showToken ? "Hide" : "Show"}
            </button>
          </div>
          {error && <p id="admin-access-error" role="alert" className="cm-notice" data-tone="red">{error.message}</p>}
          <button className={`${btnPrimary} admin-access-submit`} disabled={busy}>{busy ? "Signing in…" : "Sign in to admin"}</button>
        </form>
        <div className="admin-access-customer"><Link className="text-link" href="/dashboard">Go to customer sign-in</Link></div>
      </div>
    </section>
    <section className="admin-access-visual" aria-labelledby="dispatch-workspace-title">
      <Image src="/it-equipment-loading.webp" alt="" fill sizes="(max-width: 47.99rem) 1px, (max-width: 70rem) 49vw, 36rem" />
      <div className="admin-access-caption">
        <h2 id="dispatch-workspace-title">Dispatch workspace</h2>
        <p>Review transport requests and coordinate driver assignments from pickup through delivery.</p>
      </div>
    </section>
  </div>;
}
