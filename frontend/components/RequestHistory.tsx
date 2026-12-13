import {Card} from "./ui";
import type {RequestStatus} from "../lib/api/client";

export default function RequestHistory({history}: {history: RequestStatus["history"]}) {
  return <Card>
    <h2 className="font-bold">History</h2>
    <ul className="request-history mt-3 space-y-4">
      {[...history].reverse().map((entry, index) => <li key={index} className="text-sm">
        <p className="font-medium">{entry.label}</p>
        <p className="text-xs text-slate-500">{new Date(entry.at).toLocaleString("en-IN")} · {entry.actor}</p>
        {entry.note && <p className="mt-1 whitespace-pre-wrap break-words">{entry.note}</p>}
      </li>)}
    </ul>
  </Card>;
}
