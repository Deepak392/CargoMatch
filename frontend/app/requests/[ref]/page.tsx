"use client";
import Link from "next/link";
import {useParams, useSearchParams} from "next/navigation";
import {Suspense, useCallback, useEffect, useState} from "react";
import {ApiError, confirmQuote, getRequest, type RequestStatus} from "../../../lib/api/client";
import {formatDate, STATUS_STEPS} from "../../../lib/format";
import {Badge, btnGhost, btnPrimary, Card, ErrorView, Loading} from "../../../components/ui";
import RequestHistory from "../../../components/RequestHistory";
import ShipmentLiveTracking from "../../../components/ShipmentLiveTracking";

function Status() {
  const {ref} = useParams<{ref: string}>();
  const isNew = useSearchParams().get("new") === "1";
  const [r, setR] = useState<RequestStatus | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [quoteBusy, setQuoteBusy] = useState(false);
  const [quoteError, setQuoteError] = useState("");
  const [acceptQuote, setAcceptQuote] = useState(false);
  const load = useCallback(() => { setError(null); getRequest(ref).then(setR).catch(setError); }, [ref]);
  useEffect(load, [load]);
  const finished = r?.status === "PROVIDER_DECLINED" || r?.status === "CLOSED";
  useEffect(() => {
    if (finished) return;
    let active = true;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      getRequest(ref).then(result => {
        if (active) setR(previous => previous && previous.reference === result.reference &&
          previous.history.length > result.history.length ? previous : result);
      }).catch(() => {});
    }, 15000);
    return () => {active = false; window.clearInterval(timer);};
  }, [ref, finished]);
  if (error) return <ErrorView error={error} retry={load} />;
  if (!r) return <Loading />;
  const reached = new Set(r.history.map(h => h.status));
  const terminal = r.status === "PROVIDER_DECLINED" || r.status === "CLOSED";

  async function bookQuote() {
    if (!acceptQuote) return;
    setQuoteBusy(true);
    setQuoteError("");
    try {setR(await confirmQuote(ref)); setAcceptQuote(false);}
    catch (reason) {setQuoteError(reason instanceof ApiError ? reason.message : "Could not confirm the booking.");}
    finally {setQuoteBusy(false);}
  }
  return <div className="mx-auto max-w-2xl space-y-6">
    {isNew && <div role="status" className="cm-notice" data-tone="green">
      <p className="font-semibold">Request submitted.</p><p className="text-sm">Keep this reference to check progress: <span className="font-mono font-bold">{r.reference}</span></p></div>}
    <div className="flex flex-wrap items-center justify-between gap-2"><h1 className="text-3xl font-bold font-mono">{r.reference}</h1>
      <span aria-live="polite"><Badge tone={terminal ? "slate" : "teal"}>{r.status_label}</Badge></span></div>
    {r.dispatch_progress && <p role="status" className="cm-notice" data-tone="green">
      {{pickup: "Driver assigned. Pickup is the next stop.", delivery: "Shipment picked up. Delivery is the next stop.",
        delivered: "The dispatch desk marked this shipment delivered."}[r.dispatch_progress]}
    </p>}
    <ShipmentLiveTracking key={r.reference} reference={r.reference} />
    {r.provider_reply && <Card className="space-y-2">
      <h2 className="text-lg font-bold">Provider response</h2>
      <p>{r.provider_reply.note}</p>
      {r.provider_reply.quote_inr && <p>Quote ₹{r.provider_reply.quote_inr.toLocaleString("en-IN")}</p>}
      {r.provider_reply.available_from && <p>Available from {formatDate(r.provider_reply.available_from)}</p>}
      {r.can_confirm_quote && <div className="space-y-2">
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={acceptQuote}
          disabled={quoteBusy} onChange={event => setAcceptQuote(event.target.checked)} /> I accept the provider quote.</label>
        <button className={btnPrimary} disabled={!acceptQuote || quoteBusy} onClick={() => void bookQuote()}>Confirm booking</button>
      </div>}
      {quoteError && <p role="alert">{quoteError}</p>}
    </Card>}
    <Card>
      <ol className="flex flex-wrap gap-2" aria-label="Progress">{STATUS_STEPS.map((s, i) => <li key={s} className="flex items-center gap-2 text-sm">
        <span className={`grid h-6 w-6 place-items-center rounded-full text-xs ${reached.has(s) ? "bg-brand text-white" : "bg-slate-200"}`}>{i + 1}</span>
        <span className={reached.has(s) ? "font-medium" : "text-slate-500"}>{r.history.find(h => h.status === s)?.label ?? s.replace(/_/g, " ").toLowerCase()}</span>
        {i < STATUS_STEPS.length - 1 && <span className="text-slate-300">→</span>}</li>)}</ol>
      {terminal && <p className="mt-3 text-sm text-slate-700">This request is {r.status_label.toLowerCase()}.</p>}
    </Card>
    <RequestHistory history={r.history} />
    <Card><dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 break-words text-sm">
      <dt className="text-slate-500">Provider</dt><dd>{r.provider_id} {r.provider_outcome === "unconfirmed" && <Badge tone="amber">Unconfirmed</Badge>}</dd>
      <dt className="text-slate-500">Contact</dt><dd>{r.contact ? Object.values(r.contact).join(" · ") : "none given"}</dd>
    </dl><p className="mt-3 text-xs text-slate-500">{r.notes.join(" ")}</p></Card>
    <div className="flex gap-2"><button className={btnGhost} onClick={load}>Refresh</button><Link className={btnGhost} href={`/results/${r.run_id}`}>Back to results</Link></div>
  </div>;
}
export default function StatusPage() { return <Suspense fallback={<Loading />}><Status /></Suspense>; }
