"use client";
import {useRouter, useSearchParams} from "next/navigation";
import {Suspense, useEffect, useMemo, useState} from "react";
import {ApiError, clean, getReference, parseShipment, recommend, saveShipment, type Code, type Locality, type ParseResult, type ShipmentFields} from "../../lib/api/client";
import {codeLabel} from "../../lib/format";
import {Badge, btnGhost, btnPrimary, Card, ErrorView, input, Loading} from "../../components/ui";

type Ref = {cargo: (Code & {in_scope?: boolean})[]; capabilities: Code[]; localities: Locality[]};
const EMPTY: ShipmentFields = {cargo_category: null, quantity: null, unit_weight_kg: null, total_weight_kg: null, dimensions_cm: null,
  pickup_locality_id: null, destination_locality_id: null, fragility: null, declared_value_band: null, declared_value_inr: null,
  time_window_text: null, required_capabilities: [], preferred_capabilities: []};
const num = (v: string) => (v.trim() === "" ? null : Number(v));

function ShipInner() {
  const router = useRouter();
  const params = useSearchParams();
  const [text, setText] = useState(params.get("text") ?? "");
  const [fields, setFields] = useState<ShipmentFields>(EMPTY);
  const [edited, setEdited] = useState<Set<keyof ShipmentFields>>(new Set());
  const [result, setResult] = useState<ParseResult | null>(null);
  const [ref, setRef] = useState<Ref | null>(null);
  const [mode, setMode] = useState<"synthetic" | "real">("synthetic");
  const [busy, setBusy] = useState<"" | "parse" | "search">("");
  const [error, setError] = useState<unknown>(null);
  const [dimDraft, setDimDraft] = useState<string[]>(["", "", ""]);

  useEffect(() => {
    Promise.all([getReference<Code>("cargo"), getReference<Code>("capabilities"), getReference<Locality>("localities")])
      .then(([cargo, capabilities, localities]) => setRef({cargo, capabilities, localities})).catch(setError);
  }, []);
  useEffect(() => { if (params.get("text")) interpret(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);

  // Only fields the user changed by hand are sent as overrides; the rest come from the text.
  const overrides = useMemo(() => Object.fromEntries([...edited].map(k => [k, fields[k]])) as Partial<ShipmentFields>, [edited, fields]);
  function set<K extends keyof ShipmentFields>(k: K, v: ShipmentFields[K]) {
    setFields(f => ({...f, [k]: v})); setEdited(e => new Set(e).add(k));
  }
  async function interpret() {
    setBusy("parse"); setError(null);
    try { const r = await parseShipment(text, clean(overrides)); setResult(r); setFields(r.shipment);
      if (r.shipment.dimensions_cm) setDimDraft(r.shipment.dimensions_cm.map(String)); }
    catch (e) { setError(e); } finally { setBusy(""); }
  }
  async function search() {
    setBusy("search"); setError(null);
    try {
      const saved = await saveShipment(text, clean(overrides));
      const run = await recommend(saved.shipment_id, mode);
      router.push(`/results/${run.run_id}`);
    } catch (e) {
      if (e instanceof ApiError && e.code === "SHIPMENT_NOT_VALIDATED") await interpret(); else setError(e);
      setBusy("");
    }
  }
  const toggleCap = (list: "required_capabilities" | "preferred_capabilities", code: string) => {
    const other = list === "required_capabilities" ? "preferred_capabilities" : "required_capabilities";
    const cur = fields[list];
    set(list, cur.includes(code) ? cur.filter(c => c !== code) : [...cur, code]);
    if (fields[other].includes(code)) set(other, fields[other].filter(c => c !== code));
  };
  // Draft strings so partially-entered sizes are not lost; the field is set only when all three are positive.
  const dims = dimDraft;
  const setDim = (i: number, v: string) => {
    const d = [...dimDraft]; d[i] = v; setDimDraft(d);
    const n = d.map(num);
    set("dimensions_cm", n.every(x => x !== null && x > 0) ? n as [number, number, number] : null);
  };
  const validated = result?.status === "validated";

  return <div className="space-y-6">
    <div><h1 className="text-3xl font-bold">Describe your shipment</h1>
      <p className="mt-1 text-slate-600">Write it in your own words, then check and correct the details below.</p></div>
    <Card>
      <label htmlFor="text" className="font-medium">Description</label>
      <textarea id="text" rows={3} className={`${input} mt-2`} value={text} onChange={e => setText(e.target.value)}
        placeholder="e.g. Move 3 monitors from T. Nagar to Velachery tomorrow morning, shock protection required." />
      <button className={`${btnPrimary} mt-3`} onClick={interpret} disabled={busy !== "" || (!text.trim() && edited.size === 0)}>
        {busy === "parse" ? "Reading…" : "Interpret"}</button>
    </Card>
    {error ? <ErrorView error={error} retry={() => setError(null)} /> : null}
    {!ref && !error && <Loading label="Loading reference data…" />}
    {ref && <Card>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-bold">Shipment details</h2>
        {result && <Badge tone={validated ? "green" : result.status === "out_of_scope" ? "red" : "amber"}>
          {validated ? "Ready to search" : result.status === "out_of_scope" ? "Out of scope" : "Needs details"}</Badge>}
      </div>
      {result && result.clarifications.length > 0 && <ul aria-live="polite" className="mt-3 list-disc rounded-lg bg-amber-50 py-2 pl-8 pr-3 text-sm text-amber-900">
        {[...new Set(result.clarifications)].map(c => <li key={c}>{c}</li>)}</ul>}
      {result && result.warnings.length > 0 && <ul className="mt-2 list-disc pl-6 text-sm text-slate-600">{result.warnings.map(w => <li key={w}>{w}</li>)}</ul>}
      {result && result.out_of_scope_codes.length > 0 && <p className="mt-2 text-sm text-rose-800">CargoMatch covers IT equipment only; not supported: {result.out_of_scope_codes.map(codeLabel).join(", ")}.</p>}

      <div className="mt-5 grid gap-4 md:grid-cols-3">
        <Field label="Cargo type"><select className={input} value={fields.cargo_category ?? ""} onChange={e => set("cargo_category", e.target.value || null)}>
          <option value="">Select…</option>{ref.cargo.filter(c => c.in_scope !== false).map(c => <option key={c.code} value={c.code}>{c.label ?? codeLabel(c.code)}</option>)}</select></Field>
        <Field label="Quantity"><input type="number" min={1} className={input} value={fields.quantity ?? ""} onChange={e => set("quantity", num(e.target.value))} /></Field>
        <Field label="Total weight (kg)"><input type="number" min={0} step="any" className={input} value={fields.total_weight_kg ?? ""} onChange={e => set("total_weight_kg", num(e.target.value))} /></Field>
        <Field label="Pickup locality"><LocalitySelect value={fields.pickup_locality_id} list={ref.localities} onChange={v => set("pickup_locality_id", v)} /></Field>
        <Field label="Delivery locality"><LocalitySelect value={fields.destination_locality_id} list={ref.localities} onChange={v => set("destination_locality_id", v)} /></Field>
        <Field label="Packed size per item (L × W × H cm)"><div className="flex gap-2">{[0, 1, 2].map(i =>
          <input key={i} aria-label={["Length", "Width", "Height"][i]} type="number" min={1} className={input} value={dims[i]} onChange={e => setDim(i, e.target.value)} />)}</div></Field>
        <Field label="When"><input className={input} value={fields.time_window_text ?? ""} placeholder="e.g. tomorrow morning" onChange={e => set("time_window_text", e.target.value || null)} /></Field>
        <Field label="Fragility"><select className={input} value={fields.fragility ?? ""} onChange={e => set("fragility", (e.target.value || null) as ShipmentFields["fragility"])}>
          <option value="">Not stated</option><option value="fragile">Fragile</option><option value="non_fragile">Not fragile</option></select></Field>
        <Field label="Declared value"><select className={input} value={fields.declared_value_band ?? ""} onChange={e => set("declared_value_band", (e.target.value || null) as ShipmentFields["declared_value_band"])}>
          <option value="">Not stated</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></Field>
      </div>

      <fieldset className="mt-6"><legend className="font-medium">Handling requirements</legend>
        <p className="text-sm text-slate-600">Required = providers without evidence are not ranked. Preferred = improves the score only.</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{ref.capabilities.map(c => {
          const req = fields.required_capabilities.includes(c.code), pref = fields.preferred_capabilities.includes(c.code);
          return <div key={c.code} className="flex items-center justify-between rounded-lg border px-3 py-2 text-sm">
            <span>{c.label ?? codeLabel(c.code)}</span>
            <span className="flex gap-1">
              <button type="button" aria-pressed={req} onClick={() => toggleCap("required_capabilities", c.code)} className={`rounded px-2 py-0.5 text-xs ring-1 ${req ? "bg-brand text-white ring-brand" : "ring-slate-300"}`}>Required</button>
              <button type="button" aria-pressed={pref} onClick={() => toggleCap("preferred_capabilities", c.code)} className={`rounded px-2 py-0.5 text-xs ring-1 ${pref ? "bg-teal-100 ring-teal-400" : "ring-slate-300"}`}>Preferred</button>
            </span></div>; })}</div>
        {result && result.guidance.length > 0 && <p className="mt-2 text-xs text-slate-500">Typical handling for {codeLabel(result.guidance[0].cargo_code).toLowerCase()} (reference guidance, not added automatically): {[...new Set(result.guidance.map(g => codeLabel(g.capability_code)))].join(", ")}.</p>}
      </fieldset>

      <div className="mt-6 flex flex-wrap items-end gap-4 border-t pt-5">
        <Field label="Provider data"><select className={input} value={mode} onChange={e => setMode(e.target.value as "synthetic" | "real")}>
          <option value="synthetic">Demo (synthetic providers)</option><option value="real">Real providers</option></select></Field>
        <button className={btnGhost} onClick={interpret} disabled={busy !== ""}>Re-check details</button>
        <button className={btnPrimary} onClick={search} disabled={busy !== "" || !validated}>{busy === "search" ? "Searching…" : "Find providers"}</button>
        {!validated && result && <span className="text-sm text-slate-600">Complete the details and press Re-check.</span>}
      </div>
      {mode === "real" && <p className="mt-2 text-xs text-amber-800">The real-provider dataset may be empty until sourced records are imported.</p>}
    </Card>}
  </div>;
}

function Field({label, children}: {label: string; children: React.ReactNode}) {
  return <label className="block text-sm"><span className="mb-1 block font-medium">{label}</span>{children}</label>;
}
function LocalitySelect({value, list, onChange}: {value: string | null; list: Locality[]; onChange: (v: string | null) => void}) {
  return <select className={input} value={value ?? ""} onChange={e => onChange(e.target.value || null)}>
    <option value="">Select…</option>{list.map(l => <option key={l.locality_id} value={l.locality_id}>{l.name}</option>)}</select>;
}

export default function ShipPage() { return <Suspense fallback={<Loading />}><ShipInner /></Suspense>; }
