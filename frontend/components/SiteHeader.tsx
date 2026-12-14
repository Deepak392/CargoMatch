"use client";

import Link from "next/link";
import {usePathname} from "next/navigation";
import {useEffect, useRef, useState} from "react";
import {getAccountSession} from "../lib/api/client";
import {adminLoginAvailable, publicDemo} from "../lib/publicDemo";
import Wordmark from "./Wordmark";

const NAV_LINKS = [
  {href: "/how-it-works", label: "How it works"},
  {href: "/coverage", label: "Coverage"},
  {href: "/providers", label: "Providers"},
  {href: "/about", label: "About"},
];

export default function SiteHeader() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [accountsAvailable, setAccountsAvailable] = useState(!publicDemo);
  const menuButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let ignore = false;
    getAccountSession().then(session => {
      if (ignore) return;
      setSignedIn(Boolean(session.user));
      setAccountsAvailable(!publicDemo || session.google_enabled || Boolean(session.user));
    }).catch(() => {});
    return () => { ignore = true; };
  }, [path]);
  const close = () => setOpen(false);
  const current = (href: string) => path === href || path.startsWith(href + "/") ? "page" : undefined;

  return <header className="site-header">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <nav aria-label="Main" className="site-nav" onKeyDown={event => {
      if (open && event.key === "Escape") { close(); menuButton.current?.focus(); }
    }}>
      <Wordmark onClick={close} />
      <button ref={menuButton} type="button" className="nav-toggle" onClick={() => setOpen(value => !value)}
        aria-expanded={open} aria-controls="site-navigation">
        <span aria-hidden="true" className="nav-toggle-icon" />{open ? "Close menu" : "Menu"}
      </button>
      <div id="site-navigation" className="site-links" data-open={open}>
        <div className="site-links-main">
          {NAV_LINKS.map(link => <Link key={link.href} href={link.href} aria-current={current(link.href)}
            onClick={close}>{link.label}</Link>)}
        </div>
        <div className="site-links-actions">
          {publicDemo
            ? <Link href="/requests/tracking-demo" aria-current={current("/requests/tracking-demo")} onClick={close}>Tracking demo</Link>
            : <Link href="/requests" aria-current={current("/requests")} onClick={close}>Track request</Link>}
          {accountsAvailable && <Link href="/dashboard" aria-current={current("/dashboard")} onClick={close}>{signedIn ? "Dashboard" : "Sign in"}</Link>}
          {adminLoginAvailable && <Link className="site-admin-login" href="/admin/login" aria-current={current("/admin/login")} onClick={close}>Log in as admin</Link>}
          <Link className="cm-button cm-button-primary site-nav-cta" href="/ship" aria-current={current("/ship")} onClick={close}>
            New search <span aria-hidden="true">↗</span>
          </Link>
        </div>
      </div>
    </nav>
  </header>;
}
