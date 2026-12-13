"use client";

import Link from "next/link";
import {usePathname} from "next/navigation";
import {publicDemo} from "../lib/publicDemo";
import SiteHeader from "./SiteHeader";
import Wordmark from "./Wordmark";

export default function Shell({children}: {children: React.ReactNode}) {
  const pathname = usePathname();
  if (pathname === "/driver/check-in") return <div className="site-shell">
    <header className="site-header"><div className="site-nav">
      <Wordmark linked={false} />
    </div></header>
    <main className="site-main">{children}</main>
  </div>;

  if (pathname === "/admin/login") return <div className="site-shell admin-access-shell">
    <header className="site-header">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <div className="admin-access-header">
        <div className="admin-access-brand">
          <Wordmark />
          <span>Operations</span>
        </div>
        <Link className="admin-home-link" href="/">Back to CargoMatch</Link>
      </div>
    </header>
    <main id="main-content" tabIndex={-1} className="site-main admin-access-main">{children}</main>
  </div>;

  return <div className="site-shell">
    <SiteHeader />
    <main id="main-content" tabIndex={-1} className="site-main">
      {publicDemo && pathname === "/ship" && <p className="cm-notice mb-4">Public demo. Use sample shipment details and omit personal information.</p>}
      {children}
    </main>
    <footer className="site-footer">
      <div className="site-footer-inner">
        <div className="site-footer-grid">
          <div>
            <Wordmark />
            <p className="site-footer-description">Find specialist providers for local and intercity shipments in India.</p>
          </div>
          <nav aria-label="Shipment tools" className="site-footer-links">
            <h2>Shipment tools</h2>
            <Link href="/ship">Start a shipment search</Link>
            <Link href="/providers">Provider directory</Link>
            {publicDemo ? <Link href="/requests/tracking-demo">Try the tracking demo</Link> : <>
              <Link href="/requests">Track a contact request</Link>
              <Link href="/dashboard">My dashboard</Link>
            </>}
          </nav>
          <nav aria-label="Guides and status" className="site-footer-links">
            <h2>Guides and status</h2>
            <Link href="/about">About CargoMatch</Link>
            <Link href="/how-it-works">Shipment guide</Link>
            <Link href="/coverage">City and route coverage</Link>
            <Link href="/status">System status</Link>
          </nav>
        </div>
        <p className="site-footer-bottom">
          Built with <span className="site-footer-heart" role="img" aria-label="love">&#9829;</span> in Chennai, India.
          <br />
          Part of the Sai University Capstone Project.
        </p>
      </div>
    </footer>
  </div>;
}
