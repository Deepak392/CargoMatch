"use client";

import {useState} from "react";
import {btnGhost, Card} from "../../components/ui";
import {getHealth, type Health} from "../../lib/api/client";

const serviceNames: Record<string, string> = {
  postgres_pgvector: "Provider catalogue database", neo4j: "Evidence graph", redis: "Task queue", worker: "Background worker",
};

export default function Status() {
  const [health, setHealth] = useState<Health | null>(null);
  const [checking, setChecking] = useState(false);
  const [unavailable, setUnavailable] = useState(false);

  async function check() {
    setChecking(true);
    setUnavailable(false);
    setHealth(null);
    try { setHealth(await getHealth()); }
    catch { setUnavailable(true); }
    finally { setChecking(false); }
  }

  return <div className="space-y-6">
    <header className="page-intro">
      <h1>System status</h1>
      <p>Check whether CargoMatch’s data and analysis services are available.</p>
    </header>
    <Card className="status-card">
      <button className={btnGhost} onClick={check} disabled={checking}>{checking ? "Checking services…" : "Check services"}</button>
      <div aria-live="polite">
        {unavailable && <p className="cm-notice" data-tone="red">The CargoMatch API is unavailable. Try checking again.</p>}
        {health && <>
          <p className="cm-notice" data-tone={health.status === "ok" ? "green" : "amber"}>
            {health.status === "ok" ? "All checked services are operational." : "Some services are unavailable."}
          </p>
          <dl>{Object.entries(health.dependencies).map(([name, state]) => <div key={name}>
            <dt>{serviceNames[name] ?? name}</dt><dd>{state === "ok" ? "Operational" : state === "unavailable" ? "Unavailable" : state}</dd>
          </div>)}</dl>
        </>}
      </div>
    </Card>
  </div>;
}
