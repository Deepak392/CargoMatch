"use client";
import {useRouter} from "next/navigation";
import {useState} from "react";
import {btnPrimary, Card, input} from "../../components/ui";
export default function Lookup() {
  const router = useRouter();
  const [ref, setRef] = useState("");
  const valid = /^CM-[A-Z0-9]{8}$/i.test(ref.trim());
  return <div className="mx-auto max-w-md space-y-4">
    <h1 className="text-3xl font-bold">Track a request</h1>
    <Card><form onSubmit={e => { e.preventDefault(); if (valid) router.push(`/requests/${ref.trim().toUpperCase()}`); }}>
      <label htmlFor="ref" className="font-medium">Request reference</label>
      <input id="ref" className={`${input} mt-2 font-mono uppercase`} placeholder="CM-XXXXXXXX" value={ref} onChange={e => setRef(e.target.value)} />
      <button className={`${btnPrimary} mt-3`} disabled={!valid}>Check status</button>
    </form></Card>
  </div>;
}
