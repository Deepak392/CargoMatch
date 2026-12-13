import type {Metadata} from "next";
import Image from "next/image";
import Link from "next/link";
import "./about.css";

export const metadata: Metadata = {
  title: "About CargoMatch",
  description: "Meet CargoMatch founder and CTO Deepak Kumar Patro and learn how CargoMatch helps customers compare specialist logistics providers in India.",
};

const founderProfile = "https://www.linkedin.com/in/deepakkp1/";

export default function About() {
  return <div className="about-page">
    <header className="about-hero" aria-labelledby="about-title">
      <div className="about-hero-copy">
        <h1 id="about-title">About CargoMatch</h1>
        <p className="about-hero-lead">Better decisions for specialist cargo.</p>
        <p>CargoMatch helps people and businesses in India find and compare packing and transport providers for fragile, high-value and hard-to-handle shipments.</p>
        <div className="about-hero-actions">
          <Link className="cm-button cm-button-primary about-primary" href="/ship">Start a shipment search <span aria-hidden="true">→</span></Link>
          <a className="about-hero-link" href="#founder">Meet the founder <span aria-hidden="true">↓</span></a>
        </div>
      </div>
      <div className="about-hero-image">
        <Image src="/it-equipment-loading.webp" alt="" fill priority
          sizes="(max-width: 639px) 100vw, (max-width: 1216px) 42vw, 495px" />
      </div>
    </header>

    <section id="founder" className="about-founder" aria-labelledby="founder-name">
      <div className="about-founder-visual">
        <div className="about-founder-portrait">
          <Image src="/deepak-kumar-patro.webp" alt="Portrait of Deepak Kumar Patro" width={1440} height={1920}
            sizes="(max-width: 640px) 448px, 644px" />
        </div>
      </div>
      <div className="about-founder-copy">
        <p className="about-founder-role">Founder &amp; CTO</p>
        <h2 id="founder-name">Deepak Kumar Patro</h2>
        <p>Deepak developed the CargoMatch web app and leads its technical direction. He is a computer science undergraduate at Sai University who builds applied AI systems and software products. He has also served as treasurer and vice president in the university’s student government.</p>
        <a className="text-link" href={founderProfile}>Deepak’s LinkedIn profile <span aria-hidden="true">↗</span></a>
      </div>
    </section>

    <div className="about-purpose">
      <section className="about-panel" aria-labelledby="problem-heading">
        <h2 id="problem-heading">The problem</h2>
        <p>Shipping artwork, instruments or sensitive equipment can require custom crating, shock protection or a specific vehicle. Those details are scattered across service pages, so customers often have to contact several providers before they know who can handle their shipment.</p>
      </section>
      <section className="about-panel about-vision" aria-labelledby="vision-heading">
        <h2 id="vision-heading">Our vision</h2>
        <p>Make specialist shipping easier to compare across India. Customers should be able to see which providers fit their needs, why they appear in a shortlist and which details still need confirmation.</p>
      </section>
    </div>

    <section className="about-comparison" aria-labelledby="comparison-heading">
      <div className="section-heading">
        <h2 id="comparison-heading">How CargoMatch compares with Porter</h2>
      </div>
      <div className="about-comparison-grid">
        <section className="about-panel" aria-labelledby="porter-heading">
          <h3 id="porter-heading">Porter’s services</h3>
          <p>Porter offers on-demand vehicles for local goods transport and lets customers book packing and moving services for local and intercity relocations.</p>
          <p className="about-source-links">
            <a className="text-link" href="https://porter.in/">Porter’s transport services <span aria-hidden="true">↗</span></a>
            <a className="text-link" href="https://porter.in/packers-and-movers/intercity">Porter’s intercity moving services <span aria-hidden="true">↗</span></a>
          </p>
        </section>
        <section className="about-panel about-product" aria-labelledby="cargomatch-heading">
          <h3 id="cargomatch-heading">CargoMatch’s focus</h3>
          <p>CargoMatch helps customers choose whom to contact. It takes a shipment description, checks provider coverage and handling requirements, and shows the sources and open questions behind the matches. Customers can then compare providers and request contact.</p>
          <Link className="text-link" href="/how-it-works">See how matching works <span aria-hidden="true">→</span></Link>
        </section>
      </div>
    </section>

    <section className="about-panel about-technology" aria-labelledby="technology-heading">
      <h2 id="technology-heading">Technology behind CargoMatch</h2>
      <dl className="about-comparison-grid about-tech-list">
        <div>
          <dt>Recommendation engine</dt>
          <dd>Checks shipment requirements and ranks eligible providers by fit.</dd>
        </div>
        <div>
          <dt>Neo4j knowledge graph</dt>
          <dd>Connects providers to cargo types, handling capabilities, vehicles and service areas.</dd>
        </div>
        <div>
          <dt>GraphRAG</dt>
          <dd>Retrieves relevant graph facts and source passages to support explanations.</dd>
        </div>
        <div>
          <dt>Large language model (LLM)</dt>
          <dd>Drafts explanations from retrieved evidence. CargoMatch checks the citations against that evidence.</dd>
        </div>
      </dl>
    </section>
  </div>;
}
