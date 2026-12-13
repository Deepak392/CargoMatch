import Link from "next/link";
import {btnGhost, btnPrimary} from "../../components/ui";
import {publicDemo} from "../../lib/publicDemo";

export default function HowItWorks() {
  return <div className="space-y-6">
    <header className="page-intro">
      <h1>How CargoMatch works</h1>
      <p>Describe your shipment, check providers against your handling requirements, and review the sources behind the results.</p>
      <div className="page-actions">
        <Link className={btnPrimary} href="/ship">Start a shipment search <span aria-hidden="true">→</span></Link>
        <Link className={btnGhost} href="/coverage">Explore intercity coverage</Link>
      </div>
    </header>
    <ol className="home-workflow">
      <li><h2>Prepare your shipment details</h2><p>Include the cargo type, quantity, pickup and delivery locations, packed dimensions, weight and any required handling.</p></li>
      <li><h2>Review and search</h2><p>Check the details extracted from your description. Once your search runs, review which providers meet your requirements and which details still need confirmation.</p></li>
      <li><h2>Open the sources</h2><p>Read the evidence on a provider profile or in a match explanation. Compare eligible providers when multiple matches are available.</p></li>
    </ol>
    <section className="route-panel guide-details" aria-labelledby="guide-details">
      <div className="section-heading"><h2 id="guide-details">{publicDemo ? "Coverage" : "Coverage and contact requests"}</h2></div>
      <details>
        <summary>What does “Website-listed” mean?</summary>
        <p>The service appears on a public website. Open the route source to check its terms, then confirm availability and handling directly with the provider.</p>
      </details>
      <details>
        <summary>Does the direction of the route matter?</summary>
        <p>Yes. Each route search uses the pickup and delivery cities in that order. Search the reverse direction separately to check its advertised coverage.</p>
      </details>
      {!publicDemo && <details>
        <summary>Where can I check a contact request?</summary>
        <p>Enter your reference on <Link className="text-link" href="/requests">Track a request</Link> to see its status and update history. That page tracks the contact request.</p>
      </details>}
    </section>
  </div>;
}
