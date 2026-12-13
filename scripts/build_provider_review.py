"""Build a SQLite database and an offline review page from the Chennai research SQL."""

from collections import defaultdict
from contextlib import closing
from html import escape
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile


REVIEW_DIR = Path(__file__).resolve().parents[1] / "data" / "review"
STEM = "chennai-provider-research"

STYLE = """
:root { color-scheme: light; font: 16px/1.55 system-ui, sans-serif; color: #142131; background: #f1f4f7; }
body { margin: 0; }
main { max-width: 76rem; padding: 1.5rem clamp(1rem,4vw,3rem) 3rem; margin: auto; }
header { padding: 1.5rem; border-radius: .8rem; background: #14273a; color: white; }
h1, h2, h3, p { margin: 0 0 .65rem; }
h1 { font-size: clamp(1.6rem,4vw,2.65rem); line-height: 1.12; }
h2 { margin-top: 2rem; }
header p { max-width: 67ch; color: #d4e0ec; }
header strong, header .header-link { color: #ffc35a; }
label { display: block; margin-top: 1.5rem; font-weight: 650; }
input { max-width: 32rem; width: 100%; box-sizing: border-box; font: inherit; padding: .55rem; border: 1px solid #75889b; border-radius: .4rem; }
article { margin: .7rem 0; padding: 1rem; background: white; border: 1px solid #d5dfe8; border-radius: .7rem; }
.meta { color: #4c5f72; font-size: .9rem; }
a, summary { color: #205382; }
details { margin-top: .7rem; }
summary { cursor: pointer; font-weight: 650; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; margin: .65rem 0 .2rem; font-size: .93rem; }
th, td { padding: .5rem; border-bottom: 1px solid #d5dfe8; text-align: left; vertical-align: top; }
th { background: #eaf0f6; }
"""


def render_service(row, facts):
    parts = [
        f"""<article>
<h3>{escape(row['provider'])}</h3>
<p class="meta">{escape(row['service_id'])} · {escape(row['cargo_family'])} · {escape(row['service_role'])} · {escape(row['dataset_role'])}</p>
<p><strong>{escape(row['advertised_service'])}.</strong> {escape(row['chennai_scope'])}</p>
<p><strong>Written confirmation status</strong> · {escape(row['publication_status'])}</p>
<p><strong>Local route status</strong> · {escape(row['local_route_status'])}</p>
<p><strong>Confirm before matching</strong> · {escape(row['confirm_before_matching'])}</p>
<p><a href="{escape(row['source_url'], quote=True)}">{escape(row['source_title'])}</a> · accessed {escape(row['accessed_on'])}</p>
<details><summary>Review {len(facts)} recorded claims</summary>
<div class="table-wrap"><table>
<thead><tr><th scope="col">Capability or condition</th><th scope="col">What the source says</th><th scope="col">Where in the source</th></tr></thead>
<tbody>"""
    ]
    for fact in facts:
        capability = fact["capability_key"].replace("_", " ")
        parts.append(
            f"<tr><td>{escape(capability)}</td><td>{escape(fact['fact_value'])}</td>"
            f"<td>{escape(fact['evidence_location'])}<br><span class=\"meta\">"
            f"{escape(fact['evidence_status'])}</span></td></tr>"
        )
    parts.append("</tbody></table></div></details></article>")
    return "\n".join(parts)


def render_report(db):
    services = defaultdict(list)
    for row in db.execute(
        "SELECT p.*, c.publication_status FROM provider_review AS p "
        "JOIN confirmation_review AS c USING (service_id) "
        "ORDER BY p.cargo_family, p.dataset_role, p.provider, p.service_id"
    ):
        services[row["cargo_family"]].append(row)
    facts = defaultdict(list)
    for row in db.execute(
        "SELECT * FROM evidence_review ORDER BY service_id, fact_type, capability_key"
    ):
        facts[row["service_id"]].append(row)
    providers, offerings, claims, sources, accessed, approved = db.execute("""
        SELECT (SELECT count(*) FROM provider), (SELECT count(*) FROM service),
               (SELECT count(*) FROM service_fact), (SELECT count(*) FROM source),
               (SELECT max(accessed_on) FROM source), (SELECT count(*) FROM approved_service_listings)
    """).fetchone()
    parts = [f"""<!doctype html>
<html lang="en">
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CargoMatch Chennai Provider Research</title>
<style>{STYLE}</style>
<main>
<header>
<h1>Chennai provider research</h1>
<p><strong>{providers} businesses</strong> · {offerings} service records · {claims} claims · {sources} public sources · Sources checked {escape(accessed)}</p>
<p><strong>{approved} services with written confirmation</strong> in this snapshot. CargoMatch can display website-listed provider profiles separately from shipment recommendations.</p>
<p><a class="header-link" href="provider-confirmation-drafts.txt">Open the provider confirmation drafts</a></p>
</header>
<label for="search">Search providers, services and claims</label>
<input id="search" type="search" placeholder="Try custom crating, Adyar, or veena">
<p id="result-count" class="meta" role="status"></p>
"""]
    for family, rows in services.items():
        parts.append(f"<section><h2>{escape(family)}</h2>")
        for row in rows:
            parts.append(render_service(row, facts[row["service_id"]]))
        parts.append("</section>")
    parts.append(r"""
<script>
const input = document.querySelector('#search');
const sections = [...document.querySelectorAll('section')];
const cards = [...document.querySelectorAll('article')];
function filterServices() {
  const terms = input.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  for (const card of cards) {
    const text = card.textContent.toLowerCase();
    card.hidden = !terms.every(term => text.includes(term));
  }
  for (const section of sections) section.hidden = !section.querySelector('article:not([hidden])');
  const visible = cards.filter(card => !card.hidden).length;
  document.querySelector('#result-count').textContent = visible + ' of ' + cards.length + ' services';
}
input.addEventListener('input', filterServices);
filterServices();
</script>
</main>
</html>
""")
    return "\n".join(parts)


def main():
    sql_file = REVIEW_DIR / f"{STEM}.sql"
    database_file = REVIEW_DIR / f"{STEM}.sqlite"
    report_file = REVIEW_DIR / f"{STEM}.html"
    with NamedTemporaryFile(dir=REVIEW_DIR, delete_on_close=False) as database_stage, \
         NamedTemporaryFile(dir=REVIEW_DIR, delete_on_close=False) as report_stage:
        staged_database = Path(database_stage.name)
        staged_report = Path(report_stage.name)
        database_stage.close()
        report_stage.close()
        with closing(sqlite3.connect(staged_database)) as db:
            db.row_factory = sqlite3.Row
            db.executescript(sql_file.read_text(encoding="utf-8"))
            if database_file.exists():
                with closing(sqlite3.connect(database_file.as_uri() + "?mode=ro", uri=True)) as previous:
                    has_confirmations = previous.execute(
                        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'service_confirmation'"
                    ).fetchone()
                    if has_confirmations:
                        db.executemany(
                            """INSERT INTO service_confirmation (
                                service_id, evidence_reference, confirmed_on, valid_until,
                                confirmed_cargo_and_packing, confirmed_service_area,
                                confirmed_operating_limits, confirmed_quote_and_availability_process,
                                approved_public_description
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            previous.execute("""SELECT
                                service_id, evidence_reference, confirmed_on, valid_until,
                                confirmed_cargo_and_packing, confirmed_service_area,
                                confirmed_operating_limits, confirmed_quote_and_availability_process,
                                approved_public_description FROM service_confirmation"""),
                        )
                        db.commit()
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("SQLite integrity check failed")
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Dataset contains broken references")
            if db.execute("SELECT 1 FROM provider_review WHERE fact_count = 0").fetchone():
                raise RuntimeError("A service is missing its evidence")
            staged_report.write_text(render_report(db), encoding="utf-8")
        staged_database.replace(database_file)
        staged_report.replace(report_file)
    print(database_file)
    print(report_file)


if __name__ == "__main__":
    main()
