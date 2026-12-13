"use client";

import Link from "next/link";
import {useEffect, useState, type FormEvent} from "react";
import RequestHistory from "../../../components/RequestHistory";
import {Badge, btnGhost, btnPrimary, Card, input} from "../../../components/ui";
import {ApiError, changeRequestStatus, getAdminRequest, getAdminRequestQueue, inviteProvider, type AdminRequestQueue, type RequestStatus} from "../../../lib/api/client";
import {codeLabel, formatDate} from "../../../lib/format";

export default function AdminRequestsPage() {
  const [reference, setReference] = useState("");
  const [request, setRequest] = useState<RequestStatus | null>(null);
  const [status, setStatus] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [queue, setQueue] = useState<AdminRequestQueue | null>(null);
  const [filter, setFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [queueError, setQueueError] = useState("");
  const [providerLink, setProviderLink] = useState("");
  const needsEvidence = status === "PROVIDER_ACCEPTED" || status === "BOOKING_CONFIRMED";

  function reset() {
    setRequest(null);
    setStatus("");
    setNote("");
    setError("");
    setMessage("");
    setProviderLink("");
  }

  useEffect(() => {
    let active = true;
    setQueueError("");
    setQueue(null);
    getAdminRequestQueue(filter, offset).then(value => {if (active) setQueue(value);})
      .catch(reason => {if (active) setQueueError(reason instanceof ApiError ? reason.message : "Could not load the queue.");});
    return () => {active = false;};
  }, [filter, offset, revision]);

  async function openRequest(value: string) {
    setReference(value);
    reset();
    setBusy(true);
    try {
      setRequest(await getAdminRequest(value));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the request.");
    } finally {
      setBusy(false);
    }
  }

  async function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!request || !status || (needsEvidence && note.trim().length < 10)) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const updated = await changeRequestStatus(request.reference, status, note);
      setRequest(updated);
      setStatus("");
      setNote("");
      setMessage(`Status updated to ${updated.status_label}.`);
      setRevision(current => current + 1);
    } catch (err) {
      if (err instanceof ApiError && err.code === "INVALID_TRANSITION") {
        try {
          setRequest(await getAdminRequest(request.reference));
          setStatus("");
          setError("The status changed while you were editing. Choose an available status and try again.");
        } catch {
          reset();
          setError("The status changed while you were editing. Look up the request again before updating it.");
        }
      } else {
        setError(err instanceof ApiError ? err.message : "Could not update the request.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function createLink() {
    if (!request) return;
    setBusy(true);
    setError("");
    try {
      const result = await inviteProvider(request.reference);
      setProviderLink(window.location.origin + "/provider-response#" + result.token);
      setRequest(await getAdminRequest(request.reference));
      setRevision(current => current + 1);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Could not create the link.");
    } finally {setBusy(false);}
  }

  return <div className="space-y-6">
    <h1 className="text-3xl font-bold">Manage transport requests</h1>
    <Card className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-xl font-bold">Contact-request queue</h2>
        <label className="text-sm font-semibold">Filter by status
          <select className={input} value={filter} onChange={event => {setFilter(event.target.value); setOffset(0);}}>
            <option value="">All requests</option>
            {["SUBMITTED", "UNDER_REVIEW", "PROVIDER_ACCEPTED", "BOOKING_CONFIRMED", "PROVIDER_DECLINED", "CLOSED"].map(value =>
              <option key={value} value={value}>{codeLabel(value)}</option>)}
          </select>
        </label>
      </div>
      {queueError ? <p role="alert">{queueError}</p> : !queue ? <p role="status">Loading requests…</p> :
        queue.items.length === 0 ? <p className="text-sm text-slate-600">No requests in this view.</p> :
          <div className="cm-table-wrap"><table className="cm-table text-sm">
            <thead><tr><th>Request</th><th>Provider</th><th>Status</th><th>Updated</th></tr></thead>
            <tbody>{queue.items.map(item => <tr key={item.reference}>
              <td><button className="text-link" onClick={() => void openRequest(item.reference)} disabled={busy}>{item.reference}</button></td>
              <td>{item.provider_name || item.provider_id}</td><td>{item.status_label}</td><td>{formatDate(item.updated_at)}</td>
            </tr>)}</tbody>
          </table></div>}
      <div className="flex flex-wrap gap-2">
        <button className={btnGhost} onClick={() => setRevision(current => current + 1)}>Refresh queue</button>
        {offset > 0 && <button className={btnGhost} onClick={() => setOffset(Math.max(0, offset - 25))}>Previous page</button>}
        {queue?.next_offset != null && <button className={btnGhost} onClick={() => setOffset(queue.next_offset!)}>Next page</button>}
      </div>
    </Card>
    <Card>
      <form onSubmit={event => {event.preventDefault(); void openRequest(reference);}} className="space-y-4">
        <fieldset disabled={busy}>
          <label className="space-y-1 text-sm font-medium">
            <span>Request reference</span>
            <input className={input} required maxLength={11} placeholder="CM-XXXXXXXX" value={reference}
              onChange={event => {setReference(event.target.value.trim().toUpperCase()); reset();}} />
          </label>
        </fieldset>
        <button className={btnPrimary} disabled={busy}>Look up request</button>
      </form>
    </Card>
    {busy && <p role="status" className="text-sm text-slate-600">Working…</p>}
    {error && <p role="alert" className="cm-notice" data-tone="red">{error}</p>}
    {message && <p role="status" className="cm-notice" data-tone="green">{message}</p>}
    {request && <>
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-mono text-xl font-bold">{request.reference}</h2>
          <Badge tone="teal">{request.status_label}</Badge>
        </div>
        {["SUBMITTED", "UNDER_REVIEW"].includes(request.status) &&
          <button className={btnGhost} onClick={() => void createLink()} disabled={busy}>Create private provider link</button>}
        {providerLink && <label className="block text-sm">Private provider link (valid for two days)
          <input className={input} readOnly value={providerLink} onFocus={event => event.currentTarget.select()} /></label>}
        {request.provider_reply?.quote_inr && <p>Provider quote ₹{request.provider_reply.quote_inr.toLocaleString("en-IN")}</p>}
        {request.provider_reply?.available_from && <p>Available from {formatDate(request.provider_reply.available_from)}</p>}
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <p>Provider {request.provider_id}</p>
          {["PROVIDER_ACCEPTED", "BOOKING_CONFIRMED"].includes(request.status) &&
            <Link className={btnPrimary} href={`/admin/dispatch?reference=${encodeURIComponent(request.reference)}#prepare-shipment`}>Prepare dispatch</Link>}
          <Link className={btnGhost} href={`/requests/${request.reference}`}>View requester status</Link>
        </div>
        {request.next_statuses.length > 0 ? <form onSubmit={update}>
          <fieldset disabled={busy} className="space-y-4">
            <label className="block space-y-1 text-sm font-medium">
              <span>Next status</span>
              <select className={input} value={status} onChange={event => setStatus(event.target.value)} required>
                <option value="">Choose a status</option>
                {request.next_statuses.map(option => <option key={option} value={option}>{codeLabel(option)}</option>)}
              </select>
            </label>
            <div>
              <label htmlFor="status-note" className="text-sm font-medium">
                {needsEvidence ? "Evidence note (required)" : "Status note (optional)"}
              </label>
              <p id="status-note-help" className="mb-1 text-sm text-slate-600">
                {needsEvidence && "Describe how you confirmed this (at least 10 characters). "}
                The requester can see this note.
              </p>
              <textarea id="status-note" className={input} rows={3} maxLength={500} required={needsEvidence}
                aria-describedby="status-note-help" value={note} onChange={event => setNote(event.target.value)} />
            </div>
            <button className={btnPrimary} disabled={busy || !status || (needsEvidence && note.trim().length < 10)}>
              Update status
            </button>
          </fieldset>
        </form> : <p className="text-sm text-slate-600">This request is closed.</p>}
      </Card>
      <RequestHistory history={request.history} />
    </>}
  </div>;
}
