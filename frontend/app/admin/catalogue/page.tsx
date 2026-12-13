"use client";

import {useEffect, useState, type FormEvent} from "react";
import {addCatalogueSource, addFleetVehicle, ApiError, getCatalogueReview, getReference, saveCatalogueReview,
  type CatalogueReview, type Code} from "../../../lib/api/client";
import {btnPrimary, Card, DataStatusBadge, input, Loading} from "../../../components/ui";
import {codeLabel} from "../../../lib/format";

const specifications = [
  ["payload_kg", "Payload (kg)", 35000],
  ["cargo_len_cm", "Cargo length (cm)", 2500],
  ["cargo_wid_cm", "Cargo width (cm)", 500],
  ["cargo_hgt_cm", "Cargo height (cm)", 600],
] as const;

export default function CatalogueAdmin() {
  const [rows, setRows] = useState<CatalogueReview[]>([]);
  const [categories, setCategories] = useState<Code[]>([]);
  const [id, setId] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const provider = rows.find(row => row.provider_id === id);

  useEffect(() => {
    Promise.all([getCatalogueReview(), getReference<Code>("vehicles")]).then(([list, types]) => {
      setRows(list);
      setCategories(types);
      setId(list[0]?.provider_id ?? "");
    }).catch(reason => setError(reason instanceof ApiError ? reason.message : "Could not load the catalogue."));
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>, kind: "review" | "fleet" | "source") {
    event.preventDefault();
    if (!provider) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    setBusy(true);
    setNotice("");
    setError("");
    try {
      if (kind === "fleet") {
        const result = await addFleetVehicle(id, {vehicle_category: values.get("vehicle_category"),
          confirmation: values.get("confirmation"), enclosed: values.get("enclosed"),
          ...Object.fromEntries(specifications.map(([key]) => [key, Number(values.get(key))]))});
        form.reset();
        setNotice("Confirmed vehicle added to the Dispatch Desk. Vehicle ID " + result.vehicle_id);
      } else if (kind === "source") {
        await addCatalogueSource(id, {title: values.get("title"), url: values.get("url")});
        form.reset();
        setNotice("Public source added to the provider profile.");
      } else {
        setRows(await saveCatalogueReview(id, {description: values.get("description"), record_status: values.get("record_status")}));
        setNotice("Provider record saved.");
      }
    } catch (reason) {setError(reason instanceof ApiError ? reason.message : "Could not save the catalogue record.");}
    finally {setBusy(false);}
  }

  return <div className="space-y-5">
    <h1 className="text-3xl font-bold">Provider catalogue</h1>
    {error && <p className="cm-notice" data-tone="red" role="alert">{error}</p>}
    {notice && <p className="cm-notice" data-tone="green" role="status">{notice}</p>}
    {!provider && !error && <Loading label="Loading providers…" />}
    {provider && <>
      <label className="block max-w-md text-sm font-semibold">Provider<select className={input} value={id} disabled={busy}
        onChange={event => {setId(event.target.value); setNotice(""); setError("");}}>
        {rows.map(row => <option key={row.provider_id} value={row.provider_id}>{row.name}</option>)}
      </select></label>
      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <div className="mb-4 flex flex-wrap items-center gap-3"><h2 className="text-xl font-bold">Review listing</h2><DataStatusBadge status={provider.data_status} /></div>
          <form key={id} onSubmit={event => void submit(event, "review")}><fieldset className="space-y-3" disabled={busy}>
            <label className="block text-sm">Description<textarea className={input} name="description" required maxLength={500} defaultValue={provider.description} /></label>
            <label className="block text-sm">Listing status<select className={input} name="record_status" defaultValue={provider.record_status}>
              {["active", "pending_review", "inactive"].map(status => <option key={status} value={status}>{codeLabel(status)}</option>)}
            </select></label>
            <button className={btnPrimary}>Save provider review</button>
          </fieldset></form>
        </Card>
        <Card>
          <h2 className="mb-3 text-xl font-bold">Add confirmed vehicle</h2>
          <form key={id} onSubmit={event => void submit(event, "fleet")}><fieldset className="space-y-3" disabled={busy || provider.record_status !== "active"}>
            <label className="block text-sm">Category<select name="vehicle_category" className={input} required>
              {categories.map(type => <option key={type.code} value={type.code}>{type.label || codeLabel(type.code)}</option>)}
            </select></label>
            <label className="block text-sm">Enclosed<select className={input} name="enclosed"><option value="yes">Yes</option><option value="no">No</option></select></label>
            <div className="grid gap-3 sm:grid-cols-2">{specifications.map(([key, label, max]) =>
              <label key={key} className="text-sm">{label}<input className={input} name={key} type="number" required min="0.01" max={max} step="any" /></label>)}</div>
            <label className="block text-sm">Operator confirmation note<textarea className={input} name="confirmation" required minLength={12} maxLength={500} /></label>
            <button className={btnPrimary}>Add vehicle</button>
          </fieldset></form>
        </Card>
      </div>
      <Card>
        <h2 className="mb-3 text-xl font-bold">Add public source</h2>
        <form key={id} onSubmit={event => void submit(event, "source")}><fieldset className="space-y-3" disabled={busy}>
          <label className="block text-sm">Source title<input className={input} name="title" required minLength={3} maxLength={200} /></label>
          <label className="block text-sm">Public source URL<input className={input} name="url" required type="url" /></label>
          <button className={btnPrimary}>Add source</button>
        </fieldset></form>
      </Card>
    </>}
  </div>;
}
