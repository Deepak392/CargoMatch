"use client";
import Link from "next/link";
import {useRouter, useSearchParams} from "next/navigation";
import {Suspense, useCallback, useEffect, useState} from "react";
import {createRequest, getRun, type Run} from "../../lib/api/client";
import {reasonLabel} from "../../lib/format";
import {btnPrimary, Card, DataStatusBadge, Empty, ErrorView, input, Loading, SyntheticBanner} from "../../components/ui";

function RequestForm() {
  const params = useSearchParams();
  const router = useRouter();
  const runId = params.get("run") ?? "", providerId = params.get("provider") ?? "";
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [contact, setContact] = useState({name: "", email: "", phone: ""});
  const [consent, setConsent] = useState(false);
  const [ack, setAck] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (runId) getRun(runId).then(setRun).catch(setError); }, [runId]);
  useEffect(load, [load]);

  if (!runId || !providerId) return <Empty title="Start from a provider on a results page." />;
  if (!run && error) return <ErrorView error={error} retry={load} />;
  if (!run) return <Loading />;
  const eligible = run.eligible.find(e => e.provider_id === providerId);
  const unconfirmed = run.unconfirmed.find(e => e.provider_id === providerId);
  const entry = eligible ?? unconfirmed;
  if (!entry) return <Empty title="This provider cannot be requested for this shipment.">It failed a hard requirement or is not part of this search.</Empty>;
  const hasContact = Object.values(contact).some(v => v.trim());

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError(null);
    const c = Object.fromEntries(Object.entries(contact).filter(([, v]) => v.trim()).map(([k, v]) => [k, v.trim()]));
    try {
      const r = await createRequest({run_id: runId, provider_id: providerId, contact: hasContact ? c : null, consent,
        note: note.trim() || null, acknowledge_unconfirmed: ack});
      router.push(`/requests/${r.reference}?new=1`);
    } catch (err) { setError(err); setBusy(false); }
  }
  return <div className="mx-auto max-w-2xl space-y-6">
    <Link href={`/results/${runId}`} className="text-sm text-brand underline">← Back to results</Link>
    <h1 className="text-3xl font-bold">Request provider contact</h1>
    {run.mode === "synthetic" && <SyntheticBanner />}
    <Card>
      <div className="flex items-center justify-between"><span className="text-lg font-bold">{entry.name}</span><DataStatusBadge status={entry.data_status} /></div>
      {eligible && <p className="mt-1 text-sm text-slate-600">Rank {eligible.rank} in this search · {eligible.band}</p>}
      {unconfirmed && <div className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
        <p className="font-semibold">Unconfirmed provider — these requirements are not documented:</p>
        <ul className="mt-1 list-disc pl-5">{unconfirmed.reasons.map(r => <li key={r}>{reasonLabel(r)}</li>)}</ul></div>}
    </Card>
    <form onSubmit={submit} className="space-y-4">
      <Card>
        <h2 className="font-bold">Your contact details (optional)</h2>
        <p className="text-sm text-slate-600">Only needed if you want the coordinator to reach you. Shown masked on the status page.</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <input className={input} aria-label="Name" placeholder="Name" maxLength={80} value={contact.name} onChange={e => setContact({...contact, name: e.target.value})} />
          <input className={input} aria-label="Email" placeholder="Email" type="email" maxLength={120} value={contact.email} onChange={e => setContact({...contact, email: e.target.value})} />
          <input className={input} aria-label="Phone" placeholder="Phone" type="tel" maxLength={20} value={contact.phone} onChange={e => setContact({...contact, phone: e.target.value})} />
        </div>
        {hasContact && <label className="mt-3 flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />
          I agree that these details are stored for this request only.</label>}
        <label className="mt-4 block text-sm font-medium">Note (optional)
          <textarea className={`${input} mt-1`} rows={2} maxLength={500} value={note} onChange={e => setNote(e.target.value)} placeholder="Anything the provider should know" /></label>
      </Card>
      {unconfirmed && <label className="flex gap-2 text-sm"><input type="checkbox" checked={ack} onChange={e => setAck(e.target.checked)} />
        I understand this provider has undocumented requirements and I will verify them directly.</label>}
      <p className="text-sm text-slate-600">This records a request for contact. It is not a booking and no price is agreed.</p>
      {error ? <ErrorView error={error} /> : null}
      <button className={btnPrimary} disabled={busy || (hasContact && !consent) || (!!unconfirmed && !ack)}>{busy ? "Submitting…" : "Submit request"}</button>
    </form>
  </div>;
}
export default function RequestPage() { return <Suspense fallback={<Loading />}><RequestForm /></Suspense>; }
