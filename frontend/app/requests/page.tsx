"use client";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useState} from "react";
import {btnPrimary, Card, input} from "../../components/ui";
export default function Lookup() {
  const router = useRouter();
  const [ref, setRef] = useState("");
  const valid = /^CM-[A-Z0-9]{8}$/i.test(ref.trim());
  return <div className="tracking-layout">
    <header className="page-intro">
      <h1>Track a request</h1>
      <p>Look up a provider contact request to see its current status and update history.</p>
      <p className="page-intro-note">For requests made while signed in, open <Link className="text-link" href="/dashboard">your dashboard</Link>.</p>
    </header>
    <Card><form onSubmit={e => { e.preventDefault(); if (valid) router.push(`/requests/${ref.trim().toUpperCase()}`); }}>
      <label htmlFor="ref" className="font-medium">Request reference</label>
      <p id="ref-hint" className="mt-1 text-sm text-slate-600">Use the reference shown after you submitted the request.</p>
      <input id="ref" aria-describedby="ref-hint" className={`${input} mt-3 font-mono uppercase`} placeholder="CM-XXXXXXXX"
        autoCapitalize="characters" spellCheck={false} value={ref} onChange={e => setRef(e.target.value)} />
      <button className={`${btnPrimary} mt-3`} disabled={!valid}>Check status</button>
    </form><Link className="text-link mt-4 inline-block" href="/requests/tracking-demo">Try the shipment tracking demo</Link></Card>
  </div>;
}
