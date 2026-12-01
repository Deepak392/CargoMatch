from app.graph.client import driver

CONSTRAINTS = {"Provider":"provider_id", "Vehicle":"vehicle_id", "CargoClass":"code", "Capability":"code", "ServiceArea":"area_id", "ServiceDocument":"document_id", "Chunk":"chunk_id", "EvidenceSource":"source_id"}

def bootstrap():
    with driver() as d, d.session() as s:
        for label, field in CONSTRAINTS.items():
            s.run(f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.{field} IS UNIQUE").consume()

if __name__ == "__main__":
    bootstrap()
