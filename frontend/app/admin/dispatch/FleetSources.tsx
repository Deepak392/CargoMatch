import {Card} from "../../../components/ui";

const fleets = [
  {
    name: "MoveNXT",
    description: "Its Chennai fine-art desk advertises custom crating and dedicated transport for artwork, with air-ride road service on some intercity movements.",
    url: "https://www.movenxt.in/domestic-fine-art-mobility/chennai/",
  },
  {
    name: "MS Transport & Travels",
    description: "The Ponniammanmedu operator lists Tata 407, 14-foot and 17-foot truck categories.",
    url: "https://www.mstrans.in/vehicle/",
  },
  {
    name: "Sri Lakshmi Logistics",
    description: "Its Chennai network advertises closed-body tempos rated up to 3 tonnes and 14-foot closed containers rated at 3–5 tonnes, sourced from owner-operators and the market.",
    url: "https://www.sllpl.co.in/fleet-network",
  },
  {
    name: "URL Safe Express",
    description: "The Chennai-headquartered operator lists open- and closed-body trucks in a mix of owned and attached vehicles.",
    url: "https://urlsafe.in/",
  },
];

export default function FleetSources() {
  return <Card>
    <details id="fleet-sources" className="scroll-mt-24">
      <summary className="cursor-pointer text-lg font-bold">Chennai fleet leads</summary>
      <p className="mt-2 text-sm text-slate-600">
        These businesses publish fleet or handling information. To enrol a driver, obtain their opt-in and confirm the
        assigned vehicle’s load limits, handling capabilities and current shift with the operator.
      </p>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {fleets.map(fleet => <li key={fleet.url} className="rounded-lg border border-slate-200 p-3">
          <h3 className="font-semibold">{fleet.name}</h3>
          <p className="mt-1 text-sm text-slate-600">{fleet.description}</p>
          <a className="text-link mt-2 inline-block" href={fleet.url}>View {fleet.name} source</a>
        </li>)}
      </ul>
    </details>
  </Card>;
}
