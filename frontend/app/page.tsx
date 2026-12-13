import Link from "next/link";
import HomePointerMotion from "../components/HomePointerMotion";
import HomeRouteSearch from "../components/HomeRouteSearch";
import HomeTrackingPreview from "../components/HomeTrackingPreview";
import HomeTruckVideo from "../components/HomeTruckVideo";
import "./home.css";

const steps = [
  {icon: "describe", title: "Describe your shipment", detail: "Tell us what you’re moving, where it’s going and what needs special care."},
  {icon: "review", title: "Review the details", detail: "Check the shipment requirements and fill in any missing information."},
  {icon: "compare", title: "Compare provider evidence", detail: "See which services providers advertise and what to confirm before you book."},
] as const;

export default function Home() {
  return <HomePointerMotion>
    <section className="home-hero" aria-labelledby="home-title" data-home-reactive>
      <div className="home-hero-copy">
        <p className="home-kicker">Local and intercity logistics in India</p>
        <h1 id="home-title">Find the right carrier for <em>specialist cargo.</em></h1>
        <p className="home-hero-description">
          Find packing and transport providers for fragile, high-value and hard-to-handle shipments.
          See the evidence behind each match before you reach out.
        </p>
        <div className="home-hero-actions">
          <Link className="cm-button cm-button-primary home-primary" href="/ship">
            Start a shipment search <span aria-hidden="true">→</span>
          </Link>
          <Link className="cm-button cm-button-secondary home-secondary" href="/providers">Browse providers</Link>
        </div>
      </div>
      <div className="home-hero-image">
        <HomeTruckVideo />
        <HomeTrackingPreview />
      </div>
    </section>

    <section className="route-panel home-route-panel" aria-labelledby="routes-heading" data-home-reactive>
      <div className="home-route-heading">
        <h2 id="routes-heading">Check route coverage</h2>
        <p>Find providers between two cities.</p>
        <Link className="text-link" href="/coverage">Explore coverage <span aria-hidden="true">↗</span></Link>
      </div>
      <HomeRouteSearch />
    </section>

    <section className="home-process" aria-labelledby="workflow-heading">
      <div className="section-heading">
        <h2 id="workflow-heading">How CargoMatch works</h2>
        <Link className="text-link" href="/how-it-works">Read the shipment guide <span aria-hidden="true">↗</span></Link>
      </div>
      <ol className="home-workflow">
        {steps.map(step => <li key={step.icon} data-home-reactive>
          <span className="home-step-icon" data-icon={step.icon} aria-hidden="true" />
          <h3>{step.title}</h3>
          <p>{step.detail}</p>
        </li>)}
      </ol>
    </section>
  </HomePointerMotion>;
}
