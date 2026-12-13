"use client";

import {useEffect, useState, type FormEvent} from "react";
import {btnPrimary, Card, input, ErrorView, Loading} from "../../components/ui";
import {providerResponse, type ProviderInvitation, type ProviderReply} from "../../lib/api/client";
import {codeLabel} from "../../lib/format";

export default function ProviderResponse() {
  const [token, setToken] = useState("");
  const [request, setRequest] = useState<ProviderInvitation | null>(null);
  const [decision, setDecision] = useState<ProviderReply["decision"]>("accept");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    const secret = window.location.hash.slice(1);
    setToken(secret);
    providerResponse(secret).then(setRequest).catch(setError);
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const quote = decision === "accept" ? String(form.get("quote") ?? "") : "";
    const availability = decision === "accept" ? String(form.get("availability") ?? "") : "";
    const note = String(form.get("note") ?? "").trim();
    setBusy(true);
    setError(null);
    try {
      const reply = {decision, note, quote_inr: quote ? Number(quote) : null, available_from: availability || null};
      await providerResponse(token, reply);
      setRequest(previous => previous && {...previous, can_reply: false, response: reply});
      window.history.replaceState(null, "", window.location.pathname);
      setToken("");
    } catch (reason) {setError(reason);}
    finally {setBusy(false);}
  }

  return <div className="mx-auto max-w-2xl space-y-5">
    <header className="page-intro"><h1>Respond to shipment request</h1></header>
    {error ? <ErrorView error={error} /> : null}
    {!request && !error && <Loading />}
    {request && <Card className="space-y-4">
      <h2 className="text-xl font-bold">{request.provider} · {request.reference}</h2>
      <p>{codeLabel(request.shipment.cargo_category)} · {request.shipment.quantity} item(s) · {request.shipment.total_weight_kg} kg</p>
      <p>{codeLabel(request.shipment.pickup_locality_id)} → {codeLabel(request.shipment.destination_locality_id)}</p>
      {request.shipment.dimensions_cm && <p>Packed dimensions {request.shipment.dimensions_cm.join(" × ")} cm</p>}
      {request.shipment.required_capabilities.length > 0 && <p>Required handling {request.shipment.required_capabilities.map(codeLabel).join(", ")}</p>}
      {request.can_reply ? <form className="space-y-3" onSubmit={submit}>
        <label className="block text-sm">Decision<select className={input} value={decision} onChange={event => setDecision(event.target.value as ProviderReply["decision"])}>
          <option value="accept">Accept request</option><option value="decline">Decline request</option>
        </select></label>
        {decision === "accept" && <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm">Quote in INR (optional)<input type="number" name="quote" className={input} min={1} max={100000000} /></label>
          <label className="text-sm">Available from (optional)<input type="date" name="availability" className={input} /></label>
        </div>}
        <label className="block text-sm">Details for the customer<textarea required minLength={10} maxLength={500} className={input} name="note" /></label>
        <button className={btnPrimary} disabled={busy}>Submit response</button>
      </form> : <p role="status">{request.response ? "Your response was recorded." : "This request is closed to provider responses."}</p>}
    </Card>}
  </div>;
}
