import type {Check, Factor} from "../lib/api/client";
import {codeLabel, factorLabel, pct, reasonLabel} from "../lib/format";
import {TriBadge} from "./ui";

/** System-computed match factors (not provider claims, not AI). */
export function FactorBars({factors}: {factors: Record<string, Factor>}) {
  return <dl className="space-y-2">{Object.entries(factors).map(([k, f]) => <div key={k} className="grid grid-cols-[minmax(0,1.3fr)_minmax(2rem,1fr)_2.75rem] items-center gap-2 text-sm">
    <dt className="text-slate-600">{factorLabel(k)}</dt>
    <dd aria-label={`${factorLabel(k)} ${pct(f.value)}`} className="h-2 rounded-full bg-slate-100">
      {f.value !== null && <div className="h-2 rounded-full bg-brand" style={{width: `${Math.round(f.value * 100)}%`}} />}</dd>
    <dd className="text-right tabular-nums text-slate-700" title={f.value === null ? "Not available for this search; weight redistributed" : `weight ${pct(f.weight)}`}>{pct(f.value)}</dd>
  </div>)}</dl>;
}

export function CheckList({checks}: {checks: Check[]}) {
  return <ul className="space-y-1 text-sm">{checks.map(c => <li key={c.check} className="flex items-center justify-between gap-3">
    <span>{c.check.startsWith("capability:") ? codeLabel(c.check.split(":")[1]) : codeLabel(c.check)}
      {c.reason && <span className="block text-xs text-slate-500">{reasonLabel(c.reason)}</span>}</span>
    <TriBadge value={c.result} /></li>)}</ul>;
}
