"use client";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useState} from "react";
import {getHealth, type Health} from "../lib/api/client";
import {btnGhost, btnPrimary, Card, input} from "../components/ui";

const EXAMPLE = "Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. Shock protection required and anti-static packing preferred.";

export default function Home() {
  const router = useRouter();
  const [text, setText] = useState("");
  const [health, setHealth] = useState<Health | null>(null);
  const [healthMsg, setHealthMsg] = useState("");
  async function check() {
    setHealthMsg(""); setHealth(null);
    try { setHealth(await getHealth()); } catch { setHealthMsg("API unavailable. Check Docker Compose logs."); }
  }
  return <div className="grid gap-10 md:grid-cols-[3fr_2fr]">
    <div>
      <p className="font-semibold text-brand">SPECIALISED LOGISTICS · CHENNAI</p>
      <h1 className="mt-4 text-4xl font-bold leading-tight md:text-5xl">Find transport you can check for fragile and high-value IT equipment.</h1>
      <p className="mt-5 text-lg text-slate-700">Describe the move. CargoMatch checks each provider against your hard requirements, ranks the ones that pass, and shows the evidence behind every claim — including what is <em>not</em> documented.</p>
      <form className="mt-8" onSubmit={e => { e.preventDefault(); router.push(`/ship?text=${encodeURIComponent(text || EXAMPLE)}`); }}>
        <label htmlFor="q" className="font-medium">What do you need to move?</label>
        <textarea id="q" rows={3} className={`${input} mt-2`} placeholder={EXAMPLE} value={text} onChange={e => setText(e.target.value)} />
        <div className="mt-3 flex flex-wrap gap-3">
          <button className={btnPrimary} type="submit">Find providers</button>
          <Link className={btnGhost} href="/ship">Use the form instead</Link>
        </div>
      </form>
    </div>
    <div className="space-y-5">
      <Card>
        <h2 className="font-bold">How it works</h2>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm text-slate-700">
          <li>Your description is turned into structured requirements you can edit.</li>
          <li>Providers failing a hard requirement are excluded, with the reason.</li>
          <li>Providers with undocumented requirements are listed separately as <strong>unconfirmed</strong>.</li>
          <li>Eligible providers are ranked by a fixed, published formula — never by AI.</li>
          <li>AI explanations cite evidence; anything unsupported is removed.</li>
        </ol>
      </Card>
      <Card>
        <h2 className="font-bold">System status</h2>
        <button onClick={check} className={`${btnGhost} mt-3`}>Check services</button>
        <div aria-live="polite" className="mt-3 text-sm">{healthMsg}
          {health && <><p className="font-semibold">{health.status}</p>{Object.entries(health.dependencies).map(([n, s]) => <p key={n}>{n}: {s}</p>)}</>}
        </div>
      </Card>
    </div>
  </div>;
}
